"""Admission, fencing and failure tests use real temporary Git worktrees."""

import concurrent.futures
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run as coordinator
from state import Store, WorkflowError, git
import tracker


class CoordinationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "repo"
        self.root.mkdir()
        self.command("git", "init", "-q", str(self.root))
        self.command("git", "-C", str(self.root), "config", "user.name", "Workflow Test")
        self.command("git", "-C", str(self.root), "config", "user.email", "workflow@example.invalid")
        (self.root / ".gitignore").write_text(".agent-runtime/\n")
        (self.root / "GLOSSARY.md").write_text("# Glossary\n")
        self.effort = ".scratch/001-demo"
        directory = self.root / self.effort
        (directory / "issues").mkdir(parents=True)
        (directory / "spec.md").write_text("# Demo\nStatus: active\n")
        for number in range(1, 5):
            self.ticket(number).write_text(f"# {number} — Task\n\n**Status:** ready-for-agent\n**Blocked by:** None.\n\n## Acceptance Criteria\n- [ ] Evidence\n")
        self.command("git", "-C", str(self.root), "add", ".")
        self.command("git", "-C", str(self.root), "commit", "-qm", "fixture")
        self.baseline = git(self.root, "rev-parse", "HEAD")
        self.worktrees = []
        for number in range(1, 5):
            path = Path(self.temporary.name) / f"worker-{number}"
            self.command("git", "-C", str(self.root), "worktree", "add", "-qb", f"feature/task-{number}", str(path))
            self.worktrees.append(path)
        self.store = Store(self.root)
        coordinator.initialize(self.store, "main", 4, efforts=[self.effort])

    @staticmethod
    def command(*args):
        subprocess.run(args, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def ticket(self, number):
        return self.root / self.effort / "issues" / f"{number:02d}-task.md"

    def package(self, number=1, **changes):
        return {"ticket": str(self.ticket(number).relative_to(self.root)), "owner": f"worker-{number}",
                "kind": "developer", "baseline": self.baseline, "worktree": str(self.worktrees[number - 1]),
                "branch": f"feature/task-{number}", "scopes": [f"firmware/app-{number}"],
                "context": ["GLOSSARY.md"], "check_commands": [["python3", "-c", "print('checked')"]],
                "environment": {"offline": "true"}, "limits": ["No hardware acceptance"],
                "next_step": "Implement and test", **changes}

    def claim(self, number=1, **changes):
        return coordinator.claim(self.store, "main", 1, self.package(number, **changes))

    def test_parallel_claim_is_atomic_across_processes(self):
        first = self.package()
        second = self.package(2, ticket=first["ticket"])
        paths = []
        for number, package in enumerate((first, second)):
            path = Path(self.temporary.name) / f"contract-{number}.json"
            path.write_text(json.dumps(package))
            paths.append(path)
        def invoke(path):
            return subprocess.run([sys.executable, str(Path(coordinator.__file__)), "--root", str(self.root),
                                   "claim", "--owner", "main", "--generation", "1", "--contract", str(path)],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE).returncode
        with concurrent.futures.ThreadPoolExecutor() as pool:
            codes = list(pool.map(invoke, paths))
        self.assertEqual(sorted(codes), [0, 2])
        self.assertEqual(len(self.store.list("claim")), 1)

    def test_linked_worktrees_share_state_and_reject_scope_overlap(self):
        first = self.claim(scopes=["firmware/shared"])
        self.assertEqual(Store(self.worktrees[1]).db_path, self.store.db_path)
        with self.assertRaisesRegex(WorkflowError, "Write conflict"):
            self.claim(2, scopes=["firmware/shared/header.hpp"])
        second = self.claim(2)
        self.assertNotEqual(first["worktree"], second["worktree"])
        with self.assertRaisesRegex(WorkflowError, "Capacity"):
            self.claim(3)

    def test_all_task_kinds_and_operations_share_runtime_budget(self):
        self.claim(kind="research")
        with self.store.transaction() as db:
            operation = self.store.reserve_operation(db, "main", 1, {"builds": 1}, "independent review/build")
        with self.assertRaisesRegex(WorkflowError, "Capacity"):
            self.claim(2, kind="review")
        with self.store.transaction() as db:
            self.store.finish_operation(db, operation["id"], "stopped")
        self.claim(2, kind="review")

    def test_budget_decrease_retains_occupancy_and_increase_obeys_hard_limit(self):
        self.claim()
        self.claim(2)
        coordinator.configure_budget(self.store, "main", 1, {"workers": 1}, "reduce contention")
        self.assertEqual(len([item for item in self.store.list("claim") if item["status"] == "active"]), 2)
        with self.assertRaises(WorkflowError):
            self.claim(3)
        with self.assertRaisesRegex(WorkflowError, "coordinator"):
            coordinator.configure_budget(self.store, "main", 1, {"workers": 4}, "runtime only supports four total")
        coordinator.configure_budget(self.store, "main", 1, {"workers": 3, "cpu": 3}, "measured spare capacity")
        self.claim(3)

    def test_generic_finish_cannot_break_device_recovery(self):
        with self.store.transaction() as db:
            operation = self.store.reserve_operation(db, "main", 1, {}, "device")
            self.store.put(db, "device", "board", {"state": "recovery", "operation_id": operation["id"]})
        with self.assertRaisesRegex(WorkflowError, "device release/recover"):
            with self.store.transaction() as db:
                coordinator.finish_generic_operation(self.store, db, operation["id"], "stopped")
        self.assertEqual(self.store.get("operation", operation["id"])["status"], "active")
        with self.store.transaction() as db:
            self.store.put(db, "device", "board", {"state": "released", "operation_id": operation["id"]})
            coordinator.finish_generic_operation(self.store, db, operation["id"], "reconciled")
        self.assertEqual(self.store.get("operation", operation["id"])["status"], "released")

    def test_old_generation_never_reissues_on_heartbeat_expiry(self):
        item = self.claim()
        with self.store.transaction() as db:
            item["updated_at"] = "2000-01-01T00:00:00+00:00"
            self.store.put(db, "claim", item["id"], item)
        with self.assertRaisesRegex(WorkflowError, "already claimed"):
            self.claim()
        with self.assertRaises(WorkflowError):
            coordinator.takeover(self.store, "replacement", 1, "unknown process state")
        replacement = coordinator.takeover(self.store, "replacement", 1, "native executors stopped and outputs inspected", True)
        self.assertEqual(replacement["generation"], 2)
        with self.assertRaisesRegex(WorkflowError, "Old"):
            coordinator.heartbeat(self.store, item["id"], item["token"], "old executor")
        with self.assertRaises(WorkflowError):
            coordinator.claim(self.store, "main", 1, self.package(2))
        self.assertEqual(self.store.get("claim", item["id"])["status"], "suspended")
        coordinator.release(self.store, "replacement", 2, item["id"], item["token"], "cancelled", "verified stopped", True)
        coordinator.claim(self.store, "replacement", 2, self.package())

    def test_design_change_and_stop_require_safe_handoff(self):
        item = self.claim()
        self.ticket(1).write_text(self.ticket(1).read_text() + "\nChanged acceptance\n")
        result = coordinator.heartbeat(self.store, item["id"], item["token"], "continue")
        self.assertEqual(result["status"], "suspended")
        with self.assertRaises(WorkflowError):
            coordinator.release(self.store, "main", 1, item["id"], item["token"], "cancelled", "stop requested")
        coordinator.release(self.store, "main", 1, item["id"], item["token"], "cancelled", "worker and descendants stopped", True)
        with self.store.transaction() as db:
            current = self.store.read(db, "control", "coordinator")
            current["stopping"] = True
            self.store.put(db, "control", "coordinator", current)
        with self.assertRaisesRegex(WorkflowError, "stopped"):
            self.claim(2)

    def test_resume_coordinator_clears_global_stop(self):
        with self.store.transaction() as db:
            current = self.store.read(db, "control", "coordinator")
            current["stopping"] = True
            self.store.put(db, "control", "coordinator", current)
        with self.assertRaisesRegex(WorkflowError, "stopped"):
            self.claim(1)
        resumed = coordinator.resume_coordinator(self.store, "main", 1, "verified replacement freeze ended")
        self.assertFalse(resumed["stopping"])
        self.claim(1)

    def test_resume_coordinator_validates_identity_reason_and_preserves_state(self):
        item = self.claim()
        with self.store.transaction() as db:
            operation = self.store.reserve_operation(db, "main", 1, {"cpu": 1}, "held for handoff")
            current = self.store.read(db, "control", "coordinator")
            current["stopping"] = True
            self.store.put(db, "control", "coordinator", current)
            self.store.put(db, "ticket-control", item["ticket"], {"ticket": item["ticket"], "state": "paused", "reason": "handoff"})
        with self.assertRaises(WorkflowError):
            coordinator.resume_coordinator(self.store, "other", 1, "resume")
        with self.assertRaises(WorkflowError):
            coordinator.resume_coordinator(self.store, "main", 99, "resume")
        with self.assertRaisesRegex(WorkflowError, "reason"):
            coordinator.resume_coordinator(self.store, "main", 1, "")
        resumed = coordinator.resume_coordinator(self.store, "main", 1, "verified replacement freeze ended")
        self.assertEqual((resumed["owner"], resumed["generation"]), ("main", 1))
        self.assertFalse(resumed["stopping"])
        self.assertEqual(self.store.get("device", "missing"), None)
        self.assertEqual(self.store.get("operation", operation["id"])["status"], "active")
        self.assertEqual(self.store.get("ticket-control", item["ticket"])["state"], "paused")
        with self.assertRaisesRegex(WorkflowError, "already running"):
            coordinator.resume_coordinator(self.store, "main", 1, "repeat")
        self.assertEqual(self.store.get("ticket-control", item["ticket"])["state"], "paused")

    def test_resume_coordinator_cli_rejects_stale_identity_and_empty_reason(self):
        with self.store.transaction() as db:
            current = self.store.read(db, "control", "coordinator")
            current["stopping"] = True
            self.store.put(db, "control", "coordinator", current)
        command = [sys.executable, str(Path(coordinator.__file__)), "--root", str(self.root),
                   "resume-coordinator", "--owner", "main", "--generation", "1",
                   "--reason", "post-restart recovery"]
        completed = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertFalse(json.loads(completed.stdout)["stopping"])
        stale = subprocess.run([sys.executable, str(Path(coordinator.__file__)), "--root", str(self.root),
                                "resume-coordinator", "--owner", "other", "--generation", "1", "--reason", "stale"],
                               capture_output=True, text=True)
        self.assertEqual(stale.returncode, 2)
        empty = subprocess.run(command[:-1] + [""], capture_output=True, text=True)
        self.assertEqual(empty.returncode, 2)

    def test_tracker_cycles_external_blockers_and_human_responsibility(self):
        self.ticket(1).write_text("# First\nStatus: ready-for-agent\nBlocked by: [second](02-task.md)\n")
        self.ticket(2).write_text("# Second\nStatus: ready-for-agent\nBlocked by: [first](01-task.md)\n")
        self.assertTrue(any("cycle" in reason for reason in tracker.reasons(self.root, self.package()["ticket"])))
        self.ticket(3).write_text("# Third\nStatus: ready-for-human\nBlocked by: 需要实际触摸与外部主机\n")
        rows = coordinator.ready(self.store)
        self.assertFalse(next(row for row in rows if row["ticket"] == self.package(3)["ticket"])["ready"])
        self.ticket(2).write_text("# Second\nStatus: wontfix\nBlocked by: None.\n")
        self.assertTrue(any("wontfix" in reason for reason in tracker.reasons(self.root, self.package()["ticket"])))

    def test_new_matt_request_extends_authorization_without_resetting_occupancy(self):
        item = self.claim()
        directory = self.root / ".scratch/002-followup"
        (directory / "issues").mkdir(parents=True)
        (directory / "spec.md").write_text("# New user request\nStatus: active\n")
        ticket = directory / "issues/01-followup.md"
        ticket.write_text("# Followup\nStatus: ready-for-agent\nBlocked by: None.\n")
        relative = str(ticket.relative_to(self.root))
        with self.assertRaisesRegex(WorkflowError, "outside"):
            self.claim(2, ticket=relative)
        for owner, generation, efforts, reason in (("old", 1, [str(directory)], "new goal"),
                                                  ("main", 1, [".scratch"], "new goal"),
                                                  ("main", 1, [str(directory)], "")):
            with self.assertRaises(WorkflowError):
                coordinator.authorize_efforts(self.store, owner, generation, efforts, reason)
        coordinator.authorize_efforts(self.store, "main", 1, [str(directory)], "User requested the followup in Matt")
        self.claim(2, ticket=relative)
        self.assertEqual(self.store.get("claim", item["id"])["status"], "active")
        self.assertEqual(len(self.store.list("claim")), 2)

    def test_exact_baseline_scope_and_clean_worktree_enforced(self):
        for changes in ({"baseline": "HEAD"}, {"scopes": ["../escape"]}, {"scopes": ["firmware/**"]},
                        {"worktree": str(self.root)}, {"resources": {"workers": 0}}):
            with self.subTest(changes=changes), self.assertRaises(WorkflowError):
                self.claim(**changes)
        (self.worktrees[0] / "uncommitted.txt").write_text("unreviewed")
        with self.assertRaisesRegex(WorkflowError, "clean"):
            self.claim()

    def test_new_claims_require_feature_branches(self):
        item = self.claim()
        self.assertEqual(item["branch"], "feature/task-1")
        self.command("git", "-C", str(self.root), "branch", "-m", "fixture/base")
        # Invalid names are created only in this test's temporary Git repository.
        for branch in ("codex/legacy", "main", "features/plural"):
            with self.subTest(branch=branch):
                self.command("git", "-C", str(self.worktrees[1]), "branch", "-m", branch)
                with self.assertRaisesRegex(WorkflowError, "feature/"):
                    self.claim(2, branch=branch)
        self.assertEqual(len(self.store.list("claim")), 1)

    def test_subdirectories_cannot_impersonate_independent_worktrees(self):
        for name in ("left", "right"):
            (self.worktrees[0] / name).mkdir()
        with self.assertRaisesRegex(WorkflowError, "root of an independent"):
            self.claim(worktree=str(self.worktrees[0] / "left"))
        self.assertEqual(self.store.list("claim"), [])

    def test_projection_rejects_tampered_command_logs(self):
        from overview import project
        import hashlib
        log = Path(self.temporary.name) / "command.log"
        log.write_text("real result")
        with self.store.transaction() as db:
            for kind, status in (("check", "passed"), ("integration", "integrated")):
                self.store.save_record(db, kind, "real-" + kind, {
                    "id": "real-" + kind, "status": status, "results": [
                        {"log_path": str(log), "log_sha256": hashlib.sha256(log.read_bytes()).hexdigest(), "exit_code": 0}]})
        for kind in ("check", "integration"):
            self.assertEqual(project(self.store)["facts"][kind][0]["record_integrity"], "verified")
        log.write_text("tampered")
        for kind in ("check", "integration"):
            self.assertIn("STALE", project(self.store)["facts"][kind][0]["record_integrity"])

    def test_immutable_packages_and_stale_projection_preserve_failures(self):
        item = self.claim()
        from overview import generate, project
        with self.store.transaction() as db:
            item["updated_at"] = "2000-01-01T00:00:00+00:00"
            self.store.put(db, "claim", item["id"], item)
            self.store.save_record(db, "check", "failed-attempt", {"id": "failed-attempt", "status": "FAIL"})
        data = project(self.store)
        self.assertIn("STALE", data["facts"]["claim"][0]["activity"])
        self.assertEqual(data["facts"]["check"][0]["status"], "FAIL")
        self.assertTrue(generate(self.store)["changed"])
        self.assertFalse(generate(self.store)["changed"])
        with self.assertRaises(WorkflowError):
            with self.store.transaction() as db:
                self.store.save_record(db, "check", "failed-attempt", {"status": "PASS"})

    def test_projection_keeps_retries_and_marks_missing_evidence_stale(self):
        from overview import project
        import hashlib
        report = Path(self.temporary.name) / "restore-report.json"
        report.write_text('{"status":"FAIL","reason":"wrong image"}')
        with self.store.transaction() as db:
            self.store.save_record(db, "device_attempt", "wrong-image", {
                "id": "wrong-image", "status": "FAIL", "stage": "preflight", "report_path": str(report),
                "report_sha256": hashlib.sha256(report.read_bytes()).hexdigest(), "physical_verified": False})
            self.store.save_record(db, "check", "missing-command", {"id": "missing-command", "status": "passed"})
            self.store.save_record(db, "build", "missing-candidate", {
                "id": "missing-candidate", "status": "built_candidate", "results": []})
            self.store.save_record(db, "device_attempt", "second-attempt", {
                "id": "second-attempt", "status": "RECORDED", "physical_verified": False})
        facts = project(self.store)["facts"]
        self.assertEqual(len(facts["device_attempt"]), 2)
        self.assertEqual(facts["device_attempt"][1]["status"], "FAIL")
        self.assertIn("STALE", facts["check"][0]["record_integrity"])
        self.assertIn("STALE", facts["build"][0]["record_integrity"])
        report.unlink()
        self.assertIn("STALE", project(self.store)["facts"]["device_attempt"][1]["record_integrity"])

    def test_ready_persists_explainable_waiting_order_and_default_priority(self):
        first = self.ticket(1)
        first.write_text(first.read_text() + "\nPriority: 20\n")
        rows = coordinator.ready(self.store)
        self.assertEqual(rows[0]["ticket"], str(first.relative_to(self.root)))
        waiting_since = rows[0]["waiting_since"]
        self.assertIn("priority=20", rows[0]["selection_reason"])
        rows_again = coordinator.ready(self.store)
        self.assertEqual(next(r for r in rows_again if r["ticket"] == rows[0]["ticket"])["waiting_since"], waiting_since)
        self.assertEqual(self.store.list("queue")[0]["ticket"], rows[0]["ticket"])

    def test_ticket_pause_resume_keeps_active_lease_occupied(self):
        item = self.claim()
        ticket = str(self.ticket(2).relative_to(self.root))
        coordinator.set_ticket_state(self.store, "main", 1, ticket, "paused", "waiting for user decision")
        paused = next(row for row in coordinator.ready(self.store) if row["ticket"] == ticket)
        self.assertFalse(paused["ready"])
        self.assertIn("Ticket paused", " ".join(paused["waiting"]))
        self.assertEqual(self.store.get("claim", item["id"])["status"], "active")
        coordinator.set_ticket_state(self.store, "main", 1, ticket, "resumed", "decision received")
        resumed = next(row for row in coordinator.ready(self.store) if row["ticket"] == ticket)
        self.assertTrue(resumed["ready"])

    def test_repeated_heartbeat_does_not_create_or_release_lease(self):
        item = self.claim()
        first = coordinator.heartbeat(self.store, item["id"], item["token"], "same step")
        second = coordinator.heartbeat(self.store, item["id"], item["token"], "same step")
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(len([row for row in self.store.list("claim") if row["status"] != "released"]), 1)

    def test_paused_claim_heartbeat_reports_safe_point_and_resume_continues(self):
        item = self.claim()
        ticket = str(self.ticket(1).relative_to(self.root))
        coordinator.set_ticket_state(self.store, "main", 1, ticket, "paused", "hold for review")
        paused = coordinator.heartbeat(self.store, item["id"], item["token"], "work")
        self.assertEqual(paused["status"], "active")
        self.assertIn("Ticket paused", paused["next_step"])
        coordinator.set_ticket_state(self.store, "main", 1, ticket, "resumed", "review complete")
        resumed = coordinator.heartbeat(self.store, item["id"], item["token"], "continue")
        self.assertEqual(resumed["next_step"], "continue")

    def test_priority_change_updates_persisted_queue_sort_key(self):
        rows = coordinator.ready(self.store)
        first_ticket = self.ticket(1)
        first_ticket.write_text(first_ticket.read_text() + "\nPriority: 1\n")
        refreshed = coordinator.ready(self.store)
        first = next(row for row in refreshed if row["ticket"] == str(first_ticket.relative_to(self.root)))
        self.assertEqual(first["priority"], 1)
        self.assertIn("priority=1", first["selection_reason"])


if __name__ == "__main__":
    unittest.main()
