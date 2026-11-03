"""Run the separately admitted complete Product same-object host executable.

Discovery never copies SDK inputs or starts a build. See the fixture README for
configuration and immutable-source evidence requirements before opting in.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[3]
PRODUCT_FIXTURE = ROOT / 'firmware/test/host/fixtures/real_product_assembly_failure'
sys.path.insert(0, str(PRODUCT_FIXTURE))
from process_control import spawn_command, stop_command


class RealSameObjectLifecycleTest(unittest.TestCase):
    @unittest.skipUnless(os.environ.get('ESPOCKET_SAME_OBJECT_RUN_RECEIPT'),
                         'Requires separately admitted complete Product build and run receipt')
    def test_three_normal_cycles_on_one_product(self):
        receipt_path = Path(os.environ['ESPOCKET_SAME_OBJECT_RUN_RECEIPT']).resolve()
        receipt = json.loads(receipt_path.read_text())
        binary = Path(receipt['binary']).resolve()
        case = Path(receipt['case']).resolve()
        fixture = ROOT / 'firmware/test/host/fixtures/real_same_object_lifecycle/lifecycle.cpp'
        digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
        self.assertEqual(digest(binary), receipt['binary_sha256'])
        self.assertEqual(digest(fixture), receipt['fixture_sha256'])
        # The coordinator supplies independent source/build provenance, not merely
        # a path to the older fresh-process Product executable.
        self.assertTrue(receipt['source_commit'])
        self.assertTrue(receipt['production_translation_units'])
        self.assertTrue(receipt['frozen_input_inventory'])
        self.assertTrue((case / 'staged-inputs.json').is_file())
        evidence = os.environ.get('ESPOCKET_SAME_OBJECT_EVIDENCE_ROOT')
        attempt = Path(tempfile.mkdtemp(prefix='espocket-same-object-', dir=evidence))
        print('Same-object execution evidence: ' + str(attempt), flush=True)
        report = {'result': 'incomplete', 'receipt': receipt, 'receipt_sha256': digest(receipt_path),
                  'argv': [str(binary), str(case)], 'ci_passed': False,
                  'limits': ['Host hardware boundaries only; no physical acceptance.',
                             'Build provenance requires independent review of the supplied receipt.',
                             'No arbitrary in-flight GUI callback race or latency claim.']}
        def save():
            (attempt / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
        save()
        failure = None
        cleanup = None
        start = time.monotonic()
        peak = 0
        with (attempt / 'run.log').open('wb') as log:
            child = spawn_command(report['argv'], cwd=attempt, stdout=log, stderr=subprocess.STDOUT)
            report['pid'] = child.pid
            try:
                while child.poll() is None:
                    output = subprocess.check_output(['/bin/ps', '-axo', 'pid=,ppid=,rss='], text=True)
                    rows = {int(v[0]): (int(v[1]), int(v[2])) for line in output.splitlines()
                            if len(v := line.split()) == 3}
                    descendants = {child.pid}
                    while True:
                        expanded = descendants | {pid for pid, (parent, _) in rows.items() if parent in descendants}
                        if expanded == descendants: break
                        descendants = expanded
                    peak = max(peak, sum(rows[pid][1] for pid in descendants if pid in rows))
                    if peak > 512 * 1024: failure = 'RSS exceeds 512MiB'
                    if time.monotonic() - start > 120: failure = 'timeout'
                    if (attempt / 'run.log').stat().st_size > 16 * 1024 * 1024: failure = 'log exceeds 16MiB'
                    if failure: break
                    time.sleep(.2)
            finally:
                if child.poll() is None: cleanup = stop_command(child)
                report.update(exit_code=child.wait(), waited=True, cleanup=cleanup,
                              failure=failure, peak_tree_rss_kib=peak,
                              elapsed_seconds=time.monotonic() - start)
                save()
        report['log_sha256'] = digest(attempt / 'run.log')
        save()
        self.assertIsNone(failure, str(attempt))
        self.assertEqual(report['exit_code'], 0, str(attempt))
        output = (attempt / 'run.log').read_text()
        for marker in ('STOP_START_COMPLETE', 'DEINIT_INIT_COMPLETE'):
            for round_number in range(1, 4):
                self.assertEqual(output.count(f'{marker} {round_number}\n'), 1)
        self.assertIn('PASS same_object_lifecycle stop_start=3 deinit_init=3', output)
        addresses = {line.split('system=')[1].split()[0]
                     for line in output.splitlines() if line.startswith('SAMPLE ')}
        self.assertEqual(len(addresses), 1)
        self.assertEqual(sum(line.startswith('SAMPLE ') for line in output.splitlines()), 8)
        report['result'] = 'passed'
        save()
