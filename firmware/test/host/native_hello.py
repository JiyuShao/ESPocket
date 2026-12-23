"""Run only the shared Native Hello scenario against a real product build."""
import argparse
import hashlib
import json
from pathlib import Path
import os
import select
import subprocess
import sys
import uuid

from firmware.test.device.support.device_test_runner import DeviceTestRunner
from firmware.test.device.support.usb_test_client import DeviceTestError, PREFIX
from scripts.firmware.capture_device_screen import download_frame, encode_png, rgb565_to_rgb
from firmware.test.shared.native_hello import HOME, run_runtime_hello

ROOT = Path(__file__).resolve().parents[3]
FIXTURE = ROOT / 'firmware/test/host/fixtures/real_product_assembly_failure'
PROFILE = ROOT / 'firmware/test/device/profiles/circular-466.json'
GOLDEN = ROOT / 'firmware/test/host/golden/host-frames.json'
EXPECTED_FRAME_SIZE = 466


def validate_frame_meta(meta):
    if (not isinstance(meta, dict) or meta.get('width') != EXPECTED_FRAME_SIZE or
            meta.get('height') != EXPECTED_FRAME_SIZE or
            meta.get('size') != EXPECTED_FRAME_SIZE * EXPECTED_FRAME_SIZE * 2):
        width = meta.get('width') if isinstance(meta, dict) else None
        height = meta.get('height') if isinstance(meta, dict) else None
        raise DeviceTestError(f'unexpected rendered frame size: {width}x{height}')


def compare_golden(frames, golden, suite):
    """Return frame-key and SHA-256 mismatches for one stable-page suite."""
    if not isinstance(golden, dict) or not isinstance(golden.get('frames'), dict):
        return [f'{suite}: invalid golden manifest']
    expected = golden['frames'].get(suite)
    if not isinstance(expected, dict) or not expected:
        return [f'{suite}: missing golden manifest']
    if any(not isinstance(key, str) or not isinstance(value, str) or
           len(value) != 64 or any(c not in '0123456789abcdef' for c in value)
           for key, value in expected.items()):
        return [f'{suite}: invalid golden SHA-256']
    actual_frames = [frame for frame in frames if frame.get('suite') == suite]
    expected_keys = set(expected)
    actual_keys = [frame.get('step') for frame in actual_frames]
    actual_key_set = set(actual_keys)
    mismatches = []
    if not actual_frames:
        mismatches.append(f'{suite}: no rendered frames')
    missing = sorted(expected_keys - actual_key_set)
    extra = sorted(actual_key_set - expected_keys)
    if missing:
        mismatches.append(f'{suite}: missing frames: {", ".join(missing)}')
    if extra:
        mismatches.append(f'{suite}: unexpected frames: {", ".join(extra)}')
    if len(actual_keys) != len(actual_key_set):
        mismatches.append(f'{suite}: duplicate frame keys')
    for frame in actual_frames:
        wanted = expected.get(frame.get('step'))
        if wanted is not None and wanted != frame['rawSha256']:
            mismatches.append(f"{frame['step']}: expected {wanted}, got {frame['rawSha256']}")
    return mismatches


def update_golden(golden_path, frames):
    """Explicitly replace one suite in an existing valid manifest."""
    if golden_path is None or not golden_path.is_file():
        raise ValueError('golden manifest is required for --update-golden')
    manifest = json.loads(golden_path.read_text())
    if not isinstance(manifest, dict) or not isinstance(manifest.get('frames'), dict):
        raise ValueError('invalid golden manifest')
    suite = frames[0]['suite'] if frames else None
    if not suite:
        raise ValueError('cannot update golden from an empty frame result')
    manifest['frames'][suite] = {frame['step']: frame['rawSha256'] for frame in frames}
    golden_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n')
    return manifest


def _apply_golden(report, golden_path, update_golden_manifest):
    if update_golden_manifest:
        if not report.get('frames'):
            return 'golden update failed: no rendered frames'
        try:
            update_golden(golden_path, report['frames'])
        except (OSError, ValueError, json.JSONDecodeError) as error:
            return f'golden update failed: {error}'
        return None
    if golden_path is None or not golden_path.is_file():
        return f'golden comparison failed: missing manifest {golden_path}'
    try:
        golden_data = json.loads(golden_path.read_text())
        mismatches = compare_golden(report.get('frames', []), golden_data, report['testSuite'])
    except (OSError, ValueError, json.JSONDecodeError) as error:
        mismatches = [f'{report["testSuite"]}: invalid golden manifest: {error}']
    return 'golden mismatch: ' + '; '.join(mismatches) if mismatches else None


