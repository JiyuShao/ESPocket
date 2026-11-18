"""Tests for the first Agent Workflow Engine pass."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import overview
import run as coordinator
import input_fixtures
from state import Store, WorkflowError, git
from workflow_engine import WorkflowEngine


class WorkflowEngineTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "repo"
        self.root.mkdir()
        self.command("git", "init", "-q", str(self.root))
        self.command("git", "-C", str(self.root), "config", "user.name", "Workflow Test")
        self.command("git", "-C", str(self.root), "config", "user.email", "workflow@example.invalid")
        (self.root / "GLOSSARY.md").write_text("# Glossary\n")
        effort = self.root / ".scratch/001-demo"
        (effort / "issues").mkdir(parents=True)
        (effort / "spec.md").write_text("# Demo\nStatus: active\n")
        self.first = effort / "issues/01-first.md"
        self.second = effort / "issues/02-second.md"
        for path in (self.first, self.second):
            path.write_text(f"# {path.stem}\n\n**Status:** ready-for-agent\n**Blocked by:** None.\n")
        input_fixtures.rules(self.root)
        self.command("git", "-C", str(self.root), "add", ".")
        self.command("git", "-C", str(self.root), "commit", "-qm", "fixture")
        self.worker = Path(self.temporary.name) / "worker"
        self.command("git", "-C", str(self.root), "worktree", "add", "-qb", "feature/first", str(self.worker))
        self.store = Store(self.root)
        coordinator.initialize(self.store, "main", 4, efforts=[".scratch/001-demo"])
        input_fixtures.policy(self.store, git(self.root, "rev-parse", "HEAD"))
        self.engine = WorkflowEngine(self.store, "main", 1, enabled=True)
        self.first_ticket = self.first.relative_to(self.root).as_posix()
        self.second_ticket = self.second.relative_to(self.root).as_posix()

    @staticmethod
    def command(*args):
        subprocess.run(args, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def test_admission_is_idempotent_and_event_is_at_least_once(self):
        receipt = self.engine.ingest_event("ready-01", "ticket-ready", {"ticket": self.first_ticket})
        self.assertFalse(receipt["duplicate"])
        duplicate = self.engine.ingest_event("ready-01", "ticket-ready", {"ticket": self.first_ticket})
        self.assertTrue(duplicate["duplicate"])
        result = self.engine.reconcile()
        self.assertEqual(result["state"], "READY")
        execution = [item for item in self.store.list("task-execution") if item["ticket"] == self.first_ticket]
        self.assertEqual(len(execution), 1)
        self.assertEqual(self.store.get("event-receipt", "ready-01")["status"], "processed")
        self.assertEqual(self.engine.reconcile()["state"], "READY")
        self.assertEqual(len([item for item in self.store.list("task-execution") if item["ticket"] == self.first_ticket]), 1)

    def test_engine_is_disabled_without_explicit_test_enablement(self):
        with self.assertRaisesRegex(WorkflowError, "disabled"):
            WorkflowEngine(self.store, "main", 1)

    def test_disabled_cli_is_read_only(self):
        command = [sys.executable, str(Path(__file__).parents[1] / "workflow_engine.py"),
                   "--root", str(self.root), "--owner", "main", "--generation", "1",
                   "reconcile", "--thread-id", "coordinator"]
        result = subprocess.run(command, check=True, text=True, capture_output=True)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["state"], "DISABLED")
        self.assertEqual(self.store.list("task-execution"), [])

    def test_stopping_coordinator_keeps_pending_events_without_admitting_tasks(self):
        self.engine.ingest_event("paused-event", "ticket-ready", {"ticket": self.first_ticket})
        with self.store.transaction() as db:
            owner = self.store.read(db, "control", "coordinator")
            self.store.put(db, "control", "coordinator", {**owner, "stopping": True})
        self.assertEqual(self.engine.reconcile()["actions"], [])
        self.assertEqual(self.store.list("task-execution"), [])
        self.assertEqual(self.store.get("event-receipt", "paused-event")["status"], "pending")

    def test_pr_records_do_not_add_a_second_dispatch_for_the_same_ticket(self):
        with self.store.transaction() as db:
            self.store.put(db, "pr-delivery", "other-thread", {"thread_id": "other-thread"})
        result = self.engine.reconcile()
        self.assertEqual([a["action"] for a in result["actions"]], ["bind_executor", "bind_executor"])
        self.assertEqual(len({a["ticket"] for a in result["actions"]}), 2)

    def test_owner_cooldown_and_thread_validation_precede_admission(self):
        from datetime import datetime, timedelta, timezone
        self.engine.ingest_event("retained-event", "ticket-ready", {"ticket": self.first_ticket})
        with self.store.transaction() as db:
            self.store.put(db, "recovery", "workflow-engine:1", {
                "failures": 1, "retry_at": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
                "last_turn_id": "failed-turn"})
        plan = self.engine.reconcile()
        self.assertEqual([a["action"] for a in plan["actions"]], ["wait_retry"])
        self.assertEqual(self.store.list("task-execution"), [])
        self.assertEqual(self.store.get("event-receipt", "retained-event")["status"], "pending")
        binding = self.store.runtime_dir / "native-binding.json"
        binding.write_text(json.dumps({"snapshot": {"thread": {
            "id": "01a153ef-5bce-7053-bb82-44315bc10c87"}}}))
        with self.assertRaisesRegex(WorkflowError, "bound native chat ID"):
            self.engine.reconcile()
        self.assertEqual(self.store.list("task-execution"), [])
        self.assertEqual(self.store.get("event-receipt", "retained-event")["status"], "pending")

    def test_unreleased_legacy_operation_keeps_finish_open(self):
        for path in (self.first, self.second):
            path.write_text(path.read_text().replace("ready-for-agent", "resolved"))
        with self.store.transaction() as db:
            operation = self.store.reserve_operation(db, "main", 1, {"workers": 1, "cpu": 1,
                "memory_mb": 64, "disk_mb": 32}, "Uncollected host operation")
        plan = self.engine.reconcile()
        self.assertFalse(plan["can_finish"])
        self.assertIn(operation["id"], [action.get("operation") for action in plan["actions"]
                                      if action["action"] == "follow_operation"])

    def test_running_and_failed_executions_have_explicit_successors(self):
        self.second.write_text(self.second.read_text().replace("ready-for-agent", "resolved"))
        item = self.engine.admit_task_execution(self.first_ticket)
        self.engine.bind_executor(item["id"], "worker-1", {
            "thread_id": "thread-1", "worktree": str(self.worker),
            "branch": "feature/first", "commit": git(self.worker, "rev-parse", "HEAD")})
        running = self.engine.reconcile()
        self.assertFalse(running["can_finish"])
        self.assertIn("follow_task_execution", [a["action"] for a in running["actions"]])
        self.engine.record_result(item["id"], "failed", reason="Offline failure", next_action="Repair input")
        failed = self.engine.reconcile()
        self.assertFalse(failed["can_finish"])
        self.assertIn("recover_task_execution", [a["action"] for a in failed["actions"]])

    def test_native_binding_and_success_release_named_resources(self):
        item = self.engine.admit_task_execution(self.first_ticket, resources=["serial-port:test"])
        self.assertEqual(item["execution_observation"], "ready")
        binding = {
            "thread_id": "thread-1", "worktree": str(self.worker),
            "branch": "feature/first", "commit": git(self.worker, "rev-parse", "HEAD"),
        }
        bound = self.engine.bind_executor(item["id"], "worker-1", binding)
        self.assertEqual(bound["execution_observation"], "running")
        self.assertTrue(self.engine.bind_executor(item["id"], "worker-1", binding)["idempotent"])
        lock = self.store.list("execution-lock")
        self.assertEqual(lock[0]["status"], "active")
        completed = self.engine.record_result(item["id"], "succeeded", evidence=["host-report"])
        self.assertEqual(completed["delivery_stage"], "in_progress")
        self.assertEqual(self.store.list("execution-lock")[0]["status"], "released")
        self.assertFalse(self.store.get("task-execution", item["id"])["resources_reserved"])

    def test_native_binding_rejects_primary_checkout(self):
        item = self.engine.admit_task_execution(self.first_ticket)
        with self.assertRaisesRegex(WorkflowError, "independent absolute worktree"):
            self.engine.bind_executor(item["id"], "worker-1", {
                "thread_id": "thread-1", "worktree": str(self.root),
                "branch": git(self.root, "branch", "--show-current"),
                "commit": git(self.root, "rev-parse", "HEAD"),
            })

    def test_dependency_and_resource_wait_then_reconcile(self):
        first = self.engine.admit_task_execution(self.first_ticket, resources=["serial-port:test"])
        self.engine.bind_executor(first["id"], "worker-1", {
            "thread_id": "thread-1", "worktree": str(self.worker),
            "branch": "feature/first", "commit": git(self.worker, "rev-parse", "HEAD"),
        })
        second = self.engine.admit_task_execution(self.second_ticket,
                                                  dependencies=[first["id"]], resources=["serial-port:test"])
        self.assertEqual(second["execution_observation"], "blocked")
        self.assertEqual(second["waiting_for"], "dependency")
        self.engine.record_result(first["id"], "succeeded", evidence=["first-result"])
        plan = self.engine.reconcile()
        self.assertIn(second["id"], {action["execution_id"] for action in plan["actions"]})
        self.assertEqual(self.store.get("execution-status", second["id"])["execution_observation"], "ready")

    def test_binding_contention_becomes_explicit_resource_wait(self):
        first = self.engine.admit_task_execution(self.first_ticket, resources=["serial-port:test"])
        self.engine.bind_executor(first["id"], "worker-1", {
            "thread_id": "thread-1", "worktree": str(self.worker),
            "branch": "feature/first", "commit": git(self.worker, "rev-parse", "HEAD"),
        })
        third = self.root / ".scratch/001-demo/issues/03-third.md"
        third.write_text("# Third\n\n**Status:** ready-for-agent\n**Blocked by:** None.\n")
        pending = self.engine.admit_task_execution(third.relative_to(self.root).as_posix(),
                                                    resources=["serial-port:test"])
        self.assertEqual(pending["execution_observation"], "blocked")
        self.assertEqual(pending["waiting_for"], "resource")

    def test_atomic_claim_and_task_execution(self):
        worktree = Path(self.temporary.name) / "worker-atomic"
        self.command("git", "-C", str(self.root), "worktree", "add", "-qb", "feature/atomic", str(worktree))
        package = {
            "ticket": self.first_ticket, "owner": "worker-1", "kind": "developer",
            "baseline": git(worktree, "rev-parse", "HEAD"), "worktree": str(worktree),
            "branch": "feature/atomic", "scopes": ["firmware/first"],
            "context": ["GLOSSARY.md"], "check_commands": [["python3", "-c", "print('ok')"]],
            "next_step": "implement", "environment": {"offline": "true"},
            "limits": ["host only"],
        }
        package = input_fixtures.package(self.store, package)
        item = self.engine.admit_task_execution(self.first_ticket, contract=package)
        self.assertIsNotNone(item["claim"])
        self.assertEqual(len(self.store.list("claim")), 1)
        claim = self.store.list("claim")[0]
        status = self.store.get("execution-status", item["id"])
        self.assertEqual(claim["execution_id"], item["id"])
        self.assertEqual(status["claim_id"], claim["id"])

    def test_dependency_cycles_are_rejected(self):
        first = self.engine.admit_task_execution(self.first_ticket)
        second = self.engine.admit_task_execution(self.second_ticket, dependencies=[first["id"]])
        with self.store.transaction() as db:
            row = self.store.read(db, "execution-status", first["id"])
            row["dependencies"] = [second["id"]]
            self.store.put(db, "execution-status", first["id"], row)
            self.store.put(db, "task-execution", first["id"], row)
        third = self.root / ".scratch/001-demo/issues/03-third.md"
        third.write_text("# Third\n\n**Status:** ready-for-agent\n**Blocked by:** None.\n")
        with self.assertRaisesRegex(WorkflowError, "cycle"):
            self.engine.admit_task_execution(third.relative_to(self.root).as_posix(), dependencies=[first["id"]])

    def test_overview_uses_explicit_control_types(self):
        with self.store.transaction() as db:
            self.store.put(db, "control", "legacy-policy", {"type": "policy", "owner": "policy-owner"})
            self.store.put(db, "control", "legacy-budget", {"type": "policy", "efforts": []})
        data = overview.project(self.store)
        self.assertEqual(next(row for row in data["facts"]["control"] if row.get("type") == "coordinator")["owner"], "main")
        rendered = overview.markdown(data)
        self.assertIn("协调与资源", rendered)


if __name__ == "__main__":
    unittest.main()
