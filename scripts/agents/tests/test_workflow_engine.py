"""Exercise the live adapter through the real assigned-input and native gates."""

import hashlib
from datetime import datetime, timedelta, timezone
import json
import os
import sqlite3
from pathlib import Path
import subprocess
import sys
import unittest
import uuid
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import control
import execution_status
import integration
import state
import test_coordination as fixtures
import workflow_engine
from state import WorkflowError


class WorkflowEngineTests(unittest.TestCase):
    command = staticmethod(fixtures.CoordinationTests.command)
    ticket = fixtures.CoordinationTests.ticket
    package = fixtures.CoordinationTests.package

    def setUp(self):
        fixtures.CoordinationTests.setUp(self)
        self.engine = workflow_engine.WorkflowEngine(self.store, "main", 1, "coordinator")

    def native(self, number=1, *, active=True, age=0, turn=None):
        identifier = str(uuid.uuid4())
        path = Path(self.temporary.name) / (identifier + ".json")
        timestamp = (datetime.now(timezone.utc) - timedelta(seconds=age)).isoformat()
        path.write_text(json.dumps({"observed_at": timestamp, "snapshot": {
            "schemaVersion": 1, "thread": {"id": identifier, "hostId": "local",
                "cwd": str(self.worktrees[number - 1]), "status": {"type": "active" if active else "idle"}},
            "turns": [{"id": turn or str(uuid.uuid4()), "status": "inProgress" if active else "completed",
                "startedAt": datetime.now(timezone.utc).timestamp(),
                "completedAt": None if active else datetime.now(timezone.utc).timestamp(), "error": None}]}}))
        return path

    def binding_state(self):
        with self.store.transaction() as db:
            journal = ([tuple(row) for row in db.execute("SELECT * FROM objects ORDER BY kind,id")],
                       [tuple(row) for row in db.execute("SELECT * FROM events ORDER BY seq")])
        files = {str(path): path.read_bytes() for path in
                 (self.store.runtime_dir / "records").rglob("*.json")}
        return journal, files

    def assert_binding_rejected(self, claim, native, message):
        before = self.binding_state()
        with self.assertRaisesRegex(WorkflowError, message):
            self.engine.bind_executor(claim["id"], native)
        self.assertEqual(self.binding_state(), before)

    def test_claim_atomically_creates_observation_and_never_implies_running(self):
        claim = self.engine.admit_task_execution(self.package())
        history = execution_status.history(self.store, claim["execution_id"])
        self.assertEqual([row["status"] for row in history], ["planned"])
        self.assertEqual(history[-1]["admission"]["id"], claim["id"])
        self.assertEqual(self.store.list("task-execution"), [])
        with self.assertRaises(WorkflowError):
            self.engine.admit_task_execution(self.package())
        self.assertEqual(len(self.store.list("claim")), 1)

    def test_bind_requires_fresh_real_native_evidence_and_keeps_immutable_history(self):
        claim = self.engine.admit_task_execution(self.package())
        before = execution_status.history(self.store, claim["execution_id"])[0]
        for kwargs in ({"active": False}, {"age": 301}):
            with self.assertRaises(WorkflowError):
                self.engine.bind_executor(claim["id"], self.native(**kwargs))
        self.assertNotIn("running", [r["status"] for r in execution_status.history(self.store, claim["execution_id"])])
        native = self.native()
        running = self.engine.bind_executor(claim["id"], native)
        self.assertEqual(running["status"], "running")
        self.assertTrue(self.engine.bind_executor(claim["id"], native)["idempotent"])
        self.assertEqual(execution_status.history(self.store, claim["execution_id"])[0], before)
        self.assertEqual([r["status"] for r in execution_status.history(self.store, claim["execution_id"])],
                         ["planned", "ready", "running"])
        # A new turn is not the old execution; reconcile it explicitly.
        value = json.loads(native.read_text())
        value["snapshot"]["turns"][0]["id"] = str(uuid.uuid4())
        changed = native.with_name("new-turn.json")
        changed.write_text(json.dumps(value))
        before_rejected_bind = self.binding_state()
        with self.assertRaisesRegex(WorkflowError, "explicit stale/blocked"):
            self.engine.bind_executor(claim["id"], changed)
        self.assertEqual(self.binding_state(), before_rejected_bind)
        self.assert_binding_rejected(claim, changed, "explicit stale/blocked")
        self.assertEqual(self.store.get("claim", claim["id"])["native_evidence"]["turn"]["id"],
                         running["observation"]["turn_id"])
        self.assertTrue(self.engine.bind_executor(claim["id"], native)["idempotent"])

    def test_bound_native_identity_survives_original_temporary_evidence_removal(self):
        claim = self.engine.admit_task_execution(self.package())
        native = self.native()
        # Preserve formatting too: retention must not reserialize the envelope.
        raw = ("  " + native.read_text() + "\n\n").encode()
        native.write_bytes(raw)
        self.engine.bind_executor(claim["id"], native)
        bound = self.store.get("claim", claim["id"])
        native.unlink()
        retained = Path(bound["native_evidence"]["evidence_path"])
        self.assertTrue(retained.is_relative_to(self.store.runtime_dir))
        self.assertEqual(retained.read_bytes(), raw)
        self.assertEqual(integration._native_identity(bound), bound["native_thread_id"])
        self.assertEqual(self.engine.bind_executor(claim["id"], retained)["status"], "running")

    def test_rejected_bind_retains_preexisting_durable_evidence(self):
        claim = self.engine.admit_task_execution(self.package())
        native = self.native()
        self.engine.bind_executor(claim["id"], native)
        retained = Path(self.store.get("claim", claim["id"])["native_evidence"]["evidence_path"])
        raw = retained.read_bytes()
        # Existing artifact is reused before the outer lifecycle gate rejects.
        with self.store.transaction() as db:
            stored = self.store.read(db, "claim", claim["id"])
            stored["execution_id"] = None
            self.store.put(db, "claim", claim["id"], stored)
        self.assert_binding_rejected(claim, native, "Historical claim")
        self.assertEqual(retained.read_bytes(), raw)

    def test_native_evidence_symlink_collision_and_drift_rejections_preserve_state(self):
        claim = self.engine.admit_task_execution(self.package())
        native = self.native()
        raw = native.read_bytes()
        alias = native.with_name("source-alias.json")
        alias.symlink_to(native)
        self.assert_binding_rejected(claim, alias, "symlink")
        retained = self.store.runtime_dir / "records" / "native-evidence" / (
            hashlib.sha256(raw).hexdigest() + ".json")
        retained.parent.mkdir(exist_ok=True)
        for kind in ("collision", "symlink"):
            with self.subTest(kind=kind):
                if kind == "collision":
                    retained.write_bytes(b"Unrelated original artifact\n")
                else:
                    retained.symlink_to(native)
                self.assert_binding_rejected(claim, native, "collision|symlink")
                self.assertEqual(native.read_bytes(), raw)
                retained.unlink()
        directory = retained.parent
        directory.rmdir()
        outside = native.parent / "outside-evidence"
        outside.mkdir()
        directory.symlink_to(outside, target_is_directory=True)
        self.assert_binding_rejected(claim, native, "symlink")
        self.assertEqual(list(outside.iterdir()), [])

    def test_source_hash_drift_during_real_bind_is_rejected_without_writes(self):
        claim = self.engine.admit_task_execution(self.package())
        native = self.native()
        read_bytes = Path.read_bytes
        def replace_after_read(path):
            raw = read_bytes(path)
            if path == native:
                native.write_bytes(raw + b" ")
            return raw
        with mock.patch.object(Path, "read_bytes", replace_after_read):
            self.assert_binding_rejected(claim, native, "changed during binding")

    def test_artifact_write_failure_rolls_back_binding_and_removes_only_new_file(self):
        claim = self.engine.admit_task_execution(self.package())
        native = self.native()
        before = self.binding_state()
        with mock.patch.object(control.os, "fsync", side_effect=OSError("fixture disk failure")):
            with self.assertRaisesRegex(OSError, "fixture disk failure"):
                self.engine.bind_executor(claim["id"], native)
        self.assertEqual(self.binding_state(), before)

    def test_rejected_bind_cleanup_serializes_a_retry_at_the_unlink_boundary(self):
        claim = self.engine.admit_task_execution(self.package())
        native = self.native()
        ticket = self.worktrees[0] / claim["ticket"]
        original_ticket = ticket.read_bytes()
        ticket.write_bytes(original_ticket + b"\nChanged after admission\n")
        original_unlink = Path.unlink
        retry = None
        held_lock = []
        def retry_at_unlink(path, *args, **kwargs):
            nonlocal retry
            if path.parent.name == "native-evidence":
                ticket.write_bytes(original_ticket)
                # Probe the actual journal lock without waiting for its timeout.
                competing = sqlite3.connect(self.store.db_path, timeout=0, isolation_level=None)
                try:
                    try:
                        competing.execute("BEGIN IMMEDIATE")
                    except sqlite3.OperationalError as error:
                        self.assertIn("locked", str(error))
                        held_lock.append(True)
                    else:
                        held_lock.append(False)
                        competing.rollback()
                        retry = self.engine.bind_executor(claim["id"], native)
                finally:
                    competing.close()
            return original_unlink(path, *args, **kwargs)
        with mock.patch.object(Path, "unlink", retry_at_unlink):
            with self.assertRaisesRegex(WorkflowError, "ticket changed"):
                self.engine.bind_executor(claim["id"], native)
        # The same real retry succeeds once the rejected attempt has unwound.
        if retry is None:
            retry = self.engine.bind_executor(claim["id"], native)
        bound = self.store.get("claim", claim["id"])
        self.assertEqual(retry["status"], "running")
        self.assertEqual(integration._native_identity(bound), bound["native_thread_id"])
        self.assertEqual(held_lock, [True])

    def commit_fault(self, *, committed):
        original_connect = sqlite3.connect
        def connect(*args, **kwargs):
            base = kwargs.get("factory", sqlite3.Connection)
            class FaultConnection(base):
                def commit(self):
                    if committed:
                        super().commit()
                    raise WorkflowError("fixture commit exception")
            kwargs["factory"] = FaultConnection
            return original_connect(*args, **kwargs)
        return mock.patch.object(state.sqlite3, "connect", side_effect=connect)

    def test_precommit_failure_rolls_back_binding_and_new_artifact(self):
        claim = self.engine.admit_task_execution(self.package())
        native = self.native()
        before = self.binding_state()
        with self.commit_fault(committed=False):
            with self.assertRaisesRegex(WorkflowError, "fixture commit exception"):
                self.engine.bind_executor(claim["id"], native)
        after = self.binding_state()
        self.assertEqual(after[0], before[0])
        for path, raw in before[1].items():
            self.assertEqual(after[1][path], raw)
        # Store's existing immutable execution orphans remain for reconciliation;
        # only the newly created, uncommitted native artifact belongs to cleanup.
        self.assertEqual(list((self.store.runtime_dir / "records" / "native-evidence").glob("*.json")), [])

    def test_postcommit_exception_preserves_committed_binding_evidence(self):
        claim = self.engine.admit_task_execution(self.package())
        native = self.native()
        with self.commit_fault(committed=True):
            with self.assertRaisesRegex(WorkflowError, "fixture commit exception"):
                self.engine.bind_executor(claim["id"], native)
        bound = self.store.get("claim", claim["id"])
        self.assertEqual(integration._native_identity(bound), bound["native_thread_id"])
        self.assertEqual(execution_status.history(self.store, claim["execution_id"])[-1]["status"], "running")

    def test_cleanup_failure_preserves_original_rejection_and_journal_rollback(self):
        claim = self.engine.admit_task_execution(self.package())
        native = self.native()
        value = json.loads(native.read_text())
        value["snapshot"]["turns"][0]["error"] = {"message": "fixture native error"}
        native.write_text(json.dumps(value))
        before_journal = self.binding_state()[0]
        with mock.patch.object(Path, "unlink", side_effect=OSError("fixture unlink failure")):
            with self.assertRaisesRegex(WorkflowError, "Invalid bound native observation") as raised:
                self.engine.bind_executor(claim["id"], native)
        self.assertEqual(self.binding_state()[0], before_journal)
        self.assertTrue(any("fixture unlink failure" in note for note in raised.exception.__notes__))
        self.assertNotIn("native_evidence", self.store.get("claim", claim["id"]))

    def trace_native_fsync(self, synchronized, *, reject_path=None):
        original_open, original_fsync = os.open, os.fsync
        descriptors = {}
        def tracked_open(path, *args, **kwargs):
            descriptor = original_open(path, *args, **kwargs)
            descriptors[descriptor] = Path(path)
            return descriptor
        def tracked_fsync(descriptor):
            path = descriptors.get(descriptor)
            synchronized.append(path)
            if path == reject_path:
                raise OSError("fixture parent fsync failure")
            return original_fsync(descriptor)
        return mock.patch.multiple(control.os, open=tracked_open, fsync=tracked_fsync)

    def test_first_retention_directory_creation_synchronizes_its_parent(self):
        claim = self.engine.admit_task_execution(self.package())
        directory = self.store.runtime_dir / "records" / "native-evidence"
        self.assertFalse(directory.exists())
        synchronized = []
        with self.trace_native_fsync(synchronized):
            result = self.engine.bind_executor(claim["id"], self.native())
        self.assertEqual(result["status"], "running")
        self.assertIn(directory.parent, synchronized)
        self.assertIn(directory, synchronized)

    def test_retention_directory_parent_fsync_failure_rejects_without_binding(self):
        claim = self.engine.admit_task_execution(self.package())
        native = self.native()
        before = self.binding_state()
        parent = self.store.runtime_dir / "records"
        with self.trace_native_fsync([], reject_path=parent):
            with self.assertRaisesRegex(OSError, "fixture parent fsync failure"):
                self.engine.bind_executor(claim["id"], native)
        self.assertEqual(self.binding_state(), before)
        # mkdir succeeded before the failed sync. Reusing that directory on a
        # later successful bind must still persist the previously failed entry.
        self.assertTrue((parent / "native-evidence").is_dir())
        synchronized = []
        with self.trace_native_fsync(synchronized):
            retry = self.engine.bind_executor(claim["id"], native)
        self.assertEqual(retry["status"], "running")
        self.assertIn(parent, synchronized)

    def test_retained_file_fsync_failure_removes_only_the_new_native_artifact(self):
        claim = self.engine.admit_task_execution(self.package())
        native = self.native()
        before = self.binding_state()
        artifact = self.store.runtime_dir / "records" / "native-evidence" / (
            hashlib.sha256(native.read_bytes()).hexdigest() + ".json")
        with self.trace_native_fsync([], reject_path=artifact):
            with self.assertRaisesRegex(OSError, "fixture parent fsync failure"):
                self.engine.bind_executor(claim["id"], native)
        self.assertEqual(self.binding_state(), before)
        self.assertFalse(artifact.exists())

    def test_retry_synchronizes_an_orphan_from_failed_file_sync_and_cleanup(self):
        claim = self.engine.admit_task_execution(self.package())
        native = self.native()
        artifact = self.store.runtime_dir / "records" / "native-evidence" / (
            hashlib.sha256(native.read_bytes()).hexdigest() + ".json")
        before_journal = self.binding_state()[0]
        with self.trace_native_fsync([], reject_path=artifact), mock.patch.object(
                Path, "unlink", side_effect=OSError("fixture unlink failure")):
            with self.assertRaisesRegex(OSError, "fixture parent fsync failure"):
                self.engine.bind_executor(claim["id"], native)
        self.assertEqual(self.binding_state()[0], before_journal)
        self.assertTrue(artifact.is_file())
        synchronized = []
        with self.trace_native_fsync(synchronized):
            retry = self.engine.bind_executor(claim["id"], native)
        self.assertEqual(retry["status"], "running")
        self.assertIn(artifact, synchronized)
        self.assertIn(artifact.parent, synchronized)
        bound = self.store.get("claim", claim["id"])
        self.assertEqual(integration._native_identity(bound), bound["native_thread_id"])

    def test_historical_and_missing_history_bind_rejections_preserve_journal(self):
        claim = self.engine.admit_task_execution(self.package())
        native = self.native()
        for execution_id, message in ((None, "Historical claim"), ("missing-execution", "atomic initial")):
            with self.subTest(execution_id=execution_id):
                with self.store.transaction() as db:
                    stored = self.store.read(db, "claim", claim["id"])
                    stored["execution_id"] = execution_id
                    self.store.put(db, "claim", claim["id"], stored)
                self.assert_binding_rejected(claim, native, message)

    def test_blocked_and_stale_bind_rejections_preserve_journal(self):
        claim = self.engine.admit_task_execution(self.package())
        native = self.native()
        latest = self.engine.bind_executor(claim["id"], native)
        for status in ("blocked", "stale"):
            with self.subTest(status=status):
                latest = execution_status.transition(self.store, "main", 1, claim["execution_id"], status,
                    expected=latest["id"], reason="Fixture interruption", responsible="fixture-owner",
                    next_action="Reconcile explicitly", recovery_conditions="New verified turn",
                    limitations=["Isolated fixture only"])
                self.assert_binding_rejected(claim, native, "Resolve the existing")

    def test_terminal_bind_rejections_preserve_journal(self):
        for number, status in enumerate(("succeeded", "failed"), 1):
            with self.subTest(status=status):
                claim = self.engine.admit_task_execution(self.package(number))
                native = self.native(number)
                running = self.engine.bind_executor(claim["id"], native)
                argv = [sys.executable, "-c", "print('fixture check'); raise SystemExit(%d)" % (number - 1)]
                started = datetime.now(timezone.utc).isoformat()
                result = subprocess.run(argv, capture_output=True, text=True)
                log = Path(self.temporary.name) / (status + ".log")
                log.write_text(result.stdout + result.stderr)
                record = {"id": "check-" + status, "status": "passed" if number == 1 else "failed",
                    "commit": claim["baseline"], "checker_provenance": {"claim_id": claim["id"]},
                    "results": [{"argv": argv, "exit_code": result.returncode, "started_at": started,
                        "ended_at": datetime.now(timezone.utc).isoformat(), "log_path": str(log),
                        "log_sha256": hashlib.sha256(log.read_bytes()).hexdigest()}]}
                with self.store.transaction() as db:
                    self.store.save_record(db, "check", record["id"], record)
                terminal = self.engine.record_result(claim["execution_id"], status,
                    expected=running["id"], evidence={"kind": "check", "id": record["id"]})
                self.assertEqual(terminal["status"], status)
                self.assert_binding_rejected(claim, native, "Resolve the existing")

    def test_native_validation_failure_does_not_append_ready(self):
        claim = self.engine.admit_task_execution(self.package())
        native = self.native()
        value = json.loads(native.read_text())
        # control.bind accepts inProgress, but execution's stronger native gate rejects error.
        value["snapshot"]["turns"][0]["error"] = {"message": "fixture error"}
        native.write_text(json.dumps(value))
        self.assert_binding_rejected(claim, native, "Invalid bound native observation")

    def test_lifecycle_rejection_after_binding_rolls_back_claim_and_events(self):
        claim = self.engine.admit_task_execution(self.package())
        # A ticket changed in the assigned worktree is rejected by the existing
        # ready transition after control.bind has executed within the transaction.
        ticket = self.worktrees[0] / claim["ticket"]
        ticket.write_text(ticket.read_text() + "\nChanged after admission\n")
        self.assert_binding_rejected(claim, self.native(), "ticket changed")

    def test_parallel_claims_and_operation_capacity_share_the_original_budget(self):
        first = self.engine.admit_task_execution(self.package())
        second = self.engine.admit_task_execution(self.package(2))
        self.engine.bind_executor(first["id"], self.native(1))
        self.engine.bind_executor(second["id"], self.native(2))
        with self.assertRaisesRegex(WorkflowError, "Capacity"):
            self.engine.admit_task_execution(self.package(3))
        self.assertEqual(sum(row["status"] == "active" for row in self.store.list("claim")), 2)

    def test_foreign_generation_cannot_admit_or_plan(self):
        engine = workflow_engine.WorkflowEngine(self.store, "other", 2, "coordinator")
        with self.assertRaises(WorkflowError):
            engine.admit_task_execution(self.package())
        with self.assertRaises(WorkflowError):
            engine.reconcile()
        self.assertEqual(self.store.list("claim"), [])

    def test_local_blocker_does_not_hide_independent_ready_frontier(self):
        self.ticket(1).write_text("# Blocked\n**Status:** ready-for-agent\n**Blocked by:** External/network.\n")
        self.engine.sync()
        result = self.engine.reconcile()
        dispatches = [item for item in result["actions"] if item["action"] == "dispatch"]
        self.assertTrue(dispatches, result)
        self.assertFalse(any(item.get("ticket") == str(self.ticket(1).relative_to(self.root)) for item in dispatches))
        self.assertEqual(result["workflow_state"], "ACTION_REQUIRED")
        self.assertEqual(self.store.list("execution"), [])

    def test_reconcile_preserves_pending_events_and_unknown_resource_occupancy(self):
        with self.store.transaction() as db:
            self.store.put(db, "event-receipt", "historical", {"id": "historical", "status": "pending"})
            operation = self.store.reserve_operation(db, "main", 1, {}, "Unknown historical occupancy")
        self.engine.sync()
        self.engine.reconcile()
        self.assertEqual(self.store.get("event-receipt", "historical")["status"], "pending")
        self.assertEqual(self.store.get("operation", operation["id"]), operation)
        self.assertEqual(self.store.list("execution"), [])

    def test_results_need_supported_immutable_evidence_and_never_release_claim(self):
        claim = self.engine.admit_task_execution(self.package())
        running = self.engine.bind_executor(claim["id"], self.native())
        with self.assertRaises(WorkflowError):
            self.engine.record_result(claim["execution_id"], "succeeded", expected=running["id"],
                                      evidence={"kind": "check", "id": "missing"})
        self.assertEqual(self.store.get("claim", claim["id"])["status"], "active")
        self.assertEqual(execution_status.history(self.store, claim["execution_id"])[-1], running)

    def test_existing_plan_pr_and_recovery_actions_are_not_filtered(self):
        # The original planner's full obligations are preserved verbatim.
        from unittest.mock import patch
        value = {"can_finish": False, "outcome": "action_required", "actions": [
            {"action": "register_pr_delivery", "integration": "fixed-input"},
            {"action": "wait_retry", "retry_at": "2030-01-01T00:00:00Z"}],
            "waiting": [{"reason": "external"}]}
        with patch.object(control, "plan", return_value=value):
            result = self.engine.reconcile()
        for key in value:
            self.assertEqual(result[key], value[key])

    def test_cli_finish_is_actionable_and_identity_is_read_only(self):
        args = [sys.executable, "-B", workflow_engine.__file__, "--root", str(self.root),
                "--owner", "main", "--generation", "1", "--thread-id", "coordinator"]
        before = self.store.db_path.read_bytes()
        identity = subprocess.run([*args, "identity"], capture_output=True, text=True)
        self.assertEqual(identity.returncode, 0, identity.stderr)
        self.assertEqual(before, self.store.db_path.read_bytes())
        self.assertEqual(json.loads(identity.stdout)["runtime"]["checkout"],
                         str(Path(workflow_engine.__file__).resolve().parents[2]))
        finish = subprocess.run([*args, "reconcile", "--finish"], capture_output=True, text=True)
        self.assertEqual(finish.returncode, 3, finish.stderr + finish.stdout)
        self.assertFalse(json.loads(finish.stdout)["can_finish"])

    def test_cli_does_not_create_a_missing_journal(self):
        directory = Path(self.temporary.name) / "no-journal"
        directory.mkdir()
        self.command("git", "init", "-q", str(directory))
        result = subprocess.run([sys.executable, "-B", workflow_engine.__file__, "--root", str(directory),
            "--owner", "main", "--generation", "1", "--thread-id", "coordinator", "identity"],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertFalse((directory / ".agent-runtime").exists())


if __name__ == "__main__":
    unittest.main()
