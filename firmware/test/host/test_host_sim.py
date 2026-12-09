"""Headless Host smoke and failure-path checks."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
BUILD = ROOT / 'build/host-sim'
BINARY = BUILD / 'espocket_sim'


class HostSimulatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run(['cmake', '-S', str(ROOT / 'firmware/host'), '-B', str(BUILD)], check=True)
        subprocess.run(['cmake', '--build', str(BUILD), '--target', 'espocket_sim', '-j2'], check=True)

    def run_sim(self, commands, env=None):
        with tempfile.TemporaryDirectory(prefix='espocket-host-test-') as root:
            result = subprocess.run([str(BINARY), root], input=''.join(json.dumps(c) + '\n' for c in commands),
                                    text=True, capture_output=True, env=env, check=False)
            evidence = list(Path(root).iterdir())
            self.assertTrue(evidence)
            attempt = next(path for path in evidence if (path / 'attempt.json').exists())
            report = json.loads((attempt / 'report.json').read_text()) if (attempt / 'report.json').exists() else None
            snapshots = [name for name in ('snapshot.initial.json', 'snapshot.final.json') if (attempt / name).exists()]
            return result, [json.loads(line) for line in result.stdout.splitlines()], report, snapshots

    def test_protocol_input_snapshot_capture_and_release(self):
        result, replies, report, snapshots = self.run_sim([
            {'version': 1, 'request_id': 1, 'op': 'hello'},
            {'version': 1, 'request_id': 2, 'op': 'input_tick', 'elapsedMs': 25},
            {'version': 1, 'request_id': 3, 'op': 'stimulus.touch',
             'points': [{'x': 1, 'y': 1, 'elapsedMs': 0, 'pressed': True},
                        {'x': 1, 'y': 1, 'elapsedMs': 40, 'pressed': False}]},
            {'version': 1, 'request_id': 4, 'op': 'snapshot'},
            {'version': 1, 'request_id': 5, 'op': 'screenshot'},
            {'version': 1, 'request_id': 6, 'op': 'screenshot.read', 'capture_id': 1, 'offset': 0, 'length': 2},
            {'version': 1, 'request_id': 7, 'op': 'release'},
            {'version': 1, 'request_id': 8, 'op': 'stop'},
        ])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(all(reply['ok'] for reply in replies))
        self.assertEqual(replies[3]['snapshot']['surface'], 'launcher')
        self.assertEqual(replies[5]['capture_id'], 1)
        self.assertEqual(replies[5]['pixel_hex'], '0101')
        self.assertEqual(replies[5]['sha256'], replies[4]['screenshot']['sha256'])
        self.assertEqual(replies[4]['screenshot']['source'], 'host-synthetic-framebuffer')
        self.assertEqual(report['status'], 'PASS')
        self.assertIn('snapshot.initial.json', snapshots)
        self.assertIn('snapshot.final.json', snapshots)

    def test_touch_trace_validation(self):
        invalid = [
            [],
            [{'x': 1, 'y': 1, 'elapsedMs': 0, 'pressed': True}],
            [{'x': 1, 'y': 1, 'elapsedMs': 0, 'pressed': True}] * 17,
            [{'x': -1, 'y': 1, 'elapsedMs': 0, 'pressed': True}, {'x': -1, 'y': 1, 'elapsedMs': 40, 'pressed': False}],
            [{'x': 466, 'y': 1, 'elapsedMs': 0, 'pressed': True}, {'x': 466, 'y': 1, 'elapsedMs': 40, 'pressed': False}],
            [{'x': 1, 'y': 1, 'elapsedMs': 0, 'pressed': True}, {'x': 2, 'y': 1, 'elapsedMs': 20, 'pressed': False}],
            [{'x': 1, 'y': 1, 'elapsedMs': 1, 'pressed': True}, {'x': 1, 'y': 1, 'elapsedMs': 41, 'pressed': False}],
            [{'x': 1, 'y': 1, 'elapsedMs': 0, 'pressed': 'true'}, {'x': 1, 'y': 1, 'elapsedMs': 40, 'pressed': False}],
        ]
        commands = [{'version': 1, 'request_id': i + 1, 'op': 'stimulus.touch', 'points': points}
                    for i, points in enumerate(invalid)]
        commands += [{'version': 1, 'request_id': 99, 'op': 'stimulus.touch', 'points': [
            {'x': 1, 'y': 1, 'elapsedMs': 0, 'pressed': True},
            {'x': 1, 'y': 1, 'elapsedMs': 40, 'pressed': False}]},
            {'version': 1, 'request_id': 100, 'op': 'stop'}]
        result, replies, _, _ = self.run_sim(commands)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(all(reply['error_code'] == 'bad_request' for reply in replies[:-2]))
        self.assertTrue(replies[-2]['ok'])

    def test_release_failure_is_recorded(self):
        env = dict(os.environ, ESPOCKET_HOST_FAIL_RELEASE='1')
        result, replies, report, _ = self.run_sim([
            {'version': 1, 'request_id': 1, 'op': 'release'},
            {'version': 1, 'request_id': 2, 'op': 'stop'},
        ], env)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(replies[-1]['error_code'], 'cleanup_failed')
        self.assertEqual(report['status'], 'FAIL')


if __name__ == '__main__':
    unittest.main()
