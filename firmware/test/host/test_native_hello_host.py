"""Black-box checks against the opt-in product build, never the smoke simulator."""
import json
import os
import sys
from unittest.mock import patch
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from firmware.test.host.native_hello import PROFILE, run_attempt

BUILD = Path(os.environ.get('ESPOCKET_NATIVE_BUILD', ROOT / 'build/native'))
BINARY = BUILD / 'espocket_sim'
FIXTURE = ROOT / 'firmware/test/host/fixtures/real_product_assembly_failure'


@unittest.skipUnless('ESPOCKET_NATIVE_BUILD' in os.environ or BINARY.exists(), 'build the native product simulator first')
class NativeHelloHostTests(unittest.TestCase):
    def test_shared_scenario_observes_product_navigation(self):
        with tempfile.TemporaryDirectory() as directory:
            report = run_attempt(BINARY, Path(directory))
            self.assertEqual(report['status'], 'PASS', report.get('error'))
            by_seq = {s['seq']: s for s in report['snapshots']}
            self.assertEqual(by_seq[1]['surface'], 'watch_face')
            path = Path(directory) / report['attempt']
            replies = {r['request_id']: r for r in map(json.loads, (path / 'stdout.log').read_text().splitlines())}
            for sample in by_seq.values():
                self.assertEqual(sample['observationSeq'], sample['seq'])
                self.assertEqual(replies[sample['requestId']]['snapshot']['seq'], sample['seq'])
            states = [by_seq[step['afterSeq']] for step in report['steps']]
            self.assertEqual([(s['surface'], s['foregroundAppId'], s['pageId'], s['canBack']) for s in states], [
                ('launcher', '', '', False), ('launcher', 'espocket.app.hello', 'root', False),
                ('launcher', 'espocket.app.hello', 'detail', True), ('launcher', 'espocket.app.hello', 'root', False),
                ('watch_face', '', '', False)])
            self.assertTrue(all(s['display'] and not s['backPending'] and not s['inputBusy'] for s in states))
            self.assertEqual(report['cleanup']['stop'], 'ok')
            self.assertEqual(report['exitCode'], 0)

    def test_non_edge_back_times_out_and_successful_retry_preserves_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            profile = root / 'non-edge.json'
            profile.write_text(json.dumps(dict(json.loads(PROFILE.read_text()), edge_back=[[100, 233], [300, 233]])))
            failed = run_attempt(BINARY, root, profile=profile)
            self.assertEqual(failed['status'], 'FAIL')
            self.assertIn('owner state timeout', failed['error'])
            self.assertEqual(failed['cleanup']['finalSnapshot']['pageId'], 'detail')
            self.assertEqual(failed['cleanup']['release'], 'ok')
            self.assertEqual(failed['cleanup']['stop'], 'ok')
            previous = root / failed['attempt'] / 'report.json'
            original = previous.read_bytes()
            retry = run_attempt(BINARY, root, retry_of=failed['attempt'])
            self.assertEqual(retry['status'], 'PASS', retry.get('error'))
            self.assertNotEqual(retry['attempt'], failed['attempt'])
            self.assertEqual(retry['retryOf'], failed['attempt'])
            self.assertEqual(previous.read_bytes(), original)

    def test_independent_cleanup_failures_never_pass(self):
        for release, stop in ((True, False), (False, True), (True, True)):
            faults = {f'ESPOCKET_HOST_FAIL_{k}': '1' for k, enabled in [('RELEASE', release), ('STOP', stop)] if enabled}
            with self.subTest(faults=faults), tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, faults):
                report = run_attempt(BINARY, Path(directory))
                self.assertEqual(report['status'], 'FAIL')
                self.assertEqual(report['backend'], 'Host')
                self.assertEqual([step['status'] for step in report['steps']], ['PASS'] * 5)
                self.assertEqual('releaseError' in report['cleanup'], release)
                self.assertEqual('stopError' in report['cleanup'], stop)
                self.assertEqual(report['exitCode'], int(stop))
                self.assertFalse(report['cleanup']['finalSnapshot']['inputBusy'])
                if release:
                    self.assertIn('cleanup_failed', report['error'])
                if stop:
                    self.assertIn('stop_failed', report['cleanup']['stopError'])
                else:
                    self.assertEqual(report['cleanup']['stop'], 'ok')

    def test_tap_does_not_open_launcher_and_release_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            storage = Path(directory) / 'storage'
            subprocess.run([sys.executable, FIXTURE / 'prepare_case.py', ROOT, BUILD / 'inputs', storage], check=True)
            commands = [{'op': 'hello'}, {'op': 'stimulus.touch', 'points': [
                {'x': 233, 'y': 233, 'pressed': True, 'elapsedMs': 0},
                {'x': 233, 'y': 233, 'pressed': False, 'elapsedMs': 80}]},
                {'op': 'snapshot'}, {'op': 'stimulus.powerShort'},
                *[{'op': 'input_tick', 'advance_ms': 40} for _ in range(7)],
                {'op': 'snapshot'}, {'op': 'release'}, {'op': 'release'}, {'op': 'stop'}]
            payload = ''.join(json.dumps(dict(command, version=1, request_id=i)) + '\n'
                              for i, command in enumerate(commands))
            process = subprocess.run([BINARY, storage], input=payload, text=True, capture_output=True, timeout=20)
            self.assertEqual(process.returncode, 0, process.stderr[-2000:])
            replies = [json.loads(line) for line in process.stdout.splitlines()]
            self.assertEqual(replies[0]['image_identity'], 'espocket-host-product')
            self.assertTrue(replies[2]['snapshot']['inputBusy'])
            self.assertEqual(replies[3]['error_code'], 'busy')
            self.assertFalse(replies[-4]['snapshot']['inputBusy'])
            self.assertEqual(replies[-4]['snapshot']['surface'], 'watch_face')
            self.assertTrue(all(reply['ok'] for reply in replies[-3:]))
