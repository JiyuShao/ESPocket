"""Real Core/Runtime/QuickJS/GUI component lifecycle; no hardware acceptance.

Builds complete production translation units and the shipped IBackend mock.
File transport/bootstrap are explicit fixture boundaries, not install/admission.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[3]
FIXTURE = ROOT / 'firmware/test/host/fixtures/real_owner_lifecycle'
sys.path.insert(0, str(FIXTURE))
sys.path.insert(0, str(ROOT / 'scripts/firmware'))
import input_preparation
from prepare_patched_component import prepare
import prepare_host_crypto_dependencies as crypto_dependencies


class RealOwnerLifecycleTest(unittest.TestCase):
    def test_real_core_runtime_js_gui_lifecycle(self):
        components = input_preparation.verify_inputs(ROOT)
        crypto = crypto_dependencies.verify_prepared(ROOT) / 'mbedtls'
        for tool in ('cmake', os.environ.get('CXX', 'clang++')):
            self.assertIsNotNone(shutil.which(tool), f'{tool} required; see firmware/README.md')
        # Every attempt is separate and retained, including failures. No writes to
        # managed_components, dependency installation, skip or network in checks.
        attempt = Path(tempfile.mkdtemp(prefix='espocket-real-owner-lifecycle-'))
        print(f'Real owner lifecycle evidence: {attempt}', flush=True)
        frozen_fixture = attempt / 'fixture'
        shutil.copytree(FIXTURE, frozen_fixture)
        shutil.copyfile(__file__, attempt / 'driver.py')
        inputs = attempt / 'inputs'
        records = []
        env = dict(os.environ, CMAKE_BUILD_PARALLEL_LEVEL='1')

        def run(argv, timeout):
            log = attempt / f'{len(records):02d}.log'
            start = time.monotonic()
            with log.open('wb') as output:
                process = subprocess.Popen([str(x) for x in argv], cwd=attempt, env=env,
                                           stdout=output, stderr=subprocess.STDOUT,
                                           start_new_session=True)
                try:
                    code = process.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
                    code = 124
            records.append({'argv': [str(x) for x in argv], 'cwd': str(attempt),
                            'exit_code': code, 'timeout_seconds': timeout,
                            'elapsed_seconds': time.monotonic() - start,
                            'environment': {k: env.get(k) for k in ('CC', 'CXX', 'PATH', 'CMAKE_BUILD_PARALLEL_LEVEL')},
                            'log': log.name, 'log_sha256': input_preparation.sha256(log)})
            (attempt / 'commands.json').write_text(json.dumps(records, indent=2) + '\n')
            self.assertEqual(code, 0, f'{argv}: exit {code}; evidence {attempt}\n{log.read_text()[-12000:]}')
            return log.read_text()

        for component in sorted(components.iterdir()):
            if component.name not in json.loads((FIXTURE / 'inputs.lock.json').read_text())['components']:
                continue
            suffix = component.name.removeprefix('espressif__')
            manifests = sorted((ROOT / 'firmware/patches' / component.name).glob('*/manifest.json'))
            if manifests:
                prepare(component, manifests[0], inputs / suffix)
            else:
                shutil.copytree(component, inputs / suffix)
        overlay = attempt / 'build/crypto-overlay/mbedtls'
        overlay.mkdir(parents=True)
        # ESP hardware DS peripheral absent; retain all native crypto algorithms.
        (overlay.parent / 'sdkconfig.h').write_text('#pragma once\n')
        for header in sorted((crypto / 'tf-psa-crypto/drivers/builtin/include/mbedtls/private').glob('*.h')):
            (overlay / header.name).symlink_to(header)
        run(['cmake', '-S', frozen_fixture, '-B', attempt / 'build',
             f'-DINPUT_ROOT={inputs}', f'-DCRYPTO_ROOT={crypto}',
             '-DCMAKE_BUILD_TYPE=Debug', f'-DCMAKE_C_FLAGS=-I{overlay.parent}'], 60)
        run(['cmake', '--build', attempt / 'build', '--target', 'native_proof', '-j1'], 900)
        output = run([attempt / 'build/native_proof', attempt], 30)
        self.assertIn('PASS actual Core lifecycle', output)
        self.assertIn('PASS stale callbacks isolated', output)
        input_preparation.verify_inputs(ROOT)
        (attempt / 'result.json').write_text(json.dumps({
            'passed': True, 'source_lock_sha256': input_preparation.sha256(FIXTURE / 'inputs.lock.json'),
            'production_translation_units': json.loads((attempt / 'build/compile_commands.json').read_text()),
            'limitations': ['Host file provider/bootstrap; no package install/admission or hardware acceptance',
                            'Shipped MockBackend; no LVGL/ESP/physical timing conclusion'],
        }, indent=2) + '\n')