class JsonLines:
    """Adapt the existing framed client to the Host process, one request at a time."""
    def __init__(self, process, commands, responses):
        self.process = process
        self.commands = commands
        self.responses = responses
        self.pending = bytearray()

    def write(self, frame):
        line = frame.removeprefix(PREFIX)
        self.commands.write(line)
        self.commands.flush()
        self.process.stdin.write(line)
        self.process.stdin.flush()
        return len(frame)

    def readline(self, limit):
        # A delayed response can share a pipe read with the next cleanup reply.
        if b'\n' not in self.pending:
            if not select.select([self.process.stdout], [], [], 0.05)[0]:
                return b''
            chunk = os.read(self.process.stdout.fileno(), limit)
            if not chunk:
                raise RuntimeError('unexpected Host EOF')
            self.responses.write(chunk)
            self.responses.flush()
            self.pending.extend(chunk)
        end = self.pending.find(b'\n') + 1
        if not end:
            if len(self.pending) >= limit:
                raise RuntimeError('oversized Host reply')
            return b''
        line = self.pending[:end]
        del self.pending[:end]
        if end > limit:
            raise RuntimeError('oversized Host reply')
        return PREFIX + line


class HostClient(DeviceTestRunner):
    def __init__(self, *args, startup_log=None, evidence_path=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.startup_log = startup_log
        self.admission_diagnostic = None
        self.evidence_path = evidence_path
        self.frame_records = []
        self.runtime_frame = None
        self.current_suite = 'native-hello'
        self._runtime_frame_captured = False

    def _capture_frame(self, state, name):
        meta, raw = download_frame(self, chunk_size=512)
        validate_frame_meta(meta)
        if self.evidence_path is None:
            return
        if meta['width'] != EXPECTED_FRAME_SIZE or meta['height'] != EXPECTED_FRAME_SIZE:
            raise DeviceTestError(f"unexpected rendered frame size: {meta['width']}x{meta['height']}")
        frame_dir = self.evidence_path / 'frames'
        frame_dir.mkdir(exist_ok=True)
        index = len(self.frame_records) + 1
        rgb565 = frame_dir / f'frame-{index:03d}.rgb565'
        png = frame_dir / f'frame-{index:03d}.png'
        rgb565.write_bytes(raw)
        png.write_bytes(encode_png(meta['width'], meta['height'], rgb565_to_rgb(raw)))
        self.frame_records.append({**meta, 'rawSha256': hashlib.sha256(raw).hexdigest(),
                                   'rgb565': str(rgb565.relative_to(self.evidence_path)),
                                   'png': str(png.relative_to(self.evidence_path)),
                                   'step': name, 'suite': self.current_suite, 'seq': state['seq']})

    def _capture_runtime_frame(self, state):
        self._capture_frame(state, 'Runtime Hello')
        if self.frame_records:
            latest = self.frame_records[-1]
            self.runtime_frame = {**latest, 'packageId': state.get('packageId'),
                                  'packageVersion': state.get('packageVersion'),
                                  'packageSha256': state.get('packageSha256'),
                                  'runtimeInstance': state.get('runtimeInstance')}

    def stimulate(self, name, op, expected, *, quiet_window=0, **parameters):
        state = super().stimulate(name, op, expected, quiet_window=quiet_window, **parameters)
        if state.get('foregroundAppId') != 'espocket.app.hello_runtime' or not self._runtime_frame_captured:
            self._capture_frame(state, name)
        return state

    def snapshot(self):
        state = super().snapshot()
        state.update(observationSeq=state['seq'], requestId=self.request_id)
        if state.get('foregroundAppId') == 'espocket.app.hello_runtime' and not self._runtime_frame_captured:
            self._capture_runtime_frame(state)
            self._runtime_frame_captured = True
        return state

    def native_hello(self, profile):
        initial = self.snapshot()
        if initial['inputBusy'] or any(initial[k] != v for k, v in HOME.items()):
            raise RuntimeError('Host must boot idle on Watch Face')
        super().native_hello(profile)

    def runtime_hello(self, profile):
        # Core discovers the fixture's single Runtime package before hello.
        # Fail here, not after tapping a missing app and timing out.
        if self.startup_log is not None:
            with self.startup_log.open(errors='replace') as log:
                for line in log:
                    if 'Package discovery rejected:' in line:
                        self.admission_diagnostic = line.strip()
                        raise DeviceTestError(f'admission discovery failed: {self.admission_diagnostic}')
        initial = self.snapshot()
        if initial['inputBusy'] or any(initial[k] != v for k, v in HOME.items()):
            raise RuntimeError('Host must boot idle on Watch Face')
        run_runtime_hello(self, profile)
        runtime_snapshots = [sample for sample in self.snapshots
                             if sample.get('foregroundAppId') == 'espocket.app.hello_runtime']
        if not runtime_snapshots:
            raise RuntimeError('Runtime Hello produced no foreground package snapshot')
        identity = {(sample.get('packageId'), sample.get('packageVersion'),
                     sample.get('packageSha256'), sample.get('runtimeInstance'))
                    for sample in runtime_snapshots}
        if len(identity) != 1:
            raise RuntimeError(f'Runtime package identity changed during attempt: {identity}')
        package_id, version, digest, instance = next(iter(identity))
        if not package_id or not version or not digest or not instance:
            raise RuntimeError('Runtime snapshot omitted Core admission identity')
        self.runtime_package_identity = {'id': package_id, 'version': version,
                                         'artifactSha256': digest, 'instance': instance}

    def stop(self):
        first = self.request('stop')
        if not first.get('stopping'):
            raise DeviceTestError('initial stop did not start teardown')
        # The second response is delayed until product.stop() has completed;
        # this is the verdict that belongs in attempt cleanup evidence.
        verdict = self.request('stop')
        if verdict.get('alreadyStopped') is not True or verdict.get('resourcesClean') is not True:
            raise DeviceTestError('missing or unclean teardown verdict')
        return verdict


def run_attempt(binary, evidence, *, profile=PROFILE, retry_of=None, suite='native-hello',
                golden_path=None, update_golden_manifest=False):
    attempt_id = str(uuid.uuid4())
    path = evidence.resolve() / attempt_id
    path.mkdir(parents=True)
    report = {'attempt': attempt_id, 'retryOf': retry_of, 'backend': 'Host', 'testSuite': suite,
              'status': 'FAIL', 'physicalInputVerified': False, 'visualVerified': False,
              'evidenceType': 'Host',
              'limitations': 'Host and rendered-frame evidence do not prove Physical Acceptance.'}
    (path / 'attempt.json').write_text(json.dumps({**report, 'status': 'RUNNING'}, indent=2) + '\n')
    try:
        profile_bytes = profile.read_bytes()
        profile_data = json.loads(profile_bytes)
        report['profile'] = profile.name
        report['profileSha256'] = hashlib.sha256(profile_bytes).hexdigest()
        with binary.open('rb') as executable:
            report['binarySha256'] = hashlib.file_digest(executable, 'sha256').hexdigest()
        build = json.loads((binary.parent / 'product-build.json').read_text())
        if build['binarySha256'] != report['binarySha256']:
            raise ValueError('product build identity mismatch')
        report.update(commit=build['commit'], trackedChanges=build['trackedChanges'])
        storage = path / 'storage'
        with (path / 'stderr.log').open('wb') as stderr, (path / 'command.jsonl').open('wb') as commands, \
                (path / 'stdout.log').open('wb') as responses, (path / 'protocol.log').open('wb') as raw:
            subprocess.run([sys.executable, FIXTURE / 'prepare_case.py', ROOT, binary.resolve().parent / 'inputs', storage],
                           stdout=stderr, stderr=stderr, check=True, timeout=60)
            with subprocess.Popen([binary.resolve(), storage], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=stderr) as process:
                try:
                    client = HostClient(JsonLines(process, commands, responses), raw, request_seed=0,
                                        startup_log=path / 'stderr.log', evidence_path=path)
                    client.sleep = lambda seconds: client.request('input_tick', advance_ms=round(seconds * 1000))
                    client.current_suite = suite
                    result = client.attempt(profile_data, device_id=None, expected_image='espocket-host-product',
                                            attempt_id=attempt_id, suite=suite)
                    for key in ('identity', 'status', 'error', 'steps', 'snapshots', 'cleanup', 'startedAt', 'finishedAt'):
                        report[key] = result[key]
                    if getattr(client, 'runtime_package_identity', None):
                        report['runtimePackage'] = client.runtime_package_identity
                    if getattr(client, 'runtime_frame', None):
                        report['runtimeFrame'] = {key: value for key, value in client.runtime_frame.items()
                                                  if key not in ('bytes',)}
                        report['visualVerified'] = True
                    report['frames'] = client.frame_records
                    if report['frames']:
                        report['evidenceType'] = 'rendered-frame'
                finally:
                    try:
                        process.stdin.close()
                    except BrokenPipeError:
                        pass
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        report['cleanupTimeout'] = True
                        process.kill()
                        process.wait()
                    report['exitCode'] = process.returncode
                if process.returncode or report.get('cleanupTimeout'):
                    report['status'] = 'FAIL'
                    report['error'] = report.get('error') or f'Host exit {process.returncode}'
        if client.admission_diagnostic:
            report.update(admissionPhase='discovery', admissionDiagnostic=client.admission_diagnostic)
        with (path / 'stderr.log').open('rb') as log:
            for line in log:
                # Preserve the Owner diagnostic even if stop returned a generic error or a stale OK.
                if (b'Managed App stop failed:' in line or b'Circular Shell stop failed:' in line or
                        b'App stop failed: manifest=espocket.app.hello_runtime ' in line):
                    cleanup = report['cleanup']
                    cleanup.pop('stop', None)
                    detail = line.decode(errors='replace').strip()
                    cleanup['stopError'] = f"{cleanup.get('stopError', 'stop failed')}: {detail}"
                    if report.get('error') in (None, 'stop failed'):
                        report['error'] = cleanup['stopError']
                    report['status'] = 'FAIL'
                try:
                    client.check_log(line)
                except DeviceTestError as error:
                    report['status'] = 'FAIL'
                    report['error'] = report.get('error') or f'{type(error).__name__}: {error}'
    except (Exception, KeyboardInterrupt) as error:
        report.update(status='FAIL', error=report.get('error') or f'{type(error).__name__}: {error}')
    if report.get('snapshots'):
        (path / 'snapshot.initial.json').write_text(json.dumps(report['snapshots'][0]) + '\n')
    if final := report.get('cleanup', {}).get('finalSnapshot'):
        (path / 'snapshot.final.json').write_text(json.dumps(final) + '\n')
    (path / 'attempt.json').write_text(json.dumps({**report, 'status': report['status']}, indent=2, default=str) + '\n')
    (path / 'report.json').write_text(json.dumps(report, indent=2, default=str) + '\n')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary', type=Path, default=ROOT / 'build/native/espocket_sim')
    parser.add_argument('--evidence', type=Path, default=ROOT / 'build/native-evidence')
    parser.add_argument('--profile', type=Path, default=PROFILE)
    parser.add_argument('--suite', choices=('native-hello', 'runtime-hello'), default='native-hello')
    parser.add_argument('--golden', type=Path, default=GOLDEN)
    parser.add_argument('--update-golden', action='store_true',
                        help='replace the golden manifest from this successful run')
    args = parser.parse_args()
    run_args = {key: value for key, value in vars(args).items()
                if key not in ('golden', 'update_golden')}
    result = run_attempt(**run_args)
    golden_error = _apply_golden(result, args.golden, args.update_golden)
    if golden_error:
        result['status'] = 'FAIL'
        result['error'] = golden_error
    if result['status'] != 'PASS':
        attempt_path = args.evidence / result['attempt']
        for report_name in ('attempt.json', 'report.json'):
            (attempt_path / report_name).write_text(json.dumps(result, indent=2, default=str) + '\n')
    print(result['attempt'], result['status'], result.get('error') or '')
    sys.exit(result['status'] != 'PASS')
