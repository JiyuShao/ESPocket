"""Eight actual Core init allocation boundaries, with real owners.

The test-only global allocator identifies the nested RuntimeFunctionBridge
make_shared by the allocator stack and real System::init caller. Complete Core,
GUI Runtime, Scheduler, Runtime/QuickJS and crypto translation units are built.
Each boundary runs in its own process; this is not physical/ticket acceptance.
"""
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
FIXTURE = ROOT/'firmware/test/host/fixtures/real_core_init_allocation'
REFERENCE = ROOT/'firmware/test/host/fixtures/real_owner_lifecycle'
sys.path.insert(0, str(REFERENCE))
sys.path.insert(0, str(ROOT/'scripts/firmware'))
import input_preparation
from prepare_patched_component import prepare, inventory
import prepare_host_crypto_dependencies as crypto_dependencies


class RealCoreInitAllocationTest(unittest.TestCase):
    def test_runtime_function_bridge_allocation_cleanup(self):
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
        attempt = Path(tempfile.mkdtemp(prefix='espocket-real-core-init-allocation-'))
        print('Real Core init allocation evidence: '+str(attempt), flush=True)
        frozen = attempt/'fixture';shutil.copytree(FIXTURE,frozen)
        reference = attempt/'reference';shutil.copytree(REFERENCE,reference)
        shutil.copy2(__file__,attempt/'driver.py')
        # The shipped hardware mock is the sole GUI boundary. Add observations
        # there; actual GUI Runtime/FunctionGuard/Scheduler sources remain intact.
        mock = (reference/'mock_backend.hpp').read_text()
        needle='public:\n    struct AppliedImageState'
        self.assertEqual(mock.count(needle),1)
        mock = mock.replace(needle,'public:\n    ~MockBackend() override { allocation_backend_destroyed(); }\n    std::optional<ThreadGuard> get_thread_guard() const override { return allocation_thread_guard(); }\n    struct AppliedImageState')
        (frozen/'mock_backend.hpp').write_text(mock)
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
        init_source=inputs/'brookesia_system_core/src/system/lifecycle.cpp'
        text=init_source.read_text()
        expressions={
            'task_scheduler':'impl_->task_scheduler_ = std::make_shared<lib_utils::TaskScheduler>();',
            'gui_runtime':'impl_->gui_runtime_ = std::make_unique<gui::Runtime>(',
            'host_bridge':'impl_->host_bridge_ = std::make_shared<SystemHostBridge>(',
            'function_bridge':'std::make_shared<runtime::RuntimeFunctionBridge>(),',
            'runtime':'impl_->runtime_ = std::make_unique<runtime::Runtime>(impl_->host_bridge_);',
            'system_service':'impl_->system_service_ = std::make_shared<SystemService>(*this);',
            'gui_service':'impl_->gui_service_ = std::make_shared<GuiService>(*this);',
            'timer_service':'impl_->timer_service_ = std::make_shared<TimerService>(*this);',
        }
        source_sites=[]
        for name,expression in expressions.items():
            self.assertEqual(text.count(expression),1)
            source_sites.append({'name':name,'expression':expression,'line':text[:text.index(expression)].count('\n')+1})
        records=[]
        environment={'PATH':os.environ.get('PATH','/usr/bin:/bin'),'HOME':os.environ['HOME'],
                     'TMPDIR':tempfile.gettempdir(),'LC_ALL':'C','CMAKE_BUILD_PARALLEL_LEVEL':'1'}
        if 'CXX' in os.environ:
            environment['CXX']=os.environ['CXX']
        report={'source_sites':source_sites,'complete_init_sha256':input_preparation.sha256(init_source),'commands':records,'fixture':inventory(frozen),'reference':inventory(reference),
                'raw':inventory(raw),'patches':inventory(patches),'prepared':inventory(inputs),
                'crypto':inventory(crypto),'source_lock_sha256':input_preparation.sha256(reference/'inputs.lock.json'),
                'limitations':['Eight actual Core allocation boundaries, not physical or whole-ticket acceptance.',
                               'Hardware mock and host POSIX transport; actual Core FunctionGuard/Scheduler/GUI Runtime, no physical acceptance.',
                               'No same-object retry, callback/GUI contention, production build, devices or ticket closure.']}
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
                            'elapsed_seconds':round(time.monotonic()-started,3),'log':str(log),
                            'log_sha256':input_preparation.sha256(log)})
            save()
            self.assertEqual(code,0,f'exit {code}; retained {attempt}\n{log.read_text()[-12000:]}')
            return log.read_text()
        save()
        run(['cmake','-S',frozen,'-B',attempt/'build',f'-DREFERENCE_FIXTURE={reference}',
             f'-DINPUT_ROOT={inputs}',f'-DCRYPTO_ROOT={crypto}',
             '-DCMAKE_BUILD_TYPE=Debug','-DCMAKE_CXX_FLAGS_DEBUG=-O0 -g0',
             '-DCMAKE_C_FLAGS_DEBUG=-O0 -g0',f'-DCMAKE_C_FLAGS=-I{overlay.parent}'],60)
        run(['cmake','--build',attempt/'build','--target','native_proof','-j1'],900)
        binary=attempt/'build/native_proof'
        report['binary_sha256']=input_preparation.sha256(binary)
        report['production_translation_units']=json.loads((attempt/'build/compile_commands.json').read_text());save()
        modes=('positive','bad_alloc','bad_alloc_task_scheduler','bad_alloc_gui_runtime',
               'bad_alloc_host_bridge','bad_alloc_runtime','bad_alloc_system_service',
               'bad_alloc_gui_service','bad_alloc_timer_service')
        for mode in modes:
            case=attempt/mode;case.mkdir()
            output=run([binary,case,mode],30)
            self.assertIn('SITE exact allocation=',output)
            self.assertIn('live_owner=1',output)
            if mode in ('positive','bad_alloc'):
                self.assertIn('TARGET actual RuntimeFunctionBridge make_shared allocation; GUI acquired; real scheduler running',output)
            self.assertIn('PASS real Core init allocation mode='+mode,output)
            if mode.startswith('bad_alloc'):
                self.assertIn('OBSERVE bad_alloc propagated after actual FunctionGuard cleanup',output)
                selected='function_bridge' if mode=='bad_alloc' else mode.removeprefix('bad_alloc_')
                self.assertIn('RESOURCE allocation='+selected+' hits=1 allocated=0 freed=0 live_owner=1',output)
        self.assertEqual(inventory(inputs),report['prepared'])
        input_preparation.verify_inputs(ROOT)
        verify_extra()
        crypto_dependencies.verify_prepared(ROOT)
        report['modes']=modes
        report['result']='PASS real Core eight-boundary init allocation matrix';save()
