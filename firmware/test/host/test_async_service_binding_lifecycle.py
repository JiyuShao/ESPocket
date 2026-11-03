"""Real HostBridge asynchronous acquisition, ownership and serial provider cleanup."""
import json
import os
import resource
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[3]
FIXTURE = ROOT/'firmware/test/host/fixtures/async_service_binding_lifecycle'
REFERENCE = ROOT/'firmware/test/host/fixtures/real_owner_lifecycle'
sys.path.insert(0, str(REFERENCE))
sys.path.insert(0, str(ROOT/'scripts/firmware'))
import input_preparation
from prepare_patched_component import prepare, inventory
import prepare_host_crypto_dependencies as crypto_dependencies


class AsyncServiceBindingLifecycleTest(unittest.TestCase):
    def test_real_bridge_and_provider_lifecycle(self):
        components = input_preparation.verify_inputs(ROOT)
        extra = json.loads((FIXTURE/'inputs.lock.json').read_text())
        self.assertEqual(extra['reference_lock_sha256'],input_preparation.sha256(REFERENCE/'inputs.lock.json'))
        def verify_extra():
            for name,identity in extra['components'].items():
                source=components/name
                self.assertFalse(source.is_symlink())
                self.assertEqual(input_preparation.sha256(source/'CHECKSUMS.json'),identity['checksums_sha256'])
                self.assertEqual((source/'.component_hash').read_text().strip(),identity['component_hash'])
                expected={item['path']:item['hash'] for item in json.loads((source/'CHECKSUMS.json').read_text())['files']}
                expected.update({'CHECKSUMS.json':identity['checksums_sha256'],'.component_hash':input_preparation.sha256(source/'.component_hash')})
                self.assertEqual(inventory(source),expected)
        verify_extra()
        crypto_source = crypto_dependencies.verify_prepared(ROOT)/'mbedtls'
        attempt = Path(tempfile.mkdtemp(prefix='espocket-async-service-binding-'))
        print('Async service binding evidence: '+str(attempt), flush=True)
        frozen = attempt/'fixture';shutil.copytree(FIXTURE,frozen)
        reference = attempt/'reference';shutil.copytree(REFERENCE,reference)
        shutil.copy2(__file__,attempt/'driver.py')
        inputs=attempt/'inputs';raw=attempt/'raw';patches=attempt/'patches'
        lock=json.loads((reference/'inputs.lock.json').read_text())
        lock['components'].update(extra['components'])
        for name in sorted(lock['components']):
            component=components/name;suffix=name.removeprefix('espressif__')
            shutil.copytree(component,raw/suffix)
            manifests=sorted((ROOT/'firmware/patches'/name).glob('*/manifest.json'))
            if manifests:
                self.assertEqual(len(manifests),1)
                manifest=manifests[0];shutil.copytree(manifest.parent,patches/suffix)
                prepared=prepare(raw/suffix,patches/suffix/'manifest.json',inputs/suffix)
                expected=json.loads(manifest.read_text()).get('patched_files')
                if expected is not None:
                    self.assertEqual(inventory(prepared),expected)
            else:
                shutil.copytree(raw/suffix,inputs/suffix)
        crypto=attempt/'crypto';shutil.copytree(crypto_source,crypto)
        crypto_lock=crypto_dependencies.load_lock(ROOT)
        crypto_dependencies.verify_files(crypto,crypto_lock['crypto']['files'])
        shutil.copy2(ROOT/crypto_dependencies.LOCK,attempt/'crypto-input.lock.json')
        shutil.copy2(ROOT/'scripts/firmware/prepare_patched_component.py',attempt/'prepare_source.py')
        overlay=attempt/'build/crypto-overlay/mbedtls';overlay.mkdir(parents=True)
        (overlay.parent/'sdkconfig.h').write_text('#pragma once\n')
        for header in sorted((crypto/'tf-psa-crypto/drivers/builtin/include/mbedtls/private').glob('*.h')):
            (overlay/header.name).symlink_to(header)
        records=[]
        environment={'PATH':os.environ.get('PATH','/usr/bin:/bin'),'HOME':os.environ['HOME'],
                     'TMPDIR':tempfile.gettempdir(),'LC_ALL':'C','CMAKE_BUILD_PARALLEL_LEVEL':'1'}
        if 'CXX' in os.environ:
            environment['CXX']=os.environ['CXX']
        report={'commands':records,'fixture':inventory(frozen),'reference':inventory(reference),
                'raw':inventory(raw),'patches':inventory(patches),'prepared':inventory(inputs),
                'crypto':inventory(crypto),'source_lock_sha256':input_preparation.sha256(reference/'inputs.lock.json'),
                'limitations':['Host HAL fixture; controlled 500ms on whole provider method entry, no measured production delay.',
                               'Full native QuickJS Promise and real System Owner poll execute; HAL audio/network and POSIX Storage are boundaries.',
                               'Provider stop is void/noexcept RAII: slow stop is tested, throwing stop is outside the existing supported contract.',
                               'No provider-to-Owner posts or timeout posts exist: failed/stopped Owner scheduling preserves pending cleanup ownership.',
                               'No physical PWR/QS latency or whole-ticket acceptance.']}
        def save():
            (attempt/'report.json').write_text(json.dumps(report,indent=2)+'\n')
        def run(argv,timeout):
            argv=list(map(str,argv));log=attempt/f'{len(records):02d}.log'
            started=time.monotonic()
            with log.open('wb') as stream:
                child=subprocess.Popen(argv,cwd=attempt,env=environment,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
                timed_out=False
                try:code=child.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    timed_out=True;os.killpg(child.pid,signal.SIGKILL);code=child.wait()
            records.append({'argv':argv,'cwd':str(attempt),'environment':environment,'exit_code':code,
                            'timeout_seconds':timeout,'timed_out':timed_out,'reaped':True,
                            'elapsed_seconds':round(time.monotonic()-started,3),
                            'children_peak_rss_bytes':resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss*(1 if sys.platform=='darwin' else 1024),
                            'log':str(log),
                            'log_sha256':input_preparation.sha256(log)})
            save()
            self.assertEqual(code,0,f'exit {code}; retained {attempt}\n{log.read_text()[-12000:]}')
            return log.read_text()
        save()
        run(['cmake','-S',frozen,'-B',attempt/'build',f'-DREFERENCE_FIXTURE={reference}',
             f'-DINPUT_ROOT={inputs}',f'-DCRYPTO_ROOT={crypto}',
             '-DCMAKE_BUILD_TYPE=Debug','-DCMAKE_CXX_FLAGS_DEBUG=-O0 -g0',
             '-DCMAKE_C_FLAGS_DEBUG=-O0 -g0',f'-DCMAKE_C_FLAGS=-I{overlay.parent}'],60)
        compiler=next(line.split('=',1)[1] for line in (attempt/'build/CMakeCache.txt').read_text().splitlines() if line.startswith('CMAKE_CXX_COMPILER:FILEPATH='))
        run([compiler,'--version'],30)
        commands=json.loads((attempt/'build/compile_commands.json').read_text())
        import shlex
        entry=next(item for item in commands if item['file']==str(frozen/'lifecycle.cpp'))
        syntax=shlex.split(entry['command']);syntax=syntax[:syntax.index('-o')]+['-fsyntax-only',entry['file']]
        run(syntax,60)
        run(['cmake','--build',attempt/'build','--target','native_proof','-j1'],900)
        binary=attempt/'build/native_proof'
        report['binary_sha256']=input_preparation.sha256(binary)
        report['production_translation_units']=json.loads((attempt/'build/compile_commands.json').read_text());save()
        output=run([binary,attempt],60)
        for marker in ('PASS lifecycle revoke reuse timeout dependencies shared-ref bounded-deinit',
                       'PASS real provider Device', 'PASS real provider AgentManager',
                       'PASS real provider AudioPlayback', 'PASS real partial success HAL.open failure', 'PASS real System Owner poll QuickJS Promise', 'PASS actual System deinit late lane cleanup', 'PASS async service binding lifecycle native'):
            self.assertIn(marker,output)
        for directory,key in [(inputs,'prepared'),(raw,'raw'),(patches,'patches'),
                              (frozen,'fixture'),(reference,'reference'),(crypto,'crypto')]:
            self.assertEqual(inventory(directory),report[key],key+' changed during native proof')
        crypto_dependencies.verify_files(crypto,crypto_lock['crypto']['files'])
        report['inputs_after_verified']=True
        input_preparation.verify_inputs(ROOT)
        verify_extra()
        crypto_dependencies.verify_prepared(ROOT)
        report['result']='PASS async service binding lifecycle native';save()
