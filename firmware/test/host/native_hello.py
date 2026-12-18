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
from firmware.test.shared.native_hello import HOME, run_runtime_hello

ROOT = Path(__file__).resolve().parents[3]
FIXTURE = ROOT / 'firmware/test/host/fixtures/real_product_assembly_failure'
PROFILE = ROOT / 'firmware/test/device/profiles/circular-466.json'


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
    def __init__(self, *args, startup_log=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.startup_log = startup_log
        self.admission_diagnostic = None
        self.runtime_frame = None
        self._runtime_frame_captured = False

    def _capture_runtime_frame(self, state):
        meta = self.request('screenshot').get('screenshot')
        if not isinstance(meta, dict) or meta.get('format') != 'rgb565le':
            raise DeviceTestError('invalid Runtime screenshot metadata')
        width, height, size, capture_id = (meta.get(key) for key in ('width', 'height', 'size', 'capture_id'))
        if any(type(value) is not int for value in (width, height, size, capture_id)) or \
                not 0 < width <= 1024 or not 0 < height <= 1024 or size != width * height * 2 or capture_id <= 0:
            raise DeviceTestError('invalid Runtime screenshot dimensions or identity')
        raw = bytearray()
        while len(raw) < size:
            offset = len(raw)
            length = min(512, size - offset)
            reply = self.request('screenshot.read', capture_id=capture_id, offset=offset, length=length)
            if reply.get('capture_id') != capture_id or reply.get('offset') != offset:
                raise DeviceTestError('Runtime screenshot chunk identity mismatch')
            try:
                chunk = bytes.fromhex(reply['pixel_hex'])
            except (KeyError, TypeError, ValueError) as error:
                raise DeviceTestError('invalid Runtime screenshot pixels') from error
            if len(chunk) != length:
                raise DeviceTestError('truncated Runtime screenshot chunk')
            raw.extend(chunk)
        digest = hashlib.sha256(raw).hexdigest()
        if digest != meta.get('sha256'):
            raise DeviceTestError('Runtime screenshot digest mismatch')
        self.runtime_frame = {'captureId': capture_id, 'width': width, 'height': height,
                              'sha256': digest, 'format': meta['format'], 'bytes': bytes(raw),
                              'packageId': state.get('packageId'), 'packageVersion': state.get('packageVersion'),
                              'packageSha256': state.get('packageSha256'), 'runtimeInstance': state.get('runtimeInstance')}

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


def run_attempt(binary, evidence, *, profile=PROFILE, retry_of=None, suite='native-hello'):
    attempt_id = str(uuid.uuid4())
    path = evidence.resolve() / attempt_id
    path.mkdir(parents=True)
    report = {'attempt': attempt_id, 'retryOf': retry_of, 'backend': 'Host', 'testSuite': suite,
              'status': 'FAIL', 'physicalInputVerified': False, 'visualVerified': False,
              'evidenceType': 'rendered-frame' if suite == 'runtime-hello' else 'Host',
              'limitations': 'Rendered RGB565 frame is Host evidence; no physical acceptance.' if suite == 'runtime-hello' else 'Owner snapshots only; no rendered frame or physical acceptance.'}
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
                                        startup_log=path / 'stderr.log')
                    client.sleep = lambda seconds: client.request('input_tick', advance_ms=round(seconds * 1000))
                    result = client.attempt(profile_data, device_id=None, expected_image='espocket-host-product',
                                            attempt_id=attempt_id, suite=suite)
                    for key in ('identity', 'status', 'error', 'steps', 'snapshots', 'cleanup', 'startedAt', 'finishedAt'):
                        report[key] = result[key]
                    if getattr(client, 'runtime_package_identity', None):
                        report['runtimePackage'] = client.runtime_package_identity
                    if getattr(client, 'runtime_frame', None):
                        frame = {key: value for key, value in client.runtime_frame.items() if key != 'bytes'}
                        frame_path = path / 'runtime.rgb565'
                        frame_path.write_bytes(client.runtime_frame['bytes'])
                        frame['path'] = frame_path.name
                        report['runtimeFrame'] = frame
                        report['visualVerified'] = True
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
    (path / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary', type=Path, default=ROOT / 'build/native/espocket_sim')
    parser.add_argument('--evidence', type=Path, default=ROOT / 'build/native-evidence')
    parser.add_argument('--profile', type=Path, default=PROFILE)
    parser.add_argument('--suite', choices=('native-hello', 'runtime-hello'), default='native-hello')
    result = run_attempt(**vars(parser.parse_args()))
    print(result['attempt'], result['status'], result.get('error') or '')
    sys.exit(result['status'] != 'PASS')
