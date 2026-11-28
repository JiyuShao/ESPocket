"""Actual Settings save/poll/Core enforcement with full Runtime/QuickJS/GUI owners.

Disk-backed HostStorage and the shipped backend mock are explicit host seams.
All attempts, failures, exact input inventories and command results are retained.
"""
import json
import hashlib
import resource
import os
from pathlib import Path
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[3]
FIXTURE=ROOT/'firmware/test/host/fixtures/real_settings_developer_enforcement'
sys.path.insert(0,str(FIXTURE))
import extraction
REFERENCE=ROOT/'firmware/test/host/fixtures/real_owner_lifecycle'
sys.path.insert(0,str(REFERENCE))
sys.path.insert(0,str(ROOT/'scripts/firmware'))
import input_preparation
from prepare_patched_component import prepare, inventory
import prepare_host_crypto_dependencies as crypto_dependencies

DOCUMENT={'version':'0.1.1','assets':[
    {'type':'viewScreen','id':'screen','children':[{'type':'label','id':'title','labelProps':{'text':'initial'},'events':[{'type':'clicked','action':'proof'}]}]},
    {'type':'screenFlow','id':'main','screens':['screen'],'initial':'screen','transitions':[]}]}
SCRIPT='''
globalThis.entries=(globalThis.entries||0)+1;
globalThis.actions=0;globalThis.timers=0;globalThis.completed=0;globalThis.stops=0;
globalThis.brookesia_app={
 on_start(){return true;},on_stop(){stops++;if(STOP_FAIL)throw new Error('controlled real Runtime stop failure');return true;},
 on_action(){actions++;probe.mark();return true;},
 on_timer(){timers++;probe.mark();return true;},
 token(){return brookesia.current_app_context();},
 begin(){probe.wait().then(()=>{completed++;probe.mark();}).catch(()=>{});return true;},
 snapshot(){return JSON.stringify({version:VERSION,entries,actions,timers,completed,stops});}
};
'''

def packages(case,preload,fault):
    for version in ('1.0.0','2.0.0'):
        manifest={'package':{'id':'test.game','name':{'en':'Live package proof'},'version':version,'systems':['espocket']},
                  'runtime':{'type':'JavaScript','entry':'app/app.js','resource_dir':'res'}}
        profile={'root':'root.json','preload_dom':preload,'screen_flows':[{'screen_flow':'main','layer':'AppDefault'}]}
        with zipfile.ZipFile(case/('v1.bpk' if version=='1.0.0' else 'v2.bpk'),'w',zipfile.ZIP_DEFLATED) as z:
            for name,value in {'manifest.json':json.dumps(manifest),'res/profile.json':json.dumps(profile),
                               'res/root.json':json.dumps(DOCUMENT),'app/app.js':'const VERSION='+json.dumps(version)+';const STOP_FAIL='+str(fault).lower()+';\n'+SCRIPT,
                               'data/private':'seed-'+version}.items():
                z.writestr(name,value)

    # A normal-policy builtin Runtime provides fresh positive controls without
    # promoting the unsigned developer package or changing policy after init.
    builtin=case/'apps/test.allowed';builtin.mkdir(parents=True)
    allowed_document=json.loads(json.dumps(DOCUMENT))
    allowed_document['assets'][0]['id']='allowed_screen'
    allowed_document['assets'][1]['screens']=['allowed_screen']
    allowed_document['assets'][1]['initial']='allowed_screen'
    content={'manifest.json':json.dumps({'package':{'id':'test.allowed','name':{'en':'Allowed control'},'version':'1.0.0','systems':['espocket']},'runtime':{'type':'JavaScript','entry':'app/app.js','resource_dir':'res'}}),
             'res/profile.json':json.dumps({'root':'root.json','preload_dom':preload,'screen_flows':[{'screen_flow':'main','layer':'AppDefault'}]}),
             'res/root.json':json.dumps(allowed_document),'app/app.js':'const VERSION="allowed";const STOP_FAIL=false;\n'+SCRIPT}
    for name,value in content.items():
        path=builtin/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(value)
    (case/'builtin-members.json').write_text(json.dumps({name:hashlib.sha256(value.encode()).hexdigest() for name,value in content.items()}))

