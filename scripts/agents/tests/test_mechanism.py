"""Focused tests for event continuation, bounded snapshots and circuit breaking."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import control
import events
import run as coordinator
from state import Store, WorkflowError, git


class MechanismTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "repo"
        self.root.mkdir()
        self.command("git", "init", "-q", str(self.root))
        self.command("git", "-C", str(self.root), "config", "user.name", "Mechanism Test")
        self.command("git", "-C", str(self.root), "config", "user.email", "mechanism@example.invalid")
        (self.root / "GLOSSARY.md").write_text("# Glossary\n")
        self.effort = ".scratch/001-demo"
        (self.root / self.effort / "issues").mkdir(parents=True)
        self.ticket = self.root / self.effort / "issues/01-task.md"
        self.ticket.write_text("# Task\n**Status:** ready-for-agent\n**Blocked by:** None.\n")
        (self.root / self.effort / "spec.md").write_text("# Demo\n")
        self.command("git", "-C", str(self.root), "add", ".")
        self.command("git", "-C", str(self.root), "commit", "-qm", "fixture")
        self.store = Store(self.root)
        coordinator.initialize(self.store, "main", 3, efforts=[self.effort])
        self.thread = "12345678-1234-1234-1234-123456789abc"

    @staticmethod
    def command(*args):
        import subprocess
        subprocess.run(args, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def set_turn(self, turn_id):
        with self.store.transaction() as db:
            self.store.put(db, "recovery", f"{self.thread}:1", {
                "native_evidence": {"finished_turn": {"id": turn_id, "status": "completed"}},
                "failures": 0,
            })

    def test_event_receipt_is_idempotent_and_fenced(self):
        first = events.emit(self.store, "main", 1, self.thread, "wake-1", "worker.done", {"ticket": "01"})
        second = events.emit(self.store, "main", 1, self.thread, "wake-1", "worker.done", {"ticket": "01"})
        self.assertFalse(first["duplicate"])
        self.assertTrue(second["duplicate"])
        self.assertEqual(len(self.store.list("event-receipt")), 1)
        with self.assertRaisesRegex(WorkflowError, "different content"):
            events.emit(self.store, "main", 1, self.thread, "wake-1", "worker.done", {"ticket": "02"})
        with self.assertRaisesRegex(WorkflowError, "stale"):
            events.emit(self.store, "main", 2, self.thread, "wake-2", "worker.done", {})

    def test_snapshot_is_bounded_and_read_only(self):
        events.emit(self.store, "main", 1, self.thread, "wake-1", "worker.done", {"ticket": "01"})
        before = (len(self.store.list("event-receipt")), len(self.store.events()))
        result = control.snapshot(self.store, "main", 1, self.thread, limit=2)
        after = (len(self.store.list("event-receipt")), len(self.store.events()))
        self.assertTrue(result["read_only"])
        self.assertEqual(result["events"]["pending"], 1)
        self.assertLessEqual(len(result["events"]["recent"]), 2)
        self.assertEqual(before, after)
        self.assertIn("frontier", result)

    def test_repeated_external_failure_waits_without_starving_independent_action(self):
        external = {"action": "refresh_pr_evidence", "ticket": "remote", "external": True,
                    "failure_class": "network", "error": "DNS unavailable"}
        independent = {"action": "dispatch", "ticket": "offline"}
        self.set_turn("turn-1")
        with self.store.transaction() as db:
            actions, waiting, _ = control.progress_plan(self.store, db, 1, self.thread,
                                                        [external, independent], [],
                                                        "2026-10-31T00:00:00+00:00")
        self.assertTrue(independent in actions or any(item.get("pending_action") == independent for item in actions))
        self.set_turn("turn-2")
        with self.store.transaction() as db:
            actions, waiting, _ = control.progress_plan(self.store, db, 1, self.thread,
                                                        [external, independent], [],
                                                        "2026-10-31T00:01:00+00:00")
        self.assertTrue(independent in actions or any(item.get("pending_action") == independent for item in actions))
        self.assertNotIn(external, actions)
        self.assertTrue(any(item.get("external") for item in waiting))
        self.assertEqual(len(self.store.list("progress-external-wait")), 1)
        self.set_turn("turn-3")
        with self.store.transaction() as db:
            actions, waiting, _ = control.progress_plan(self.store, db, 1, self.thread,
                                                        [external, independent], [],
                                                        "2026-10-31T00:02:00+00:00")
        self.assertTrue(independent in actions or any(item.get("pending_action") == independent for item in actions))
        self.assertNotIn(external, actions)
        self.assertTrue(any(item.get("reason") == "External failure is in cooldown" for item in waiting))


if __name__ == "__main__":
    unittest.main()
