"""Isolated real Store/SQLite, native snapshots and concurrent CLI writers."""
from datetime import datetime, timedelta, timezone
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts/agents"))
from scripts.agents import execution_status as execution
from scripts.agents import state

CLI = ROOT / "scripts/agents/execution_status.py"


class ExecutionStatusTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="execution-status-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        self.store = state.Store(self.root)
        self.ticket = ".scratch/042-execution-status/issues/01-execution-status.md"
        path = self.root / self.ticket
        path.parent.mkdir(parents=True)
        self.ticket_bytes = b"# 01 Test\n**Status:** ready-for-agent\n"
        path.write_bytes(self.ticket_bytes)
        self.claim = {"id": "claim-test", "owner": "worker", "generation": 1,
            "coordinator_generation": 2, "status": "active", "ticket": self.ticket,
            "ticket_sha256": self.digest(self.ticket_bytes), "worktree": str(self.root),
            "resources": {"workers": 1}, "baseline": "a" * 40, "native_thread_id": "11111111-2222-3333-4444-555555555555"}
        self.native()
        with self.store.transaction() as db:
            self.store.put(db, "control", "coordinator", {"owner": "lead", "generation": 2})
            self.store.put(db, "claim", "claim-test", self.claim)
            for kind, identifier in [("device", "board"), ("operation", "occupied"),
                                     ("lock", "old-lock"), ("ticket", "old-ticket")]:
                self.store.put(db, kind, identifier, {"status": "UNKNOWN", "retained": True})
            self.store.event(db, "old-event", {"keep": "bytes"})
        self.old_rows, self.old_events = self.database_snapshot()
        self.old_files = self.files_snapshot()

    @staticmethod
    def digest(content):
        return hashlib.sha256(content).hexdigest()

    def native(self, *, age=0, active=True, worktree=None, identity=None):
        observed = (datetime.now(timezone.utc) - timedelta(seconds=age)).isoformat()
        thread = {"id": identity or self.claim["native_thread_id"], "cwd": worktree or str(self.root),
                  "status": {"type": "active" if active else "idle"}}
        turn = {"id": "turn-real", "status": "inProgress" if active else "completed",
                "completedAt": None if active else 123, "error": None, "items": []}
        path = self.root / "native.json"
        raw = {"observed_at": observed,
               "snapshot": {"schemaVersion": 1, "thread": thread, "turns": [turn]}}
        path.write_text(json.dumps(raw))
        self.claim["native_evidence"] = {"evidence_path": str(path),
            "evidence_sha256": self.digest(path.read_bytes()), "observed_at": observed,
            "thread": thread, "turn": turn}

    def put_claim(self):
        with self.store.transaction() as db:
            self.store.put(db, "claim", self.claim["id"], self.claim)

    def database_snapshot(self):
        with closing(sqlite3.connect(self.store.db_path)) as db:
            return (list(db.execute("SELECT * FROM objects ORDER BY kind,id")),
                    list(db.execute("SELECT * FROM events ORDER BY seq")))

    def files_snapshot(self):
        return {str(p): p.read_bytes() for p in self.root.rglob("*") if p.is_file()
                and ".git" not in p.parts and p.suffix not in {".sqlite3", ".db"}}

    def assert_preserved(self, *, no_new_execution=False):
        rows, events = self.database_snapshot()
        old = {(row[0], row[1]): row[2] for row in self.old_rows}
        current = {(row[0], row[1]): row[2] for row in rows}
        for key, payload in old.items():
            self.assertEqual(current[key], payload)
        self.assertEqual(events[:len(self.old_events)], self.old_events)
        self.assertTrue(all(row[0] == "execution" for row in rows if (row[0], row[1]) not in old))
        self.assertTrue(all(event[2] == "execution" for event in events[len(self.old_events):]))
        self.assertEqual((self.root / self.ticket).read_bytes(), self.ticket_bytes)
        for path, raw in self.old_files.items():
            self.assertEqual(Path(path).read_bytes(), raw)
        if no_new_execution:
            self.assertEqual(rows, self.old_rows)
            self.assertEqual(events, self.old_events)

    def change(self, target, *, expected=None, **kwargs):
        return execution.transition(self.store, "lead", 2, "task-one", target,
            expected=expected, limitations=["Synthetic offline fixture; not device evidence"], **kwargs)

    def planned(self, activity="host"):
        return self.change("planned", ticket=self.ticket, activity=activity)

    def ready(self):
        planned = self.planned()
        return self.change("ready", expected=planned["id"], claim_id="claim-test")

    def running(self):
        ready = self.ready()
        return self.change("running", expected=ready["id"], claim_id="claim-test")

    def receipt(self, *, kind="check", passed=True, claim="claim-test", linked=False,
                row_flags=None, result_flags=None, commit=None, malformed_result=False):
        log = self.root / "command.log"
        log.write_text("actual fixture stdout\n")
        result = {"argv": ["python3", "fixture.py"], "exit_code": 0 if passed else 1,
                  "started_at": state.now(), "ended_at": state.now(), "log_path": str(log),
                  "log_sha256": self.digest(log.read_bytes())}
        row = {"id": kind + "-test", "status": ("passed" if passed else "failed") if kind == "check"
               else ("integrated" if passed else "needs-owner-resolution"), "results": [result],
               "commit": "a" * 40}
        if kind == "check":
            row["checker_provenance"] = {"claim_id": claim}
        else:
            row["claim_id"] = claim
            row["initial_commit"] = self.claim["baseline"]
            row["worktree"] = self.claim["worktree"]
            row["coordinator_generation"] = self.claim["coordinator_generation"]
        result.update(result_flags or {})
        row.update(row_flags or {})
        if commit:
            row["commit"] = commit
        if malformed_result:
            row["results"] = [None]
        with self.store.transaction() as db:
            if linked:
                self.store.save_record(db, "delivery", "delivery-test", {"id": "delivery-test", "claim_id": claim, "claim_generation": self.claim["generation"], "commit": row["commit"]})
                row["checker_provenance"] = {}
                row["delivery_id"] = "delivery-test"
            self.store.save_record(db, kind, row["id"], row)
        # These are pre-existing external-authority records for transition invariance.
        self.old_rows, self.old_events = self.database_snapshot()
        self.old_files = self.files_snapshot()
        return {"kind": kind, "id": row["id"]}

    def test_full_host_lifecycle_appends_only_own_records(self):
        running = self.running()
        reference = self.receipt()
        done = self.change("succeeded", expected=running["id"], evidence=reference)
        self.assertEqual(done["evidence"]["outcome"], "passed")
        self.assertEqual([r["status"] for r in execution.history(self.store, "task-one")],
                         ["planned", "ready", "running", "succeeded"])
        self.assert_preserved()
        with self.assertRaises(execution.WorkflowError):
            self.change("ready", expected=done["id"], claim_id="claim-test")
        self.assert_preserved()

    def test_integration_and_delivery_linked_check_terminal_evidence(self):
        for kind, linked in [("integration", False), ("check", True)]:
            with self.subTest(kind=kind):
                # Separate fixture to exercise a distinct terminal execution.
                self.setUp()
                running = self.running()
                evidence = self.receipt(kind=kind, linked=linked)
                self.change("succeeded", expected=running["id"], evidence=evidence)
                self.assert_preserved()

    def test_actual_failed_result_is_required_for_failed_terminal(self):
        running = self.running()
        reference = self.receipt(passed=False)
        with self.assertRaises(execution.WorkflowError):
            self.change("succeeded", expected=running["id"], evidence=reference)
        self.change("failed", expected=running["id"], evidence=reference)
        self.assert_preserved()

    def test_missing_or_wrong_claim_never_makes_ready(self):
        planned = self.planned()
        for claim in (None, "not-a-claim"):
            with self.assertRaises(execution.WorkflowError):
                self.change("ready", expected=planned["id"], claim_id=claim)
        self.assert_preserved()

    def test_stale_owner_generation_and_invalid_creation_do_not_write(self):
        for owner, generation in [("other", 2), ("lead", 1), ("lead", True)]:
            with self.assertRaises(execution.WorkflowError):
                execution.transition(self.store, owner, generation, "task-one", "planned", expected=None,
                    ticket=self.ticket, activity="host", limitations=["offline"])
        with self.assertRaises(execution.WorkflowError):
            self.change("running", ticket=self.ticket, activity="host")
        self.assert_preserved(no_new_execution=True)

    def test_blocked_stale_require_recovery_details_and_do_not_release(self):
        ready = self.ready()
        fields = dict(reason="No hardware", responsible="operator", next_action="Obtain reviewed evidence",
                      recovery_conditions="Current device authorization and supported receipt")
        with self.assertRaises(execution.WorkflowError):
            self.change("blocked", expected=ready["id"], reason="No hardware")
        blocked = self.change("blocked", expected=ready["id"], **fields)
        stale = self.change("stale", expected=blocked["id"], **fields)
        self.change("ready", expected=stale["id"], claim_id="claim-test")
        self.assert_preserved()

    def test_ticket_hash_change_blocks_ready_but_can_be_observed_stale(self):
        planned = self.planned()
        path = self.root / self.ticket
        path.write_bytes(b"changed by external ticket owner")
        with self.assertRaises(execution.WorkflowError):
            self.change("ready", expected=planned["id"], claim_id="claim-test")
        row = self.change("stale", expected=planned["id"], reason="Ticket changed", responsible="lead",
            next_action="Reconcile scope", recovery_conditions="New admitted execution")
        self.assertNotEqual(row["ticket_sha256"], row["observed_ticket_sha256"])
        self.assertEqual(path.read_bytes(), b"changed by external ticket owner")

    def test_claim_only_is_not_running_and_tampered_native_is_rejected(self):
        ready = self.ready()
        path = self.root / "native.json"
        path.write_text("tampered")
        with self.assertRaises(execution.WorkflowError):
            self.change("running", expected=ready["id"], claim_id="claim-test")
        self.assertEqual(execution.history(self.store, "task-one")[-1]["status"], "ready")

    def test_stale_idle_wrong_uuid_or_worktree_observation_is_rejected(self):
        for kwargs in [dict(age=301), dict(age=-60), dict(active=False),
                       dict(worktree="/wrong"), dict(identity="22222222-2222-3333-4444-555555555555")]:
            with self.subTest(kwargs=kwargs):
                self.setUp()
                self.native(**kwargs)
                self.put_claim()
                self.old_rows, self.old_events = self.database_snapshot()
                self.old_files = self.files_snapshot()
                ready = self.ready()
                with self.assertRaises(execution.WorkflowError):
                    self.change("running", expected=ready["id"], claim_id="claim-test")
                self.assert_preserved()

    def test_terminal_rejects_arbitrary_labels_unsupported_device_and_foreign_claim(self):
        running = self.running()
        for reference in (None, {"kind": "physical-pass", "id": "yes"},
                          {"kind": "device_attempt", "id": "device-old"}):
            with self.assertRaises(execution.WorkflowError):
                self.change("succeeded", expected=running["id"], evidence=reference)
        foreign = self.receipt(claim="different-task")
        with self.assertRaises(execution.WorkflowError):
            self.change("succeeded", expected=running["id"], evidence=foreign)
        self.assert_preserved()

    def test_tampered_log_record_path_or_record_bytes_is_rejected(self):
        running = self.running()
        reference = self.receipt()
        log = self.root / "command.log"
        log.write_text("changed")
        with self.assertRaises(execution.WorkflowError):
            self.change("succeeded", expected=running["id"], evidence=reference)
        log.write_text("actual fixture stdout\n")
        path = Path(self.store.get("check", "check-test")["record_path"])
        path.write_text("{}")
        with self.assertRaises(execution.WorkflowError):
            self.change("succeeded", expected=running["id"], evidence=reference)
        self.assertEqual(execution.history(self.store, "task-one")[-1]["status"], "running")

    def test_device_and_human_remain_observations_not_physical_success(self):
        for activity in ("device", "human"):
            with self.subTest(activity=activity):
                self.setUp()
                planned = self.planned(activity)
                ready = self.change("ready", expected=planned["id"], claim_id="claim-test")
                running = self.change("running", expected=ready["id"], claim_id="claim-test")
                with self.assertRaises(execution.WorkflowError):
                    self.change("succeeded", expected=running["id"], evidence={"kind": "manual", "id": "pass"})
                self.change("blocked", expected=running["id"], reason="Unsupported physical receipt",
                    responsible="operator", next_action="Use existing device authority",
                    recovery_conditions="Supported evidence adapter independently accepted")
                self.assert_preserved()

    def test_takeover_requires_stale_reconciliation_and_fresh_admission(self):
        running = self.running()
        reference = self.receipt()
        with self.store.transaction() as db:
            self.store.put(db, "control", "coordinator", {"owner": "new-lead", "generation": 3})
        def change(target, previous, **kwargs):
            return execution.transition(self.store, "new-lead", 3, "task-one", target,
                expected=previous["id"], limitations=["offline"], **kwargs)
        with self.assertRaises(execution.WorkflowError):
            change("succeeded", running, evidence=reference)
        stale = change("stale", running, reason="Coordinator takeover", responsible="new-lead",
            next_action="Reconcile admission", recovery_conditions="Current claim and fresh native observation")
        with self.assertRaises(execution.WorkflowError):
            change("ready", stale, claim_id="claim-test")
        self.claim["coordinator_generation"] = 3
        self.claim["generation"] = 2
        self.native()
        self.put_claim()
        ready = change("ready", stale, claim_id="claim-test")
        change("running", ready, claim_id="claim-test")

    def test_success_rejects_error_cleanup_flags_and_malformed_results(self):
        cases = [("row_flags", {flag: True}) for flag in
                 ("error", "timed_out", "interrupted", "cleanup_error", "cleanup_unknown")]
        cases += [("result_flags", {"timed_out": True}), ("malformed_result", True),
                  ("commit", "b" * 40)]
        for key, value in cases:
            with self.subTest(key=key, value=value):
                self.setUp()
                running = self.running()
                reference = self.receipt(**{key: value})
                with self.assertRaises(execution.WorkflowError):
                    self.change("succeeded", expected=running["id"], evidence=reference)
                self.assert_preserved()

    def test_changed_claim_generation_and_arbitrary_record_path_are_rejected(self):
        running = self.running()
        reference = self.receipt()
        self.claim["generation"] += 1
        self.put_claim()
        with self.assertRaises(execution.WorkflowError):
            self.change("succeeded", expected=running["id"], evidence=reference)
        self.claim["generation"] -= 1
        self.put_claim()
        row = self.store.get("check", "check-test")
        alternative = self.root / "arbitrary.json"
        alternative.write_bytes(Path(row["record_path"]).read_bytes())
        row["record_path"] = str(alternative)
        with self.store.transaction() as db:
            self.store.put(db, "check", "check-test", row)
        with self.assertRaises(execution.WorkflowError):
            self.change("succeeded", expected=running["id"], evidence=reference)

    def test_stopping_coordinator_or_inactive_claim_cannot_admit(self):
        planned = self.planned()
        with self.store.transaction() as db:
            self.store.put(db, "control", "coordinator", {"owner": "lead", "generation": 2, "stopping": True})
        with self.assertRaises(execution.WorkflowError):
            self.change("ready", expected=planned["id"], claim_id="claim-test")
        with self.store.transaction() as db:
            self.store.put(db, "control", "coordinator", {"owner": "lead", "generation": 2})
        self.claim["status"] = "released"
        self.put_claim()
        with self.assertRaises(execution.WorkflowError):
            self.change("ready", expected=planned["id"], claim_id="claim-test")

    def test_cas_two_real_cli_writers_have_exactly_one_winner(self):
        planned = self.planned()
        argv = [sys.executable, "-B", str(CLI), "--root", str(self.root), "transition",
                "--owner", "lead", "--generation", "2", "--execution", "task-one", "--to", "ready",
                "--expected", planned["id"], "--claim", "claim-test", "--limitation", "offline"]
        children = [subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE) for _ in range(2)]
        for child in children:
            child.communicate(timeout=15)
        self.assertEqual(sorted(child.returncode for child in children), [0, 2])
        self.assertEqual(len(execution.history(self.store, "task-one")), 2)
        self.assertEqual(len(list((self.store.runtime_dir / "records/execution").glob("*.json"))), 2)
        self.assert_preserved()

    def test_cli_history_read_only_and_rejection_leave_all_old_rows_unchanged(self):
        self.planned()
        argv = [sys.executable, "-B", str(CLI), "--root", str(self.root)]
        read = subprocess.run(argv + ["history", "--execution", "task-one"], capture_output=True, text=True)
        self.assertEqual(read.returncode, 0, read.stderr)
        self.assertEqual(json.loads(read.stdout)[0]["status"], "planned")
        bad = subprocess.run(argv + ["transition", "--owner", "lead", "--generation", "1",
            "--execution", "task-one", "--to", "ready", "--expected", "wrong", "--limitation", "offline"],
            capture_output=True, text=True)
        self.assertEqual(bad.returncode, 2)
        self.assert_preserved()

    def test_real_history_cli_rejects_sql_alias_and_counterfeit_payload_without_writes(self):
        for alias_key in (True, False):
            with self.subTest(alias_key=alias_key):
                self.setUp()
                planned = self.planned()
                with self.store.transaction() as db:
                    counterfeit = dict(self.store.read(db, "execution", planned["id"]))
                    counterfeit.update(execution_id="forged-alias", status="succeeded")
                    self.store.put(db, "execution", "execution-corrupt-alias" if alias_key else planned["id"], counterfeit)
                self.old_rows, self.old_events = self.database_snapshot()
                self.old_files = self.files_snapshot()
                result = subprocess.run([sys.executable, "-B", str(CLI), "--root", str(self.root),
                    "history", "--execution", "forged-alias"], capture_output=True, text=True, timeout=15)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn("error", json.loads(result.stdout))
                self.assertNotIn("Traceback", result.stderr)
                self.assertEqual(json.loads(Path(planned["record_path"]).read_text())["status"], "planned")
                self.assert_preserved(no_new_execution=True)

    def test_validation_precedes_save_and_new_records_are_write_once(self):
        with mock.patch.object(self.store, "save_record", wraps=self.store.save_record) as save:
            with self.assertRaises(execution.WorkflowError):
                self.change("planned", ticket="../outside.md", activity="host")
            save.assert_not_called()
        row = self.planned()
        with self.store.transaction() as db:
            with self.assertRaises(execution.WorkflowError):
                self.store.save_record(db, "execution", row["id"], {"id": row["id"]})
        self.assert_preserved()


if __name__ == "__main__":
    unittest.main()
