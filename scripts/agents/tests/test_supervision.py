import unittest
from datetime import datetime, timezone
from pathlib import Path
import contextlib
import io
import json
import tempfile
from types import SimpleNamespace
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from supervision import RecoveryTracker, classify, failure_fingerprint, supervision_report, recovery_decision, main, durable_observe, durable_handoff

class FakeStore:
    def __init__(self):
        self.root = tempfile.mkdtemp(prefix="supervision-")


class SupervisionTests(unittest.TestCase):
    def test_pr_ci_wait_is_external_but_failure_requires_recovery(self):
        snapshot = {"latestTurn": {"id": "done", "status": "completed"}}
        waiting = {"actions": [{"action": "follow_pr_ci", "pr": 6}]}
        self.assertEqual(classify(snapshot, waiting)["state"], "external_wait")
        waiting["actions"].append({"action": "inspect_failed_ci", "pr": 5})
        self.assertEqual(classify(snapshot, waiting)["state"], "recovery_required")

    def test_long_running_turn_is_activity(self):
        self.assertEqual(classify({"turn": {"id": "t", "status": "inProgress"}}, {"actions": []})["state"], "normal_activity")

    def test_external_wait_is_not_recovery(self):
        result = classify({"turn": {"status": "completed"}}, {"waiting": [{"external": True}]})
        self.assertEqual(result["state"], "external_wait")

    def test_read_thread_turns_are_normalized(self):
        result = classify({"thread": {"id": "n"}, "turns": [
            {"id": "old", "status": "completed", "startedAt": 1},
            {"id": "new", "status": "inProgress", "startedAt": 2},
        ]}, {})
        self.assertEqual(result["state"], "normal_activity")
        self.assertEqual(result["observed_turn"], "new")

    def test_recovery_action_wins_over_unrelated_external_wait(self):
        result = classify({"turn": {"status": "completed"}}, {
            "actions": [{"action": "resolve_failed_check"}],
            "waiting": [{"external": True}],
        })
        self.assertEqual(result["state"], "recovery_required")

    def test_failure_and_unknown_occupancy_are_distinct(self):
        failed = classify({"turn": {"status": "failed"}}, {})
        unknown = classify({"turn": {"status": "failed"}}, {"unknown_occupancy": ["claim-a"]})
        self.assertEqual(failed["state"], "recovery_required")
        self.assertEqual(unknown["state"], "unknown_occupancy")

    def test_fingerprint_ignores_attempt_and_timing_noise(self):
        a = {"id": "a", "created_at": "1", "error": "timeout", "argv": ["x"]}
        b = {"id": "b", "created_at": "2", "error": "timeout", "argv": ["x"]}
        self.assertEqual(failure_fingerprint(a), failure_fingerprint(b))

    def test_duplicate_turn_does_not_increment_and_backoff_is_bounded(self):
        tracker = RecoveryTracker()
        at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        first = tracker.observe("f", "turn-1", "failed", at)
        self.assertEqual((datetime.fromisoformat(first["retry_at"]) - at).total_seconds(), 600)
        again = tracker.observe("f", "turn-1", "failed", at)
        self.assertEqual(first["attempts"], again["attempts"])
        second = tracker.observe("f", "turn-2", "failed", at)
        self.assertEqual((datetime.fromisoformat(second["retry_at"]) - at).total_seconds(), 1200)
        third = tracker.observe("f", "turn-3", "failed", at)
        self.assertEqual(third["state"], "cooldown")
        self.assertEqual((datetime.fromisoformat(third["retry_at"]) - at).total_seconds(), 1800)

    def test_supervision_report_requires_fresh_local_evidence(self):
        at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        envelope = {"observed_at": at.isoformat(), "snapshot": {
            "thread": {"id": "native", "hostId": "local"},
            "turn": {"id": "turn", "status": "inProgress"}}}
        report = supervision_report(envelope, at=at)
        self.assertEqual(report["state"], "normal_activity")
        self.assertTrue(report["read_only"])
        with self.assertRaisesRegex(ValueError, "stale"):
            supervision_report(envelope, at=at.replace(minute=10))

    def test_handoff_is_stable_and_read_only(self):
        tracker = RecoveryTracker()
        self.assertEqual(tracker.handoff("f", "orchestrator", "repair"), tracker.handoff("f", "orchestrator", "repair"))
        self.assertTrue(tracker.handoff("f", "orchestrator", "repair")["read_only"])

    def test_retry_gate_obeys_backoff(self):
        tracker = RecoveryTracker()
        at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        tracker.observe("f", "t", "failed", at)
        self.assertFalse(tracker.retry_allowed("f", at))
        self.assertTrue(tracker.retry_allowed("f", at.replace(minute=11)))

    def test_native_wait_snapshot_is_activity_despite_pending_repair(self):
        result = classify({"latestTurn": {"id": "live", "status": "inProgress"}}, {
            "actions": [{"action": "resolve_failed_check"}]})
        self.assertEqual(result["state"], "normal_activity")
        self.assertEqual(result["observed_turn"], "live")

    def test_native_failure_is_not_hidden_by_unrelated_external_wait(self):
        result = classify({"latestTurn": {"id": "failed", "status": "failed"}}, {
            "waiting": [{"external": True, "ticket": "device"}]})
        self.assertEqual(result["state"], "recovery_required")

    def test_unrelated_external_wait_cannot_hide_dispatch(self):
        result = classify({"latestTurn": {"id": "ended", "status": "completed"}}, {
            "actions": [{"action": "dispatch", "ticket": "ready"}],
            "waiting": [{"external": True, "ticket": "device"}]})
        self.assertEqual(result["state"], "pending")

    def test_progress_is_not_recovery_and_preserves_attempts_and_backoff(self):
        tracker = RecoveryTracker()
        at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        failed = tracker.observe("f", "failed", "failed", at)
        progress = tracker.observe("f", "worker", "progress", at)
        self.assertEqual(progress["state"], "progressing")
        self.assertEqual(progress["attempts"], failed["attempts"])
        self.assertEqual(progress["retry_at"], failed["retry_at"])

    def test_third_failure_requires_diagnosis_and_survives_restore(self):
        tracker = RecoveryTracker()
        at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        for index in range(3):
            entry = tracker.observe("f", str(index), "failed", at)
        self.assertEqual(entry["next_action"], "diagnose_mechanism")
        restored = RecoveryTracker(entries=tracker.entries.copy())
        repeated = restored.observe("f", "2", "failed", at)
        self.assertEqual(repeated["attempts"], 3)

    def test_same_turn_can_observe_distinct_faults(self):
        tracker = RecoveryTracker()
        tracker.observe("one", "t", "failed")
        self.assertEqual(tracker.observe("two", "t", "failed")["attempts"], 1)

    def test_existing_fifteenth_recovery_requires_diagnosis_not_another_nudge(self):
        at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        memo = {"fault_id": "original", "handoff_id": "original", "attempts": 15,
                "retry_not_before": "2025-12-31T23:30:00Z"}
        result = recovery_decision({"state": "recovery_required"}, memo, at)
        self.assertEqual(result["next_action"], "diagnose_mechanism")
        self.assertEqual((result["fault_id"], result["attempts"]), ("original", 15))
        self.assertFalse(result["recovery_verified"])
        self.assertEqual(memo["attempts"], 15)

    def test_active_native_turn_and_cooldown_do_not_trigger_duplicate_recovery(self):
        at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        memo = {"attempts": 15, "retry_not_before": "2026-01-01T00:30:00Z"}
        self.assertEqual(recovery_decision({"state": "normal_activity"}, memo, at)["next_action"], "follow_native")
        self.assertEqual(recovery_decision({"state": "pending"}, memo, at)["next_action"], "wait_retry")

    def test_empty_frontier_requires_verification_and_wrong_binding_is_rejected(self):
        result = recovery_decision({"state": "healthy"}, {"attempts": 3})
        self.assertEqual(result["next_action"], "verify_recovery")
        with self.assertRaisesRegex(ValueError, "observed thread"):
            recovery_decision({"state": "pending", "thread_id": "other"}, {"target_thread_id": "bound"})

    def test_completed_worker_is_not_verified_recovery(self):
        tracker = RecoveryTracker()
        self.assertEqual(tracker.observe("f", "worker", "completed")["state"], "verification_pending")

    def test_cli_replays_native_wait_snapshot_with_original_memo_without_writes(self):
        at = "2026-01-01T00:00:00Z"
        inputs = {"observation": {"observed_at": at, "snapshot": {
            "thread": {"id": "bound", "hostId": "local", "cwd": "/project"},
            "latestTurn": {"id": "ended", "status": "completed"}}},
            "facts": {"actions": [{"action": "resolve_failed_check"}],
                      "expected_thread_id": "bound", "expected_cwd": "/project"},
            "recovery-memo": {"target_thread_id": "bound", "fault_id": "original", "attempts": 15}}
        with tempfile.TemporaryDirectory() as directory:
            args = ["--at", at]
            paths = []
            for name, value in inputs.items():
                path = Path(directory) / (name + ".json")
                path.write_text(json.dumps(value))
                paths.append((path, path.read_bytes()))
                args += ["--" + name, str(path)]
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(main(args), 3)
            report = json.loads(output.getvalue())
            self.assertEqual(report["observed_turn"], "ended")
            self.assertEqual(report["recovery"]["next_action"], "diagnose_mechanism")
            for path, before in paths:
                self.assertEqual(path.read_bytes(), before)
            self.assertEqual(len(list(Path(directory).iterdir())), 3)

    def test_durable_observation_survives_new_tracker_instance(self):
        store = FakeStore()
        at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        first = durable_observe(store, "tech-lead", 2, "f", "turn-1", "failed", {"state": "recovery_required"}, at)
        second = durable_observe(store, "tech-lead", 2, "f", "turn-1", "failed", {"state": "recovery_required"}, at)
        self.assertEqual(first["attempts"], second["attempts"])
        third = durable_observe(store, "tech-lead", 2, "f", "turn-2", "failed", {"state": "recovery_required"}, at)
        self.assertEqual(third["attempts"], 2)
        self.assertEqual((Path(store.root) / ".agent-runtime" / "supervision" / "tech-lead-2.json").is_file(), True)

    def test_durable_handoff_is_idempotent(self):
        store = FakeStore()
        first = durable_handoff(store, "tech-lead", 2, "f", "orchestrator", "repair")
        second = durable_handoff(store, "tech-lead", 2, "f", "orchestrator", "repair")
        self.assertEqual(first, second)
        self.assertEqual(len(list((Path(store.root) / ".agent-runtime" / "supervision").glob("*.json"))), 1)

    def test_corrupt_and_escaping_memos_are_rejected(self):
        store = FakeStore()
        path = Path(store.root) / ".agent-runtime" / "supervision" / "tech-lead-2.json"
        path.parent.mkdir(parents=True)
        path.write_text("broken")
        with self.assertRaisesRegex(ValueError, "corrupt"):
            durable_observe(store, "tech-lead", 2, "f", "turn-1", "failed", {}, datetime(2026, 1, 1, tzinfo=timezone.utc))
        with self.assertRaises(ValueError):
            durable_observe(store, "../escape", 2, "f", "turn-1", "failed", {}, datetime(2026, 1, 1, tzinfo=timezone.utc))

    def test_path_and_lightweight_root_calls_are_safe(self):
        path_root = Path(tempfile.mkdtemp(prefix="supervision-path-"))
        at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        durable_observe(path_root, "thread", 1, "f", "turn", "failed", {}, at)
        durable_handoff(SimpleNamespace(root=str(path_root)), "thread", 1, "f", "orchestrator", "repair")
        outside = Path(tempfile.mkdtemp(prefix="supervision-outside-"))
        runtime = path_root / ".agent-runtime"
        runtime.mkdir(exist_ok=True)
        import shutil
        shutil.rmtree(runtime / "supervision")
        (runtime / "supervision").symlink_to(outside, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "symlink"):
            durable_handoff(path_root, "other", 1, "f", "orchestrator", "repair")
        self.assertEqual(list(outside.iterdir()), [])

if __name__ == "__main__":
    unittest.main()
