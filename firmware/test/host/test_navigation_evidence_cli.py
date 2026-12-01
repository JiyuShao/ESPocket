"""Test the offline NAV-MIN-01 layered evidence entry."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
ENTRY = ROOT / 'scripts/firmware/run_navigation_evidence.py'


class NavigationEvidenceCliTest(unittest.TestCase):
    def test_entry_writes_independent_four_state_report(self):
        with tempfile.TemporaryDirectory() as directory:
            report_path = Path(directory) / 'nav-min-01.json'
            result = subprocess.run(
                [sys.executable, '-B', str(ENTRY), '--output', str(report_path)],
                cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(result.returncode, 1, result.stderr)
            report = json.loads(report_path.read_text())
            self.assertEqual(report['requirement'], 'NAV-MIN-01')
            self.assertEqual(report['status'], 'BLOCKED')
            self.assertEqual(report['layers']['L3']['status'], 'BLOCKED')
            self.assertEqual(report['layers']['L3']['coverageStatus'], 'NOT_COVERED')
            self.assertEqual(report['layers']['L4']['status'], 'PASS')
            self.assertEqual(report['layers']['L4']['evidenceType'], 'protocol-simulation')
            self.assertEqual(report['layers']['L5']['status'], 'NOT_RUN')
            self.assertEqual(report['layers']['L6']['status'], 'NOT_RUN')
            self.assertTrue(report['sourceCommit'])
            self.assertIn('CircularShell', report['layers']['L3']['coverageGap'])
            self.assertEqual(
                {item['status'] for item in report['layers']['L4']['negativePaths']}, {'PASS'})


if __name__ == '__main__':
    unittest.main()
