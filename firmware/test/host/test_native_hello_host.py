"""Black-box checks against the opt-in product build, never the smoke simulator."""
import hashlib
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
from firmware.test.host.native_hello import HostClient, JsonLines, PROFILE, compare_golden, run_attempt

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
        ack = b'{"version":1,"request_id":4,"ok":true,"stopping":true}\n'
        verdict = b'{"version":1,"request_id":5,"ok":true,"alreadyStopped":true,"resourcesClean":true}\n'
        stop_replies = iter((ack, verdict))

        def respond(line):
            # Hold hello until release is sent. The old reply cannot satisfy cleanup.
            op = json.loads(line)['op']
            replies = {'hello': b'', 'release': late + release, 'snapshot': snapshot}
            self.writer.write(next(stop_replies) if op == 'stop' else replies[op])
            return len(line)

        self.process.stdin = SimpleNamespace(write=respond, flush=lambda: None)
        client = HostClient(self.wire, io.BytesIO(), request_seed=0, timeout=0.1)
        report = client.attempt({}, device_id=None, suite='native-hello')
        self.assertEqual(report['status'], 'FAIL')
        self.assertIn('hello: response timeout', report['error'])
        self.assertEqual(report['cleanup']['release'], 'ok')
        self.assertEqual(report['cleanup']['finalSnapshot']['requestId'], 3)
        self.assertEqual(report['cleanup']['stop'], 'ok')
        self.assertEqual(report['cleanup']['stopReply'], json.loads(verdict))
        self.assertEqual(self.responses.getvalue(), late + release + snapshot + ack + verdict)

    def test_early_duplicate_ack_cannot_confirm_teardown(self):
        client = HostClient(self.wire, io.BytesIO(), request_seed=0)
        self.writer.write(b'{"version":1,"request_id":1,"ok":true,"stopping":true}\n'
                          b'{"version":1,"request_id":2,"ok":true,"alreadyStopped":true}\n')
        with self.assertRaisesRegex(RuntimeError, 'teardown verdict'):
            client.stop()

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
    def test_golden_mismatch_reports_hash_and_missing_extra_keys(self):
        frames = [{'suite': 'runtime-hello', 'step': 'Runtime Hello', 'rawSha256': 'a' * 64},
                  {'suite': 'runtime-hello', 'step': 'Extra', 'rawSha256': 'b' * 64}]
        golden = {'frames': {'runtime-hello': {'Runtime Hello': 'c' * 64, 'Missing': 'd' * 64}}}
        mismatches = compare_golden(frames, golden, 'runtime-hello')
        self.assertIn('runtime-hello: missing frames: Missing', mismatches)
        self.assertIn('runtime-hello: unexpected frames: Extra', mismatches)
        self.assertIn('Runtime Hello: expected ' + 'c' * 64 + ', got ' + 'a' * 64, mismatches)

    def test_golden_invalid_sha_fails_closed(self):
        self.assertIn('runtime-hello: invalid golden SHA-256', compare_golden(
            [], {'frames': {'runtime-hello': {'Runtime Hello': 'bad'}}}, 'runtime-hello'))

    def test_golden_missing_suite_fails_closed(self):
        self.assertEqual(compare_golden([], {'frames': {}}, 'runtime-hello'),
                         ['runtime-hello: missing golden manifest'])

    def test_golden_cli_mismatch_returns_failure(self):
        if not BINARY.is_file():
            self.skipTest('product Host binary is not prepared')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            golden = root / 'wrong-golden.json'
            golden.write_text(json.dumps({'frames': {
                'native-hello': {'Watch Face to Launcher (Native Hello)': 'wrong'},
            }}))
            result = subprocess.run([
                sys.executable, '-m', 'firmware.test.host.native_hello',
                '--binary', str(BINARY), '--evidence', str(root / 'evidence'),
                '--suite', 'native-hello', '--golden', str(golden),
            ], cwd=ROOT, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)


class NativeHelloHostTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not BINARY.exists():
            subprocess.run([
                sys.executable, ROOT / 'scripts/firmware/build_host_sim.py',
                '--product-fixture', '--build-dir', BUILD,
            ], check=True)
        if not BINARY.is_file() or not (BUILD / 'product-build.json').is_file():
            raise AssertionError('product Host simulator build did not produce its identity receipt')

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
            self.assertEqual(package['version'], '0.1.0')
            path = Path(directory) / report['attempt']
            staged = json.loads((path / 'storage/staged-inputs.json').read_text())
            prefix = f"apps/{package['id']}/"
            digest = hashlib.sha256()
            for name, sha in sorted(staged.items()):
                if name.startswith(prefix):
                    digest.update(name.removeprefix(prefix).encode() + b'\0' + sha.encode())
            self.assertEqual(package['artifactSha256'], digest.hexdigest())
            self.assertGreater(package['instance'], 0)
            self.assertEqual(report['testSuite'], 'runtime-hello')
            self.assertEqual(report['cleanup']['stop'], 'ok')
            self.assertEqual(report['cleanup']['stopReply'], json.loads((path / 'stdout.log').read_bytes().splitlines()[-1]))
            self.assertTrue(report['cleanup']['stopReply']['resourcesClean'])
            frame_path = path / report['runtimeFrame']['rgb565']
            self.assertTrue(frame_path.is_file())
            self.assertEqual(report['runtimeFrame']['sha256'], hashlib.sha256(frame_path.read_bytes()).hexdigest())
            self.assertEqual(report['runtimeFrame']['packageVersion'], package['version'])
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

    def test_runtime_stop_failure_preserves_teardown_verdict(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {'ESPOCKET_HOST_RUNTIME_STOP_FAILED': '1'}):
            report = run_attempt(BINARY, Path(directory), suite='runtime-hello')
            self.assertEqual(report['status'], 'FAIL')
            self.assertEqual(report['exitCode'], 1)
            self.assertEqual([s['status'] for s in report['steps']], ['PASS'] * 5)
            path = Path(directory) / report['attempt']
            verdict = json.loads((path / 'stdout.log').read_bytes().splitlines()[-1])
            self.assertTrue(verdict['resourcesClean'])
            self.assertTrue(verdict['alreadyStopped'])
            self.assertFalse(verdict['ok'])
            self.assertEqual(verdict['error_code'], 'stop_failed')
            self.assertNotIn('stop', report['cleanup'])
            self.assertIn('stop_failed', report['cleanup']['stopError'])
            self.assertIn('injected Runtime stop failure', report['cleanup']['stopError'])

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
            self.assertEqual([r['request_id'] for r in replies], list(range(len(commands))))
            self.assertFalse(replies[-5]['snapshot']['inputBusy'])
            self.assertEqual(replies[-5]['snapshot']['surface'], 'watch_face')
            self.assertTrue(all(r['ok'] for r in replies[-4:]))
            self.assertTrue(replies[-2]['stopping'])
            self.assertTrue(replies[-1]['alreadyStopped'])
            self.assertTrue(replies[-1]['resourcesClean'])

    def test_admission_rejection_keeps_failed_attempt_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.dict(os.environ, {'ESPOCKET_HOST_REJECT_RUNTIME': '1'}):
                report = run_attempt(BINARY, root, suite='runtime-hello')
            self.assertEqual(report['status'], 'FAIL')
            self.assertEqual(report.get('admissionPhase'), 'discovery')
            self.assertIn('Package discovery rejected: builtin_system_mismatch', report['admissionDiagnostic'])
            self.assertEqual(report['steps'], [])
            self.assertEqual(report['cleanup']['release'], 'ok')
            self.assertTrue(report['cleanup']['stopReply']['resourcesClean'])
            self.assertNotIn('runtimePackage', report)
            self.assertNotIn('runtimeFrame', report)
            self.assertIn('admission', report.get('error', '').lower())
            attempt = root / report['attempt']
            self.assertEqual(json.loads((attempt / 'attempt.json').read_text())['status'], 'FAIL')
            original_attempt = (attempt / 'attempt.json').read_bytes()
            original_report = (attempt / 'report.json').read_bytes()
            retry = run_attempt(BINARY, root, suite='runtime-hello', retry_of=report['attempt'])
            self.assertEqual(retry['status'], 'PASS', retry.get('error'))
            self.assertEqual(retry['retryOf'], report['attempt'])
            self.assertEqual(retry['runtimePackage']['id'], 'espocket.app.hello_runtime')
            self.assertNotEqual(retry['attempt'], report['attempt'])
            self.assertEqual((attempt / 'attempt.json').read_bytes(), original_attempt)
            self.assertEqual((attempt / 'report.json').read_bytes(), original_report)
