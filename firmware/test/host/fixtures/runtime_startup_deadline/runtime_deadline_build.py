"""Complete real engine fixture; optional verified read-only native-library reuse."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import resource
import subprocess
import sys
import time


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Build:
    def __init__(self, root, output):
        self.root, self.output = root, output
        self.fixture = root / 'firmware/test/host/fixtures/runtime_startup_deadline'
        self.records = []
        self.output.mkdir(parents=True, exist_ok=True)
        sys.path.insert(0, str(root / 'scripts/firmware'))
        from prepare_patched_component import prepare, inventory
        self.inventory = inventory
        reuse = os.environ.get('ESPOCKET_RUNTIME_DEADLINE_REUSE')
        self.reuse = json.loads(Path(reuse).read_text()) if reuse else None
        source = Path(self.reuse['raw_runtime']) if self.reuse else root / 'firmware/managed_components/espressif__brookesia_runtime_js'
        self.runtime = prepare(source,
                               root / 'firmware/patches/espressif__brookesia_runtime_js/0.8.3/manifest.json',
                               output / 'runtime')
        if self.reuse:
            for item in self.reuse['components']:
                digest = hashlib.sha256(json.dumps(inventory(Path(item['reused_path'])), sort_keys=True).encode()).hexdigest()
                if digest != item['inventory_sha256']:
                    raise AssertionError(f'Component input changed: {item["component"]}')
            for item in self.reuse['critical_readonly_references']:
                if sha(item['path']) != item['sha256']:
                    raise AssertionError(f'Native link input changed: {item["path"]}')
            (output / 'reuse-verified.json').write_text(json.dumps(self.reuse, indent=2) + '\n')
            self.commands = self.reuse['commands']
            # A Core maintenance delta must be prepared and its complete changed
            # production TU rebuilt. The old archive supplies only unchanged TUs.
            self.core = prepare(Path(self.reuse['raw_core']),
                                root / 'firmware/patches/espressif__brookesia_system_core/0.8.4/manifest.json',
                                output / 'core')
            self.run(self.rewrite(self.commands['compile'], 'main'), output, 90)
            self.run(self.rewrite(self.commands['compile_core'], 'core'),
                     Path(self.commands['compile_core_cwd']), 90)
        else:
            self.prepare_full(prepare)

    def run(self, argv, cwd, timeout):
        name = f'{len(self.records):03d}'
        start = time.monotonic()
        with (self.output / (name + '.stdout')).open('wb') as out, (self.output / (name + '.stderr')).open('wb') as err:
            process = subprocess.Popen([str(a) for a in argv], cwd=cwd, stdout=out, stderr=err,
                                       start_new_session=True)
            try:
                raw = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
                raw = 124
        record = dict(driver_pid=os.getpid(), child_pid=process.pid, driver_maxrss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, child_maxrss_cumulative=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss, argv=[str(a) for a in argv], cwd=str(cwd), raw=raw, waited=True,
                      elapsed_seconds=time.monotonic()-start,
                      stdout=name+'.stdout', stderr=name+'.stderr',
                      stdout_sha256=sha(self.output/(name+'.stdout')),
                      stderr_sha256=sha(self.output/(name+'.stderr')))
        self.records.append(record)
        (self.output/'commands.json').write_text(json.dumps(self.records, indent=2)+'\n')
        stdout=(self.output/(name+'.stdout')).read_text()
        stderr=(self.output/(name+'.stderr')).read_text()
        if raw:
            raise AssertionError(f'Command failed raw={raw}: {argv}\n{stdout[-2000:]}\n{stderr[-6000:]}')
        return stdout

    def rewrite(self, argv, kind, budget=100):
        command = list(argv)
        for flag, value in (('-MF',self.output/(kind+'.d')),('-c',self.core/'src/runtime/runtime.cpp' if kind=='core' else self.fixture/(kind+'.cpp')),('-o',self.output/(kind+'.o'))):
            if flag in command:
                command[command.index(flag)+1]=str(value)
            else:
                command.extend([flag,str(value)])
        if kind=='core' and '-MMD' not in command:
            command.append('-MMD')
        # Replace only Runtime paths, all other complete production inputs remain
        # the exact verified ones used to compile the reused static libraries.
        old = next(c for c in self.reuse['components'] if c['component']=='brookesia_runtime_js')['reused_path']
        command=[a.replace(old,str(self.runtime)) for a in command]
        old_core = next(c for c in self.reuse['components'] if c['component']=='brookesia_system_core')['reused_path']
        command=[a.replace(old_core,str(self.core)) for a in command]
        if kind=='adapter':
            command.append(f'-DCONFIG_BROOKESIA_RUNTIME_JS_STARTUP_TIMEOUT_MS={budget}')
        return command

    def binary(self, budget):
        binary=self.output/f'proof-{budget}'
        if self.reuse:
            self.run(self.rewrite(self.commands['compile_adapter'],'adapter',budget),self.output,90)
            argv=list(self.commands['link'])
            argv[argv.index('-o')+1]=str(binary)
            objects=[i for i,a in enumerate(argv) if a.endswith('.o')]
            argv[objects[0]]=str(self.output/'main.o');argv[objects[1]]=str(self.output/'adapter.o')
            argv.insert(argv.index('libsystem_core.a'),str(self.output/'core.o'))
            self.run(argv,Path(self.commands['link_cwd']),60)
        else:
            self.run(['cmake','-S',self.fixture,'-B',self.output/'build',
                      f'-DINPUT_ROOT={self.output/"inputs"}',f'-DCRYPTO_ROOT={self.crypto}',
                      f'-DOWNER_FIXTURE={self.root/"firmware/test/host/fixtures/real_owner_lifecycle"}',
                      f'-DSTARTUP_TIMEOUT_MS={budget}','-DCMAKE_BUILD_TYPE=Debug',
                      f'-DCMAKE_C_FLAGS=-I{self.output/"build/crypto-overlay"}'],self.output,60)
            # Older Make versions compare mtimes only to the second. A quick
            # budget change can otherwise leave main/adapter at the old value
            # even though CMake has updated flags.make. Rebuild only this target;
            # the complete production dependency libraries remain reusable.
            for path in (self.output/'build/CMakeFiles/native_proof.dir').rglob('*'):
                if path.suffix in ('.o', '.obj'):
                    path.unlink()
            (self.output/'build/native_proof').unlink(missing_ok=True)
            self.run(['cmake','--build',self.output/'build','--target','native_proof','-j1'],self.output,900)
            shutil.copy(self.output/'build/native_proof',binary)
        return binary

    def prepare_full(self, prepare):
        sys.path.insert(0,str(self.root/'firmware/test/host/fixtures/real_owner_lifecycle'))
        import input_preparation
        import prepare_host_crypto_dependencies
        components=input_preparation.verify_inputs(self.root)
        self.crypto=prepare_host_crypto_dependencies.verify_prepared(self.root)/'mbedtls'
        lock=json.loads((self.root/'firmware/test/host/fixtures/real_owner_lifecycle/inputs.lock.json').read_text())
        for component in sorted(components.iterdir()):
            if component.name not in lock['components']:continue
            target=self.output/'inputs'/component.name.removeprefix('espressif__')
            manifests=sorted((self.root/'firmware/patches'/component.name).glob('*/manifest.json'))
            if manifests:prepare(component,manifests[0],target)
            else:shutil.copytree(component,target)
        overlay=self.output/'build/crypto-overlay/mbedtls';overlay.mkdir(parents=True)
        (overlay.parent/'sdkconfig.h').write_text('#pragma once\n')
        for header in sorted((self.crypto/'tf-psa-crypto/drivers/builtin/include/mbedtls/private').glob('*.h')):
            (overlay/header.name).symlink_to(header)
