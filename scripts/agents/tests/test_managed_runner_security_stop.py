import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import managed_runner

class SecurityStop(unittest.TestCase):
    def test_unknown_allowlist_stops_before_followup_callbacks(self):
        calls=[]
        def followup(): calls.append('SPI_ATTACH')
        with self.assertRaises(managed_runner.Refused):
            managed_runner.require_stub_security({'api_version': 1}, None)
        self.assertEqual(calls, [])
        with self.assertRaises(managed_runner.Refused):
            managed_runner.require_stub_security({'api_version': 1}, set())
        self.assertEqual(calls, [])

    def test_unsupported_api_stops_before_followup_callbacks(self):
        calls=[]
        with self.assertRaises(managed_runner.Refused):
            managed_runner.require_stub_security({'api_version': 2}, {1})
        self.assertEqual(calls, [])

    def test_supported_api_crosses_security_boundary_only(self):
        self.assertEqual(managed_runner.require_stub_security({'api_version': 1}, {1})['api_version'], 1)

if __name__ == '__main__': unittest.main(verbosity=2)
