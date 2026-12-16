import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts.agents import device


ROOT = Path(__file__).resolve().parents[1]


class EmptyStateCliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)

    def tearDown(self):
        self.temp.cleanup()

    def ref(self, name):
        path = self.root / name
        path.write_text("{}\n")
        return {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}

    def test_device_diagnostic_acquire_starts_without_control_records(self):
        request = {
            "purpose": "diagnostic", "diagnostic_reason": "offline smoke test",
            "device_id": "board-01", "identity": {"usb_serial": "unit-a"},
            "port": "/dev/offline-a", "holder": "device-worker", "batch": "batch-1",
            "expected_image": "image-a", "candidate": self.ref("candidate.json"),
            "profile": self.ref("profile.json"), "data_conditions": {},
            "recovery_conditions": {"final_image": "image-a"},
        }
        request_path = self.root / "request.json"
        request_path.write_text(json.dumps(request))
        result = subprocess.run([
            sys.executable, "-B", str(ROOT / "device.py"), "--root", str(self.root),
            "--owner", "main", "--coordinator-generation", "1", "acquire",
            "--request", str(request_path),
        ], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["state"], "held")

        status = subprocess.run([
            sys.executable, "-B", str(ROOT / "device.py"), "--root", str(self.root), "status",
        ], capture_output=True, text=True)
        self.assertEqual(status.returncode, 0, status.stderr)
        self.assertEqual(len(json.loads(status.stdout)), 1)

    def test_integration_cli_reaches_business_validation_without_control_records(self):
        script = self.root / "scripts" / "check.py"
        script.parent.mkdir()
        script.write_text("raise SystemExit(7)\n")
        subprocess.run(["git", "-C", str(self.root), "config", "user.name", "Test"], check=True)
        subprocess.run(["git", "-C", str(self.root), "config", "user.email", "test@example.invalid"], check=True)
        subprocess.run(["git", "-C", str(self.root), "add", "scripts/check.py"], check=True)
        subprocess.run(["git", "-C", str(self.root), "commit", "-qm", "fixture"], check=True)
        (self.root / ".gitignore").write_text(".agent-runtime/\n")
        subprocess.run(["git", "-C", str(self.root), "add", ".gitignore"], check=True)
        subprocess.run(["git", "-C", str(self.root), "commit", "-qm", "ignore runtime"], check=True)
        commit = subprocess.check_output(["git", "-C", str(self.root), "rev-parse", "HEAD"], text=True).strip()
        commands = Path(self.temp.name) / "commands.json"
        commands.write_text(json.dumps([["python3", "scripts/check.py"]]))
        result = subprocess.run([
            sys.executable, "-B", str(ROOT / "integration.py"), "--root", str(self.root),
            "--owner", "main", "--generation", "1", "check", "--checker", "tester",
            "--worktree", str(self.root), "--commit", commit,
            "--commands", str(commands), "--limitation", "offline",
        ], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("coordinator", result.stderr.lower())
        store = device.Store(self.root)
        operations = store.list("operation")
        self.assertEqual(operations, [])
        self.assertEqual(store.list("check"), [])


if __name__ == "__main__":
    unittest.main()
