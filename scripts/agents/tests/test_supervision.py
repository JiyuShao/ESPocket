import unittest
import tempfile
from datetime import datetime, timezone
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from supervision import (RecoveryTracker, classify, durable_handoff, durable_observe,
                         failure_fingerprint, supervision_report)

class FakeStore:
    def __init__(self):
        self.root = tempfile.mkdtemp(prefix="supervision-")

class SupervisionTests(unittest.TestCase):
    def test_long_running_turn_is_activity(self):
        self.assertEqual(classify({"turn": {"id": "t", "status": "inProgress"}}, {"actions": []})["state"], "normal_activity")

    def test_external_wait_is_not_recovery(self):
        result = classify({"turn": {"status": "completed"}}, {"waiting": [{"external": True}]})
        self.assertEqual(result["state"], "external_wait")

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

if __name__ == "__main__":
    unittest.main()
