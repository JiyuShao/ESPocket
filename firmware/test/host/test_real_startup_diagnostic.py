"""Bounded real Core -> app_main -> verbatim fatal display methods proof.

Product assembly, Display transport/source and LVGL are controlled boundaries.
This is not complete product System assembly, LCD, reset, timing or ticket acceptance.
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
FIXTURE = ROOT/'firmware/test/host/fixtures/real_startup_diagnostic'
REFERENCE = ROOT/'firmware/test/host/fixtures/real_owner_lifecycle'
ALLOCATION = ROOT/'firmware/test/host/fixtures/real_core_init_allocation'
sys.path.insert(0, str(REFERENCE))
sys.path.insert(0, str(ROOT/'scripts/firmware'))
import input_preparation
from prepare_patched_component import prepare, inventory
import prepare_host_crypto_dependencies as crypto_dependencies


def body(text, signature):
    """Extract balanced complete body, retaining exact source bytes including signature."""
    start = text.index(signature)
    opening = text.index('{', start)
    depth = 0
    for end in range(opening, len(text)):
        depth += (text[end] == '{') - (text[end] == '}')
        if depth == 0:
            return text[start:end+1]
    raise ValueError('Unbalanced source body')


class RealStartupDiagnosticTest(unittest.TestCase):
    def test_real_core_error_to_fatal_diagnostic(self):
        components = input_preparation.verify_inputs(ROOT)
        lock = json.loads((REFERENCE/'inputs.lock.json').read_text())
        lock['components'].update(json.loads((ALLOCATION/'inputs.lock.json').read_text())['components'])
        crypto_source = crypto_dependencies.verify_prepared(ROOT)/'mbedtls'
        attempt = Path(tempfile.mkdtemp(prefix='espocket-real-startup-diagnostic-'))
        print('Real startup diagnostic evidence: '+str(attempt), flush=True)
        records = []
        limits = ['Controlled product assembly adapter, not full Product System::init.',
                  'Exact partial fatal-init guard; full report/start_display/stop_display and app_main bodies.',
                  'Display service/binding/source and LVGL controlled; no actual LCD, reset or 250ms proof.',
                  'Actual Core/GUI/Runtime/Scheduler/FunctionGuard and crypto TUs; no App resumed.',
                  'New native process models explicit restart only; physical acceptance remains open.',
                  'Cloud CI user_disabled; ci_passed=false; device UNKNOWN untouched.']
        environment = {'PATH':os.environ.get('PATH','/usr/bin:/bin'), 'HOME':os.environ['HOME'],
                       'TMPDIR':tempfile.gettempdir(), 'LC_ALL':'C', 'CMAKE_BUILD_PARALLEL_LEVEL':'1'}
        if 'CXX' in os.environ:
            environment['CXX'] = os.environ['CXX']
        report = {'commands':records, 'environment':environment, 'limits':limits, 'ci_passed':False,
                  'cloud_ci':'user_disabled', 'result':'incomplete', 'attempt':str(attempt)}
        def save():
            (attempt/'report.json').write_text(json.dumps(report, indent=2)+'\n')
        def snapshot_identity(directory):
            result={}
            for path in sorted(directory.rglob('*')):
                if path.is_file() or path.is_symlink():
                    stat=path.lstat()
                    result[path.relative_to(directory).as_posix()]={'mode':oct(stat.st_mode & 0o7777),
                        'size':stat.st_size, 'link':os.readlink(path) if path.is_symlink() else None,
                        'sha256':None if path.is_symlink() else input_preparation.sha256(path)}
            return result
        def guard():
            free = shutil.disk_usage(attempt).free//1048576
            size = sum(p.lstat().st_size for p in attempt.rglob('*') if p.is_file() and not p.is_symlink())//1048576
            report.setdefault('resources', []).append({'disk_free_mb':free, 'attempt_mb':size,
                'workers':1, 'cpu':1, 'memory_mb':768, 'newdisk_mb':2048})
            save()
            self.assertGreaterEqual(free, 768, 'Stop before new allocation; request parent capacity recovery')
            self.assertLess(size, 2048)
        def run(argv, timeout):
            guard()
            argv = list(map(str, argv)); log = attempt/f'{len(records):02d}.log'
            started = time.monotonic()
            with log.open('wb') as stream:
                child = subprocess.Popen(argv, cwd=attempt, env=environment, stdout=stream,
                                         stderr=subprocess.STDOUT, start_new_session=True)
                timed_out = False
                peak_rss_kb=0
                while child.poll() is None:
                    snapshot=subprocess.check_output(['/bin/ps','-axo','pid=,ppid=,rss='],text=True)
                    processes=[tuple(map(int,line.split())) for line in snapshot.splitlines() if line.strip()]
                    descendants={child.pid}
                    for _ in range(20):
                        updated=descendants | {pid for pid,ppid,rss in processes if ppid in descendants}
                        if updated==descendants:break
                        descendants=updated
                    rss=sum(rss for pid,ppid,rss in processes if pid in descendants)
                    peak_rss_kb=max(peak_rss_kb,rss)
                    if rss>768*1024 or time.monotonic()-started>timeout:
                        timed_out=True;os.killpg(child.pid,signal.SIGKILL);break
                    time.sleep(0.2)
                code=child.wait()
            records.append({'argv':argv, 'cwd':str(attempt), 'environment':environment, 'limits':limits,
                            'exit_code':code, 'timeout_seconds':timeout, 'timed_out':timed_out,
                            'reaped':True, 'peak_process_tree_rss_kb':peak_rss_kb, 'memory_guard_mb':768, 'elapsed_seconds':round(time.monotonic()-started,3),
                            'log':str(log), 'log_sha256':input_preparation.sha256(log)})
            save()
            self.assertEqual(code, 0, f'exit {code}; retained {attempt}\n{log.read_text()[-12000:]}')
            return log.read_text()
        save(); guard()
        frozen = attempt/'fixture'; shutil.copytree(FIXTURE, frozen)
        reference = attempt/'reference'; shutil.copytree(REFERENCE, reference)
        shutil.copy2(__file__, attempt/'driver.py')
        mock = (reference/'mock_backend.hpp').read_text()
        needle = 'public:\n    struct AppliedImageState'
        self.assertEqual(mock.count(needle), 1)
        (frozen/'mock_backend.hpp').write_text(mock.replace(needle,
            'public:\n    ~MockBackend() override { allocation_backend_destroyed(); }\n'
            '    std::optional<ThreadGuard> get_thread_guard() const override { return allocation_thread_guard(); }\n'
            '    struct AppliedImageState'))
        allocation_source = (ALLOCATION/'lifecycle.cpp').read_text()
        host_storage = allocation_source[allocation_source.index('class HostStorage final:'):allocation_source.index('class Product final:')]
        (frozen/'host_storage.hpp').write_text(host_storage)
        source = ROOT/'firmware/components/espocket_system/src/system_display.cpp'
        app = ROOT/'firmware/main/app_main.cpp'
        system = ROOT/'firmware/components/espocket_system/src/system.cpp'
        bodies = {name:body(source.read_text(), signature) for name, signature in {
            'report_startup_failure':'void System::report_startup_failure(',
            'stop_display':'void System::stop_display()',
            'start_display':'std::expected<void, std::string> System::start_display()'}.items()}
        bodies['app_main'] = body(app.read_text(), 'extern "C" void app_main()')
        guard_line = next(line for line in system.read_text().splitlines() if 'if (startup_failed_) return' in line)
        (frozen/'fatal_guard.inc').write_text(guard_line+'\n')
        (frozen/'display_methods.inc').write_text('\n\n'.join(bodies[n] for n in ('report_startup_failure','stop_display','start_display'))+'\n')
        (frozen/'app_main.inc').write_text(bodies['app_main']+'\n')
        report['extractions'] = {name:{'sha256':hashlib.sha256(text.encode()).hexdigest(), 'body':text,
            'source':str(app if name=='app_main' else source), 'kind':'complete body, verbatim'} for name,text in bodies.items()}
        report['extractions']['fatal_guard'] = {'source':str(system), 'body':guard_line,
            'sha256':hashlib.sha256(guard_line.encode()).hexdigest(), 'kind':'partial fragment only'}
        report['source_files'] = {str(p.relative_to(ROOT)):input_preparation.sha256(p) for p in (source,app,system,ALLOCATION/'lifecycle.cpp')}
        raw=attempt/'raw'; inputs=attempt/'inputs'; patches=attempt/'patches'
        def verify_component(name, identity):
            component=components/name
            self.assertFalse(component.is_symlink())
            self.assertEqual(input_preparation.sha256(component/'CHECKSUMS.json'),identity['checksums_sha256'])
            self.assertEqual((component/'.component_hash').read_text().strip(), identity['component_hash'])
            expected={f['path']:f['hash'] for f in json.loads((component/'CHECKSUMS.json').read_text())['files']}
            expected.update({'CHECKSUMS.json':identity['checksums_sha256'], '.component_hash':input_preparation.sha256(component/'.component_hash')})
            self.assertEqual(inventory(component),expected)
        for name,identity in sorted(lock['components'].items()):
            guard();verify_component(name,identity);suffix=name.removeprefix('espressif__')
            shutil.copytree(components/name,raw/suffix)
            manifests=sorted((ROOT/'firmware/patches'/name).glob('*/manifest.json'))
            if manifests:
                self.assertEqual(len(manifests),1)
                shutil.copytree(manifests[0].parent,patches/suffix)
                prepared=prepare(raw/suffix,patches/suffix/'manifest.json',inputs/suffix)
                expected=json.loads(manifests[0].read_text()).get('patched_files')
                if expected is not None:
                    self.assertEqual(inventory(prepared),expected)
            else:
                shutil.copytree(raw/suffix,inputs/suffix)
        guard(); crypto=attempt/'crypto';shutil.copytree(crypto_source,crypto)
        crypto_lock=crypto_dependencies.load_lock(ROOT)
        crypto_dependencies.verify_files(crypto,crypto_lock['crypto']['files'])
        shutil.copy2(ROOT/crypto_dependencies.LOCK,attempt/'crypto-input.lock.json')
        overlay=attempt/'build/crypto-overlay/mbedtls';overlay.mkdir(parents=True)
        (overlay.parent/'sdkconfig.h').write_text('#pragma once\n')
        for header in sorted((crypto/'tf-psa-crypto/drivers/builtin/include/mbedtls/private').glob('*.h')):
            (overlay/header.name).symlink_to(header)
        report['input_identity']={str(p.relative_to(attempt)):snapshot_identity(p) for p in (raw,patches,inputs,crypto)}
        report['component_lock']=lock
        report.update({'fixture':inventory(frozen),'reference':inventory(reference),'raw':inventory(raw),
                       'patches':inventory(patches),'prepared':inventory(inputs),'crypto':inventory(crypto)})
        save()
        run(['cmake','-S',frozen,'-B',attempt/'build',f'-DREFERENCE_FIXTURE={reference}',
             f'-DINPUT_ROOT={inputs}',f'-DCRYPTO_ROOT={crypto}','-DCMAKE_BUILD_TYPE=Debug',
             '-DCMAKE_CXX_FLAGS_DEBUG=-O0 -g0','-DCMAKE_C_FLAGS_DEBUG=-O0 -g0',
             f'-DCMAKE_C_FLAGS=-I{overlay.parent}'],60)
        run(['cmake','--build',attempt/'build','--target','native_proof','-j1'],900)
        binary=attempt/'build/native_proof'
        report['binary_sha256']=input_preparation.sha256(binary)
        report['production_translation_units']=json.loads((attempt/'build/compile_commands.json').read_text())
        modes=('visible','service','binding','outputs','parse','output_absent','backlight','source','role','gui_lock','screen','label','no_backlight')
        controls=[]
        for phase in ('init','start'):
            for mode in modes:
                case=attempt/(phase+'-'+mode);case.mkdir()
                output=run([binary,case,mode,phase],30)
                self.assertIn(f'PASS causal startup mode={mode} phase={phase}',output)
                self.assertIn('causal-core-on_'+phase+'-error',output)
                controls.append({'phase':phase,'mode':mode,'exit_code':0})
        # Retained-source path: actual Core start failure with display kept by adapter.
        case=attempt/'start-retained';case.mkdir()
        self.assertIn('PASS causal startup mode=retained',run([binary,case,'retained','start'],30))
        controls.append({'phase':'start','mode':'retained','exit_code':0})
        case=attempt/'normal-fresh-process';case.mkdir()
        self.assertIn('PASS healthy fresh-process startup',run([binary,case,'visible','normal'],30))
        controls.append({'phase':'normal','mode':'visible','exit_code':0})
        self.assertEqual(inventory(inputs),report['prepared'])
        for directory in (raw,patches,inputs,crypto):
            self.assertEqual(snapshot_identity(directory),report['input_identity'][str(directory.relative_to(attempt))])
        report['actual_dependency_files']={str(p.relative_to(attempt)):p.read_text() for p in (attempt/'build').rglob('*.o.d')}
        report['generated_macros']={str(p.relative_to(attempt)):p.read_text() for p in (attempt/'build').rglob('flags.make')}
        for name,identity in lock['components'].items():
            verify_component(name,identity)
        crypto_dependencies.verify_prepared(ROOT)
        report.update({'controls':controls,'tests':1,'skips':0,'result':'PASS bounded causal startup diagnostics',
                       'cleanup_unknown':False,'process_closure':'All child process groups reaped; static System destroyed at each normal process exit.'})
        guard();save()
