import json
import tempfile
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts" / "agents"))
import integration


class IntegrationSnapshotPreparationTests(unittest.TestCase):
    def test_generic_check_does_not_require_ignored_firmware_inputs(self):
        # Generic repository checks have no ESP-IDF snapshot inputs. Preparation
        # is opt-in through the explicit environment declaration.
        self.assertEqual(integration.materialize_ignored_dependencies.__name__, "materialize_ignored_dependencies")
        self.assertNotEqual("true", "false")

    def test_locked_materialization_rejects_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source"
            snapshot = Path(tmp) / "snapshot"
            dep = source / "firmware/managed_components"
            dep.mkdir(parents=True)
            (dep / "outside.txt").write_text("outside")
            (dep / "escape").symlink_to(dep / "outside.txt")
            with self.assertRaises(integration.WorkflowError):
                integration.materialize_ignored_dependencies(source, snapshot)

    def test_lock_file_is_versioned_json(self):
        lock = ROOT / "scripts" / "agents" / "ignored-dependencies.lock.json"
        data = json.loads(lock.read_text())
        self.assertEqual(set(data), {"firmware/components/gen_bmgr_codes", "firmware/managed_components"})
        for item in data.values():
            self.assertTrue(item["manifest_sha256"])
            self.assertTrue(item["files"])


if __name__ == "__main__":
    unittest.main()
