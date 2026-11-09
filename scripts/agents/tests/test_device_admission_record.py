import json
import unittest
from pathlib import Path


RECORD = (Path(__file__).parents[3] / ".scratch/035-035-product-settings-app/evidence/2026-11-08-admission-decision-11.json")


class DeviceAdmissionRecordTests(unittest.TestCase):
    def test_one_shot_failure_has_explicit_successor_and_scope(self):
        record = json.loads(RECORD.read_text())
        self.assertEqual(record["decision"], "GO")
        self.assertTrue(record["expires_after_attempt"])
        self.assertEqual(record["scope"]["generation"], 12)
        self.assertEqual(record["scope"]["operation_id"], "operation-2b02d9a639d747568943dd1ca4b20b57")
        self.assertEqual(record["attempt"]["status"], "FAIL")
        self.assertFalse(record["attempt"]["rom_sync_observed"])
        self.assertFalse(record["attempt"]["query_sent"])
        self.assertIn("new explicit authorization", record["successor"]["next_action"])
        self.assertIn("flash", record["successor"]["forbidden"])


if __name__ == "__main__":
    unittest.main()
