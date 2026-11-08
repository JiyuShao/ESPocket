"""Offline regression for the real manager -> runner identity boundary."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from scripts.agents import device


class DeviceIdentityBoundaryTests(unittest.TestCase):
    def run_boundary(self, override=None, *, stage="security-monitor"):
        identity = {"usb_serial": "offline-unit-a", "vid": "12346", "pid": "4097"}
        with tempfile.TemporaryDirectory(prefix="device-identity-offline-") as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            store = device.Store(root)
            with store.transaction() as db:
                store.put(db, "control", "coordinator", {"owner": "test", "generation": 1})
                store.put(db, "control", "budget", dict(workers=2, runtime_limit=9, cpu=2,
                    memory_mb=512, disk_mb=512, builds=1, integration=1))
            def reference(name):
                path = root / name
                path.write_text("{}\n")
                return {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
            manager = device.DeviceManager(store, "test", 1)
            lease = manager.acquire({"purpose": "diagnostic", "diagnostic_reason": "offline identity test",
                "device_id": "offline-board", "identity": identity, "port": "/dev/offline-no-access",
                "holder": "test", "batch": "test", "expected_image": "offline-image",
                "candidate": reference("candidate"), "profile": reference("profile"),
                "data_conditions": {"mode": "preserve"},
                "recovery_conditions": {"final_image": "offline-image"}})
            with store.transaction() as db:
                environment_identity = str(store.read(db, "device", "offline-board")["identity"])
            script = root / "child.py"
            script.write_text(
                "import os, sys, json\n"
                + "sys.path.insert(0, " + repr(str(ROOT / "scripts/agents")) + ")\n"
                + "import security_monitor_runner as runner\n"
                + "identity = " + repr(identity) + "\n"
                + "override = " + repr(override) + "\n"
                + "if override == 'missing': os.environ.pop('ESPOCKET_DEVICE_IDENTITY', None)\n"
                + "elif override is not None: os.environ['ESPOCKET_DEVICE_IDENTITY'] = override\n"
                + "class Rpc:\n"
                + " def sync(self): pass\n"
                + " def command(self, *args, **kwargs): return (1, b'X' * 20, b'')\n"
                + ("report = runner.run(object(), Rpc(), lambda: True, os.environ['ESPOCKET_DEVICE_REPORT'])\n"
                   if stage == "security-monitor" else
                   "assert os.environ['ESPOCKET_DEVICE_IDENTITY'] == " + repr(environment_identity) + "\n"
                   "report = {'status': 'PASS', 'device_identity': identity, 'hello_image': 'offline-image'}\n"
                   "open(os.environ['ESPOCKET_DEVICE_REPORT'], 'w').write(json.dumps(report))\n"))
            path = root / "report.json"
            with mock.patch.object(device, "_process_stamp", return_value="offline-test"), \
                    mock.patch.object(device, "_group_alive", return_value=False), \
                    mock.patch.object(device, "_stop_group", return_value=True):
                result = manager.run("offline-board", lease["token"], lease["generation"],
                    [sys.executable, "-B", str(script)], stage=stage, report_path=path,
                    port_check=lambda _: None, recovery=True, confirmed_stopped=True, timeout=5)
            report = json.loads(path.read_text())
            self.assertTrue(result["cleanup_ok"])
            self.assertFalse(result["physical_verified"])
            return result, report, identity

    def test_manager_runner_structured_identity_is_recorded(self):
        result, report, identity = self.run_boundary()
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["security_bytes"], 20)
        self.assertEqual(result["status"], "RECORDED", result.get("error"))
        self.assertEqual(report["device_identity"], identity)

    def test_wrong_device_remains_rejected_by_exact_backend_guard(self):
        result, report, _ = self.run_boundary(json.dumps({
            "usb_serial": "wrong-unit", "vid": "12346", "pid": "4097"}))
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(result["status"], "FAIL")
        self.assertIn("Hardware identity mismatch", result["error"])

    def test_missing_lease_identity_field_is_rejected_by_exact_backend_guard(self):
        result, report, _ = self.run_boundary(json.dumps({
            "usb_serial": "offline-unit-a", "vid": "12346"}))
        self.assertEqual(report["status"], "PASS")
        self.assertTrue(report["query_sent"])
        self.assertEqual(result["status"], "FAIL")
        self.assertIn("Hardware identity mismatch", result["error"])

    def test_missing_identity_fails_closed(self):
        result, report, _ = self.run_boundary("missing")
        self.assertEqual(report["status"], "FAIL")
        self.assertFalse(report["query_sent"])
        self.assertEqual(result["status"], "FAIL")

    def test_malformed_identity_fails_closed(self):
        result, report, _ = self.run_boundary("{'usb_serial': 'offline-unit-a'}")
        self.assertEqual(report["status"], "FAIL")
        self.assertFalse(report["query_sent"])
        self.assertEqual(result["status"], "FAIL")

    def test_overflow_identity_fails_before_query(self):
        for value in ('1e999', '-1e999', '{"value":1e999}', '[{"value":-1e999}]'):
            with self.subTest(value=value):
                result, report, _ = self.run_boundary('{"usb_serial":' + value + '}')
                self.assertEqual(report["status"], "FAIL")
                self.assertFalse(report["rom_sync_observed"])
                self.assertFalse(report["query_sent"])
                self.assertEqual(report["security_bytes"], 0)
                self.assertEqual(report["cleanup_status"], "CLOSED")
                self.assertEqual(result["status"], "FAIL")

    def test_other_stage_keeps_existing_environment_identity_semantics(self):
        result, _, _ = self.run_boundary(stage="monitor")
        self.assertEqual(result["status"], "RECORDED", result.get("error"))


if __name__ == "__main__":
    unittest.main()
