import importlib.util
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1]
state = types.ModuleType("state")
class WorkflowError(ValueError):
    pass
state.Store = object
state.WorkflowError = WorkflowError
state.new_id = lambda prefix: prefix + "-test"
state.now = lambda: "2026-01-01T00:00:00+00:00"
sys.modules["state"] = state
spec = importlib.util.spec_from_file_location("device_for_observation_test", ROOT / "device.py")
device = importlib.util.module_from_spec(spec)
spec.loader.exec_module(device)


class FreshObservationAdmissionTests(unittest.TestCase):
    def test_runner_pin_matches_committed_runner(self):
        runner = ROOT / "security_monitor_runner.py"
        import hashlib
        self.assertEqual(device.SECURITY_MONITOR_RUNNER_SHA256,
                         hashlib.sha256(runner.read_bytes()).hexdigest())

    def setUp(self):
        self.lease = {
            "device_id": "espocket-s3-a0f262e30b68",
            "operation_id": "operation-2b02d9a639d747568943dd1ca4b20b57",
            "generation": 12,
            "coordinator_owner": "codex-01a153ef",
            "coordinator_generation": 2,
            "port": "/dev/cu.usbmodem2101",
            "identity": {"usb_serial": "A0:F2:62:E3:0B:68"},
        }

    def observation(self):
        return {
            "device_id": self.lease["device_id"],
            "operation_id": self.lease["operation_id"],
            "device_generation": 12,
            "coordinator_owner": "codex-01a153ef",
            "coordinator_generation": 2,
            "port": self.lease["port"],
            "identity": self.lease["identity"],
            "process_matches": [], "fd_matches": [],
            "old_manager_absent": True, "old_pgid_absent": True,
            "process_probe": "kill-0", "fd_probe": "lsof",
        }

    def test_matching_observation_is_admitted_and_hashed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "observation.json"
            path.write_text(json.dumps(self.observation()))
            result = device._fresh_observation(path, self.lease, self.lease["port"])
            self.assertEqual(result["observation"]["port"], self.lease["port"])
            self.assertEqual(len(result["sha256"]), 64)

    def test_port_or_probe_mismatch_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "observation.json"
            observation = self.observation()
            observation["port"] = "/dev/cu.usbmodem101"
            path.write_text(json.dumps(observation))
            with self.assertRaises(WorkflowError):
                device._fresh_observation(path, self.lease, self.lease["port"])

    def test_recovery_lease_retains_observation_reference_for_attempt(self):
        class Store:
            def __init__(self, lease):
                self.lease = lease

            def check_coordinator(self, db, owner, generation):
                return {"owner": owner, "generation": generation, "stopping": False}

            def read(self, db, kind, key):
                return dict(self.lease)

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "observation.json"
            path.write_text(json.dumps(self.observation()))
            lease = dict(self.lease, token="token", generation=12, state="recovery",
                         coordinator_owner="codex-01a153ef", coordinator_generation=2,
                         command={}, attempts=[], batch="batch")
            manager = device.DeviceManager(Store(lease), "codex-01a153ef", 2)
            recovered = manager._prepare_recovery(
                None, lease["device_id"], lease["token"], lease["generation"],
                confirmed_stopped=True, stop_old=False,
                fresh_observation=path, active_port=lease["port"])
            self.assertEqual(recovered["fresh_observation"]["sha256"],
                             device._fresh_observation(path, lease, lease["port"])["sha256"])


if __name__ == "__main__":
    unittest.main()
