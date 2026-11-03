"""Real Core/Runtime/QuickJS shared startup D, no target timing acceptance."""
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[3]
FIXTURE=ROOT/'firmware/test/host/fixtures/runtime_startup_deadline'
sys.path.insert(0,str(FIXTURE))
from runtime_deadline_build import Build


def busy(ms):
    return '{const end=Date.now()+'+str(ms)+';while(Date.now()<end){}}'


def script(start='',entry='',stop=''):
    return ('globalThis.brookesia_app={on_start(){probe.entered(brookesia.current_app_context());'+start+
            ';return true;},on_stop(){probe.stopEntered();'+stop+';probe.stopCompleted();return true;}};'+entry)


class RuntimeStartupDeadlineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.output=Path(tempfile.mkdtemp(prefix='espocket-runtime-startup-deadline-',dir=os.environ.get('ESPOCKET_RUNTIME_DEADLINE_OUTPUT')))
        print(f'Runtime deadline evidence: {cls.output}',flush=True)
        cls.build=Build(ROOT,cls.output)
        cls.binaries={b:cls.build.binary(b) for b in (100,200,0)}
        cls.case_count=0

    def run_case(self,source,budget=100,timeout=True,min_ms=0,max_ms=None,restart=False,probe_running=False,missing_controls=False,**expected):
        type(self).case_count+=1
        case=self.output/f'case-{self.case_count:02d}';case.mkdir()
        path=case/'source.js';path.write_text(source)
        out=self.build.run([self.binaries[budget],case,path,"restart" if restart else "probe" if probe_running else "controls" if missing_controls else "normal"],case,8)
        self.assertIn('EPOCH same_id_isolation=1',out)
        row=next(x for x in out.splitlines() if x.startswith('RESULT '))
        data=dict(re.findall(r'(\w+)=([^ ]+)',row))
        self.assertEqual(data['cause'],str(int(timeout)),out)
        self.assertEqual(data['state'],'6' if timeout or expected.pop('failure',False) else '2',out)
        self.assertGreaterEqual(float(data['elapsed_ms']),min_ms,out)
        if max_ms is not None:self.assertLess(float(data['elapsed_ms']),max_ms,out)
        if timeout:
            self.assertEqual(data['clean'],'1',out)
            self.assertEqual(data['old_token_revoked'],'1',out)
            self.assertIn('REOPEN fresh=1 old_async_committed=0',out)
        else:self.assertEqual(data['armed'],'0',out)
        for key,value in expected.items():self.assertEqual(data[key],str(value),out)
        return out

    def p2_exception_source(self,body,getter=False):
        after="globalThis.post_start={callback(){probe.caught();return true;},fresh(){return probe.defer().then(()=>probe.commit());}};"
        if getter:
            return script(entry="let reads=0;Object.defineProperty(brookesia_app,'on_start',{get(){if(++reads>1){"+body+"}return ()=>true;}});"+after)
        return script("probe.defer().then(()=>probe.commit());"+body,entry=after)

    def test_p2_not_found_user_exception_rejected_by_actual_core(self):
        self.run_case(self.p2_exception_source("throw Error('resource not found');"),timeout=False,failure=True,probe_running=True,clean=1)

    def test_p2_nil_value_user_exception_rejected_by_actual_core(self):
        self.run_case(self.p2_exception_source("throw Error('nil value');"),timeout=False,failure=True,probe_running=True,clean=1)

    def test_p2_exact_missing_string_is_still_user_exception(self):
        self.run_case(self.p2_exception_source("throw 'JavaScript function not found';"),timeout=False,failure=True,probe_running=True,clean=1)

    def test_p2_getter_not_found_user_exception_rejected(self):
        self.run_case(self.p2_exception_source("throw Error('resource not found');",getter=True),timeout=False,failure=True,probe_running=True,clean=1)

    def test_p2_getter_exact_missing_text_is_still_exception(self):
        self.run_case(self.p2_exception_source("throw 'JavaScript function not found';",getter=True),timeout=False,failure=True,probe_running=True,clean=1)

    def test_p2_exception_rollback_keeps_remaining_deadline(self):
        self.run_case(script(busy(60)+"throw Error('resource not found');",stop='while(true){}'),max_ms=250,stop_entered=1,stop_completed=0)

    def test_p2_genuine_absent_hook_running_callback_and_fresh_async(self):
        source=self.p2_exception_source('')+"let hookReads=0;Object.defineProperty(brookesia_app,'on_start',{get(){return ++hookReads===1?()=>true:undefined;}});"
        out=self.run_case(source,timeout=False,probe_running=True)
        self.assertIn('POST_DEADLINE callback_ok=1 fresh_async_ok=1 state=2 armed=0',out)

    def test_p2_genuine_absent_standard9_and_nonlifecycle_missing_controls(self):
        source=script(entry="globalThis.post_start={clear(){for(const k of Object.keys(brookesia_app))delete brookesia_app[k];return true;}};")
        out=self.run_case(source,timeout=False,missing_controls=True)
        self.assertIn('MISSING standard9_noop=1 ordinary_failed=1 module_failed=1 alias_failed=1',out)

    def test_p2_genuine_absent_lifecycle_module_is_noop(self):
        source=script(entry="let moduleReads=0;const original=brookesia_app;Object.defineProperty(globalThis,'brookesia_app',{get(){return ++moduleReads<=3?original:undefined;}});")
        self.run_case(source,timeout=False)

    def test_quick_success(self):
        self.run_case(script(),timeout=False,entered=1)

    def test_uncalibrated_zero_preserves_execution(self):
        self.run_case(script(busy(260)),budget=0,timeout=False,min_ms=250)

    def test_slow_entry(self):
        self.run_case(script(entry='probe.entered();'+busy(400)),max_ms=250)

    def test_slow_on_start(self):
        self.run_case(script(busy(400)),max_ms=250)

    def test_explicit_200ms(self):
        self.run_case(script(busy(400)),budget=200,min_ms=180,max_ms=350)

    def test_infinite_entry(self):
        self.run_case(script(entry='probe.entered();while(true){}'),max_ms=250)

    def test_infinite_on_start(self):
        self.run_case(script('while(true){}'),max_ms=250)

    def test_catch_cannot_swallow_interrupt(self):
        self.run_case(script('while(true){try{while(true){}}catch(e){probe.caught();}}'),caught=0,max_ms=250)

    def test_finally_may_be_skipped(self):
        self.run_case(script('try{while(true){}}finally{probe.finally();}'),max_ms=250,**{"finally":0})

    def test_finally_body_is_bounded(self):
        self.run_case(script("try{throw Error('ordinary');}catch(e){probe.caught();}finally{probe.finally();while(true){}}"),caught=1,max_ms=250,**{"finally":1})

    def test_entry_and_on_start_share_one_deadline(self):
        self.run_case(script(busy(80),entry=busy(70)),max_ms=250)

    def test_nested_backend_call_shares_deadline(self):
        self.run_case(script(busy(55)+'probe.nested();',entry='globalThis.nested={run(){'+busy(70)+'return true;}};'),max_ms=250)

    def test_nested_on_start_cannot_disarm_entry(self):
        # The C++ native re-entry calls a separately named JS module; its body
        # re-enters lifecycle's on_start while the true entry remains active.
        self.run_case(script(busy(60),entry='probe.nestedStart();'+busy(70)),max_ms=250)

    def test_promise_microtask_chain_is_bounded(self):
        self.run_case(script('Promise.resolve().then(function again(){return Promise.resolve().then(again);});'),max_ms=250)

    def test_entry_microtasks_share_on_start_deadline(self):
        self.run_case(script(busy(70),entry='Promise.resolve().then(()=>{'+busy(65)+'});'),max_ms=250)

    def test_failed_rollback_uses_remaining_budget(self):
        self.run_case(script(busy(60)+"throw Error('ordinary');",stop='while(true){}'),stop_entered=1,stop_completed=0,max_ms=250)

    def test_false_lifecycle_keeps_remaining_rollback_budget(self):
        self.run_case(script(busy(60)+'return false;',stop='while(true){}'),stop_entered=1,stop_completed=0,max_ms=250)

    def test_expired_on_stop_is_not_rearmed(self):
        self.run_case(script('while(true){}',stop='while(true){}'),stop_entered=0,stop_completed=0,max_ms=250)

    def test_counterfeit_message_does_not_set_trusted_cause(self):
        self.run_case(script("throw Error('JavaScript startup deadline exceeded');"),timeout=False,failure=True,stop_entered=1,stop_completed=1)

    def test_exception_tostring_is_bounded(self):
        self.run_case(script('throw {toString(){while(true){}}};'),max_ms=250)

    def test_explicit_missing_hook_retains_noop_success(self):
        self.run_case(script(entry="let n=0;Object.defineProperty(brookesia_app,'on_start',{get(){return ++n===1?()=>true:undefined;}});"),timeout=False)

    def test_getter_exception_is_not_missing_hook(self):
        self.run_case(script(entry="let n=0;Object.defineProperty(brookesia_app,'on_start',{get(){if(++n>1)throw Error('getter failure');return ()=>true;}});"),timeout=False,failure=True)

    def test_getter_is_bounded(self):
        self.run_case(script(entry="Object.defineProperty(globalThis,'brookesia_app',{get(){while(true){}}});"),max_ms=250)

    def test_native_call_is_not_preempted_but_js_continuation_refused(self):
        self.run_case(script('probe.native400();probe.commit();'),min_ms=390,max_ms=650,committed=0)

    def test_unsettled_native_promise_keeps_existing_commit_semantics(self):
        out=self.run_case(script('return probe.defer().then(()=>probe.commit());'),timeout=False,held=1,committed=0,max_ms=150)
        self.assertIn('LATE_RUNNING committed=1 state=2',out)

    def test_normal_stop_retained_record_restart_arms_new_deadline(self):
        out=self.run_case(script('return probe.defer().then(()=>probe.commit());'),timeout=False,restart=True)
        row=next(line for line in out.splitlines() if line.startswith('RESTART '))
        values=dict(re.findall(r'(\w+)=([^ ]+)',row))
        self.assertEqual(values['retained'],'1',out)
        self.assertEqual(values['fresh_instance'],'1',out)
        self.assertEqual(values['cause'],'1',out)
        self.assertEqual(values['clean'],'1',out)
        self.assertEqual(values['old_async_committed'],'0',out)
        self.assertLess(float(values['elapsed_ms']),250,out)

    def test_actual_service_binding_is_released_without_js_on_stop(self):
        self.run_case(script("brookesia.start_service('Storage');probe.serviceBound();while(true){}"),service_bound=1,storage_refs=0,stop_entered=0,max_ms=250)

    def test_failed_instance_late_completion_cannot_commit_after_reopen(self):
        self.run_case(script('probe.defer().then(()=>probe.commit());while(true){}'),held=1,committed=0,max_ms=250)
