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
            self.assertEqual(report['sourceTree']['status'], 'clean')
            self.assertTrue(report['sourceCommit'])
            self.assertTrue(report['sourceTree']['tree'])
            self.assertEqual(len(report['sourceTree']['statusSha256']), 64)
            self.assertIn('CircularShell', report['layers']['L3']['coverageGap'])
            self.assertEqual(
                {item['status'] for item in report['layers']['L4']['negativePaths']}, {'PASS'})
            self.assertTrue(all(item['ranOneTest'] and not item['skipped']
                                for item in report['layers']['L4']['negativePaths']))

    def test_dirty_source_tree_is_rejected(self):
        marker = ROOT / '.offline-evidence-dirty-test'
        try:
            marker.write_text('intentional dirty-tree probe\n')
            result = subprocess.run(
                [sys.executable, '-B', str(ENTRY)],
                cwd=ROOT, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('source tree is dirty', result.stderr)
        finally:
            marker.unlink(missing_ok=True)

    def test_not_run_layers_never_return_success(self):
        import runpy
        module = runpy.run_path(str(ENTRY), run_name='offline_evidence_test')
        source = {'commit': 'fixture', 'tree': 'fixture', 'status': 'clean', 'statusSha256': '0' * 64}
        original = module['l3_report']
        original_l4 = module['l4_report']
        try:
            module['l3_report'] = lambda: {
                'status': 'NOT_RUN', 'coverageStatus': 'NOT_COVERED',
                'evidenceType': 'host-business-owner-chain',
            }
            module['l4_report'] = lambda: {
                'status': 'PASS', 'evidenceType': 'protocol-simulation',
                'negativePaths': [],
            }
            report = module['build_report'](source)
            self.assertEqual(report['status'], 'NOT_RUN')
            self.assertEqual(module['exit_code'](report['status']), 1)
        finally:
            module['l3_report'] = original
            module['l4_report'] = original_l4

    def test_existing_output_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            report_path = Path(directory) / 'nav-min-01.json'
            original = b'previous immutable report\n'
            report_path.write_bytes(original)
            second = subprocess.run(
                [sys.executable, '-B', str(ENTRY), '--output', str(report_path)],
                cwd=ROOT, capture_output=True, text=True)
            self.assertNotEqual(second.returncode, 0)
            self.assertIn('refusing to overwrite', second.stderr)
            self.assertEqual(report_path.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()
