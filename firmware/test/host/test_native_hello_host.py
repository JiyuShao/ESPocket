"""Black-box checks against the opt-in product build, never the smoke simulator."""
import io
import json
import os
import sys
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from firmware.test.device.support.usb_test_client import PREFIX
from firmware.test.host.native_hello import HostClient, JsonLines, PROFILE, run_attempt

BUILD = Path(os.environ.get('ESPOCKET_NATIVE_BUILD', ROOT / 'build/native'))
BINARY = BUILD / 'espocket_sim'
FIXTURE = ROOT / 'firmware/test/host/fixtures/real_product_assembly_failure'


class HostReplyTests(unittest.TestCase):
    def setUp(self):
        read, write = os.pipe()
        self.writer = self.enterContext(os.fdopen(write, 'wb', buffering=0))
        self.process = SimpleNamespace(stdout=self.enterContext(os.fdopen(read, 'rb')), stdin=io.BytesIO())
        self.responses = io.BytesIO()
        self.wire = JsonLines(self.process, io.BytesIO(), self.responses)

    def test_timeout_then_late_reply_and_release_in_one_read(self):
        late = b'{"version":1,"request_id":1,"ok":false,"error_code":"late"}\n'
        release = b'{"version":1,"request_id":2,"ok":true}\n'
        snapshot = (b'{"version":1,"request_id":3,"ok":true,"snapshot":{"seq":1,"display":true,'
                    b'"surface":"watch_face","foregroundAppId":"","pageId":"","canBack":false,'
                    b'"backPending":false,"inputBusy":false}}\n')
        stop = b'{"version":1,"request_id":4,"ok":true}\n'

        def respond(line):
            # Hold hello until release is sent. The old reply cannot satisfy cleanup.
            replies = {'hello': b'', 'release': late + release, 'snapshot': snapshot, 'stop': stop}
            self.writer.write(replies[json.loads(line)['op']])
            return len(line)

        self.process.stdin = SimpleNamespace(write=respond, flush=lambda: None)
        client = HostClient(self.wire, io.BytesIO(), request_seed=0, timeout=0.1)
        report = client.attempt({}, device_id=None, suite='native-hello')
        self.assertEqual(report['status'], 'FAIL')
        self.assertIn('hello: response timeout', report['error'])
        self.assertEqual(report['cleanup']['release'], 'ok')
        self.assertEqual(report['cleanup']['finalSnapshot']['requestId'], 3)
        self.assertEqual(report['cleanup']['stop'], 'ok')
        self.assertEqual(self.responses.getvalue(), late + release + snapshot + stop + stop)

    def test_fragmented_line_and_partial_next_reply_keep_per_line_limit(self):
        self.writer.write(b'{"a":')
        self.assertEqual(self.wire.readline(8), b'')
        self.writer.write(b'1}\n{"b":')
        self.assertEqual(self.wire.readline(8), PREFIX + b'{"a":1}\n')
        self.writer.write(b'2}\n')
        self.assertEqual(self.wire.readline(8), PREFIX + b'{"b":2}\n')
        self.writer.write(b'123456789\n')
        with self.assertRaisesRegex(RuntimeError, 'oversized Host reply'):
            self.wire.readline(8)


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

    def test_runtime_hello_reports_admitted_package_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            report = run_attempt(BINARY, Path(directory), suite='runtime-hello')
            self.assertEqual(report['status'], 'PASS', report.get('error'))
            package = report['runtimePackage']
            self.assertEqual(package['id'], 'espocket.app.hello_runtime')
            self.assertTrue(package['version'])
            self.assertEqual(len(package['artifactSha256']), 64)
            self.assertGreater(package['instance'], 0)
            self.assertEqual(report['testSuite'], 'runtime-hello')
            self.assertEqual(report['cleanup']['stop'], 'ok')
            self.assertTrue(report['runtimeFrame']['sha256'])
            self.assertEqual(report['runtimeFrame']['packageId'], package['id'])
            self.assertEqual(report['runtimeFrame']['packageSha256'], package['artifactSha256'])
            self.assertEqual(report['runtimeFrame']['runtimeInstance'], package['instance'])
            self.assertTrue(report['visualVerified'])
            self.assertEqual(report['evidenceType'], 'rendered-frame')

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

    def test_owner_stop_error_fails_even_with_balanced_resources(self):
        for owner, release_error in [('app', False), ('shell', False), ('shell', True)]:
            message = 'Managed App stop failed:' if owner == 'app' else 'Circular Shell stop failed:'
            faults = {'ESPOCKET_HOST_OWNER_STOP_LOG': owner}
            if release_error:
                faults['ESPOCKET_HOST_FAIL_RELEASE'] = '1'
            with self.subTest(faults=faults), tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, faults):
                report = run_attempt(BINARY, Path(directory))
                path = Path(directory) / report['attempt']
                self.assertIn('exitCode', report, report.get('error'))
                self.assertIn(message, (path / 'stderr.log').read_text())
                self.assertEqual(report['status'], 'FAIL')
                self.assertEqual(report['exitCode'], 1)
                stop = json.loads((path / 'stdout.log').read_bytes().splitlines()[-1])
                self.assertTrue(stop['resourcesClean'])
                self.assertFalse(stop['ok'])
                self.assertEqual(stop['error_code'], 'stop_failed')
                self.assertNotIn('stop', report['cleanup'])
                self.assertIn(message, report['cleanup']['stopError'])
                if release_error:
                    self.assertIn('cleanup_failed', report['error'])
                    self.assertIn('cleanup_failed', report['cleanup']['releaseError'])
                else:
                    self.assertIn(message, report['error'])
                    self.assertEqual(report['cleanup']['release'], 'ok')
                self.assertFalse(report['cleanup']['finalSnapshot']['inputBusy'])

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
                {'op': 'snapshot'}, {'op': 'release'}, {'op': 'release'}, {'op': 'stop'}, {'op': 'stop'}]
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
            self.assertTrue(replies[-1].get('alreadyStopped'))

    def test_admission_rejection_keeps_failed_attempt_evidence(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {'ESPOCKET_HOST_REJECT_RUNTIME': '1'}):
            report = run_attempt(BINARY, Path(directory), suite='runtime-hello')
            self.assertEqual(report['status'], 'FAIL')
            self.assertIn('admission', report.get('error', '').lower())
            attempt = Path(directory) / report['attempt']
            self.assertEqual(json.loads((attempt / 'attempt.json').read_text())['status'], 'FAIL')
            original = (attempt / 'report.json').read_bytes()
            retry = run_attempt(BINARY, Path(directory), suite='runtime-hello', retry_of=report['attempt'])
            self.assertNotEqual(retry['attempt'], report['attempt'])
            self.assertEqual((attempt / 'report.json').read_bytes(), original)