class RealSettingsDeveloperEnforcementTest(unittest.TestCase):
    def test_actual_settings_save_poll_and_live_core_enforcement(self):
        components=input_preparation.verify_inputs(ROOT)
        crypto_source=crypto_dependencies.verify_prepared(ROOT)/'mbedtls'
        attempt=Path(tempfile.mkdtemp(prefix='espocket-settings-live-enforcement-'))
        print('Settings enforcement evidence: '+str(attempt),flush=True)
        frozen=attempt/'fixture';shutil.copytree(FIXTURE,frozen)
        extraction.freeze(ROOT,frozen)
        reference=attempt/'reference';shutil.copytree(REFERENCE,reference)
        shutil.copy2(__file__,attempt/'driver.py')
        inputs=attempt/'inputs';raw=attempt/'raw';patches=attempt/'patches'
        lock=json.loads((reference/'inputs.lock.json').read_text())
        for name in sorted(lock['components']):
            suffix=name.removeprefix('espressif__');shutil.copytree(components/name,raw/suffix)
            manifests=sorted((ROOT/'firmware/patches'/name).glob('*/manifest.json'))
            if manifests:
                self.assertEqual(len(manifests),1);shutil.copytree(manifests[0].parent,patches/suffix)
                prepare(raw/suffix,patches/suffix/'manifest.json',inputs/suffix)
            else:shutil.copytree(raw/suffix,inputs/suffix)
        crypto=attempt/'crypto';shutil.copytree(crypto_source,crypto)
        crypto_dependencies.verify_files(crypto,crypto_dependencies.load_lock(ROOT)['crypto']['files'])
        shutil.copy2(ROOT/crypto_dependencies.LOCK,attempt/'crypto-input.lock.json')
        shutil.copy2(ROOT/'scripts/firmware/prepare_patched_component.py',attempt/'prepare_source.py')
        overlay=attempt/'build/crypto-overlay/mbedtls';overlay.mkdir(parents=True)
        (overlay.parent/'sdkconfig.h').write_text('#pragma once\n')
        for h in sorted((crypto/'tf-psa-crypto/drivers/builtin/include/mbedtls/private').glob('*.h')):(overlay/h.name).symlink_to(h)
        package_source=inputs/'brookesia_system_core/src/app/package.cpp'
        native_header=(frozen/'native_package_platform.hpp').read_text()
        for include in (line for line in package_source.read_text().splitlines() if line.startswith('#include')):
            self.assertIn(include,native_header)
        records=[]
        def checkpoint(label):
            free=shutil.disk_usage(attempt).free
            usage={str(p.relative_to(attempt)):sum(x.stat().st_blocks*512 for x in p.rglob('*') if x.is_file() and not x.is_symlink()) for p in (raw,inputs,attempt/'build',crypto) if p.exists()}
            report.setdefault('disk_checkpoints',[]).append({'label':label,'free_bytes':free,'allocated_bytes':usage})
            if free<768*1024**2:raise RuntimeError('Safe disk checkpoint stop: free below768MiB; retained '+str(attempt))
        environment={'PATH':os.environ.get('PATH','/usr/bin:/bin'),'HOME':os.environ['HOME'],
                     'TMPDIR':tempfile.gettempdir(),'LC_ALL':'C','CMAKE_BUILD_PARALLEL_LEVEL':'1'}
        for k in ('CC','CXX'):
            if k in os.environ:environment[k]=os.environ[k]
        report={'commands':records,'fixture':inventory(frozen),'reference':inventory(reference),'raw':inventory(raw),
                'patches':inventory(patches),'prepared':inventory(inputs),'crypto':inventory(crypto),
                'source_lock_sha256':input_preparation.sha256(reference/'inputs.lock.json'),
                'limitations':['Full real Core transaction/Runtime/QuickJS/GUI closure with host bootstrap, disk-backed transport and shipped GUI mock; not System::init or hardware acceptance.',
                               'Developer-confirmed unsigned packages exercise actual trust admission; not publisher release signature coverage.',
                               'Only the full package.cpp TU selects its real ESP-gated mbedTLS digest after loading unchanged native ABI dependency headers; no ESP port/crypto stub.',
                               'Actual Core-installed Storage guards called from host transport; not all production Storage/HAL entrypoints.',
                               'No device/production build, public async redesign, startup latency or whole ticket closure.',
                               'Settings selected original subscription block/full handler, System original developer bridge block/full tick/poll guard+policy prefix only; not full Settings/System class, UI, BLE or power execution.',
                               'Controlled manual poll clock establishes order/backoff, not wall latency or250ms; persistence failure is explicit disk transport failure through actual KV dispatch.',
                               'Fresh normal-policy builtin Runtime is a controlled policy input; no publisher RSA claim.']}
        checkpoint('after-fresh-input-copy')
        def save():(attempt/'report.json').write_text(json.dumps(report,indent=2)+'\n')
        def run(argv,timeout):
            argv=list(map(str,argv));log=attempt/f'{len(records):02d}.log';start=time.monotonic();timed_out=False;before=resource.getrusage(resource.RUSAGE_CHILDREN)
            checkpoint('before-command-'+str(len(records)))
            with log.open('wb') as stream:
                p=subprocess.Popen(argv,cwd=attempt,env=environment,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
                while p.poll() is None:
                    if time.monotonic()-start>timeout or shutil.disk_usage(attempt).free<768*1024**2:
                        timed_out=True;os.killpg(p.pid,signal.SIGKILL);break
                    time.sleep(0.25)
                code=p.wait()
            after=resource.getrusage(resource.RUSAGE_CHILDREN)
            records.append({'argv':argv,'cwd':str(attempt),'environment':environment,'exit_code':code,'timeout_seconds':timeout,
                            'timed_out':timed_out,'reaped':True,'children_cpu_user_seconds':after.ru_utime-before.ru_utime,'children_cpu_system_seconds':after.ru_stime-before.ru_stime,'children_maxrss_bytes':after.ru_maxrss,'limitations':['Host software order with explicit extraction/transport boundaries; no hardware or wall-latency claim.'],'elapsed_seconds':round(time.monotonic()-start,3),'log':str(log),'log_sha256':input_preparation.sha256(log)})
            save();self.assertEqual(code,0,f'exit {code}; retained {attempt}\n{log.read_text()[-12000:]}');return log.read_text()
        save()
        run(['cmake','-S',frozen,'-B',attempt/'build',f'-DREFERENCE_FIXTURE={reference}',f'-DINPUT_ROOT={inputs}',f'-DCRYPTO_ROOT={crypto}',
             '-DCMAKE_BUILD_TYPE=Debug','-DCMAKE_CXX_FLAGS_DEBUG=-O0 -g0','-DCMAKE_C_FLAGS_DEBUG=-O0 -g0',f'-DCMAKE_C_FLAGS=-I{overlay.parent}'],60)
        compile_commands=json.loads((attempt/'build/compile_commands.json').read_text())
        # Check the new transport/harness before paying for the complete closure.
        harness=next(c for c in compile_commands if c['file']==str(frozen/'lifecycle.cpp'))
        syntax=shlex.split(harness['command']);idx=syntax.index('-o');del syntax[idx:idx+2];syntax.remove('-c');syntax.insert(1,'-fsyntax-only')
        run(syntax,60)
        package_command=next(c for c in compile_commands if c['file']==str(package_source))
        self.assertIn('-include',package_command['command'])
        self.assertIn(str(frozen/'native_package_platform.hpp'),package_command['command'])
        package_syntax=shlex.split(package_command['command']);idx=package_syntax.index('-o');del package_syntax[idx:idx+2];package_syntax.remove('-c');package_syntax.insert(1,'-fsyntax-only')
        run(package_syntax,60)
        for label,command in [('fixture',harness),('package',package_command)]:
            macros=shlex.split(command['command']);idx=macros.index('-o');del macros[idx:idx+2];macros.remove('-c');macros[1:1]=['-dM','-E']
            log=run(macros,60);report.setdefault('effective_macro_proofs',{})[label]={'command':records[-1],'output_sha256':hashlib.sha256(log.encode()).hexdigest()};save()
        report['native_package_crypto_configuration']={'header_sha256':input_preparation.sha256(frozen/'native_package_platform.hpp'),
                                                     'production_tu_sha256':input_preparation.sha256(package_source),
                                                     'boundary':'Actual native dependency headers, then ESP-gated real mbedTLS digest source path; complete package TU unchanged, no ESP header or crypto stub.'};save()
        checkpoint('before-full-fresh-build')
        run(['cmake','--build',attempt/'build','--target','native_proof','-j1'],900)
        checkpoint('after-full-fresh-build')
        binary=attempt/'build/native_proof';report.update(binary_sha256=input_preparation.sha256(binary),production_translation_units=compile_commands);save()
        for preload in (False,True):
            for state in ('running','paused'):
                for mode in ('normal','stop-fault'):
                    case=attempt/f'{state}-{mode}-{int(preload)}';case.mkdir();packages(case,preload,mode=='stop-fault')
                    report.setdefault('package_inputs',{})[case.name]=inventory(case);save()
                    output=run([binary,case,str(int(preload)),state,mode],45)
                    self.assertIn('CONTROL failed-persist retained enabled policy and Running Instance=',output)
                    self.assertIn(f'PASS actual Settings/save/poll/Core enforcement preload={int(preload)} state={state} mode={mode}',output)
        for key,path in [('raw',raw),('patches',patches),('prepared',inputs),('crypto',crypto),('fixture',frozen),('reference',reference)]:self.assertEqual(inventory(path),report[key])
        dependencies={}
        for dep in sorted((attempt/'build').rglob('*.o.d')):
            text=dep.read_text().replace('\\\n',' ')
            for name in shlex.split(text.split(':',1)[1]):
                path=Path(name)
                if path.is_file():dependencies[str(path)]=input_preparation.sha256(path)
        report['actual_compiler_header_dependencies']=dependencies
        report['translation_units_total']=len(compile_commands)
        input_preparation.verify_inputs(ROOT);crypto_dependencies.verify_prepared(ROOT)
        report['result']='PASS Settings save/poll/Core enforcement Running/Paused normal/stop-fault both preload policies';save()
