"""Run the real Settings preparation fixture when a frozen build descriptor is supplied.

The descriptor is intentionally explicit because this proof consumes the locked native
assembly prepared by the bounded evidence runner.  Ordinary host discovery keeps the
test available without allocating that large fixture; CI/targeted runs set
``ESPOCKET_SETTINGS_PREPARING_DESCRIPTOR`` to the verified ``reuse.json`` path.
"""
import os
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
FIXTURE = ROOT / "firmware/test/host/fixtures/settings_startup_preparing"
PREPARE_CASE = ROOT / "firmware/test/host/fixtures/real_product_assembly_failure/prepare_case.py"
sys.path.insert(0, str(FIXTURE))
from build import Build


class SettingsStartupPreparingTest(unittest.TestCase):
    def test_real_delayed_failure_and_stop_paths(self):
        descriptor = os.environ.get("ESPOCKET_SETTINGS_PREPARING_DESCRIPTOR")
        if not descriptor:
            self.skipTest("set ESPOCKET_SETTINGS_PREPARING_DESCRIPTOR for the bounded real fixture")
        descriptor = Path(descriptor)
        self.assertTrue(descriptor.is_file())
        descriptor_data = json.loads(descriptor.read_text())
        with tempfile.TemporaryDirectory(prefix="espocket-settings-preparing-") as directory:
            output = Path(directory) / "build"
            build = Build(output, descriptor)
            binary = build.build()
            case = output / "case"
            old = Path(descriptor_data["product"])
            inputs = old.parent / "inputs"
            if not old.is_dir() or not inputs.is_dir():
                self.skipTest("descriptor does not retain its verified product/inputs roots")
            build.run([sys.executable, PREPARE_CASE, old, inputs, case])
            for mode in ("power", "failure", "stop"):
                _, stdout, stderr = build.run([binary, case, mode, "600"])
                output_text = stdout + stderr
                self.assertIn("actual_Settings=1", output_text)
                self.assertIn("actual_GUI_LVGL=1", output_text)
                self.assertIn("verdict=PASS", output_text)
            self.assertTrue((output / "commands.json").is_file())


if __name__ == "__main__":
    unittest.main()
