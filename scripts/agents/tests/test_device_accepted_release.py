"""Offline real-CLI/Store tests. USB enumeration is an explicit hardware seam.

Synthetic approved policy hashes bind only temporary fixtures, never the live
device/ledger. Real ps/lsof and managed subprocess/lock/transaction code execute.
"""
import builtins
import contextlib
import concurrent.futures
import copy
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import device
import device_accepted_release as accepted


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class AcceptedReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)
        self.store = device.Store(self.root)
        with self.store.transaction() as db:
            self.store.put(db, 'control', 'coordinator', {'owner': 'main', 'generation': 2})
            self.store.put(db, 'control', 'budget', dict(workers=4, runtime_limit=5, cpu=4,
                memory_mb=2048, disk_mb=2048, builds=1, integration=1))
            for thread in ('coordinator', 'operator'):
                self.store.put(db, 'instruction', thread, {'coordinator_owner': 'main',
                    'coordinator_generation': 2, 'instruction': {'target_thread_id': thread}})
        self.manager = device.DeviceManager(self.store, 'main', 2)
        self.candidate = self.root / 'candidate';self.candidate.write_text('test candidate')
        self.profile = self.root / 'profile';self.profile.write_text('test profile')
        self.port = self.root / 'offline-serial';self.port.touch()
        self.request = dict(purpose='diagnostic', diagnostic_reason='Offline fixture only',
            device_id=accepted.DEVICE_ID, identity={'usb_serial': 'fixture', 'vid': '12346', 'pid': '4097'},
            port=str(self.port), holder='device-operator', batch='fixture-batch',
            expected_image='fixture-image', candidate=self.ref(self.candidate), profile=self.ref(self.profile),
            data_conditions={'mode': 'preserve', 'backup': 'fixture', 'rollback': 'fixture'},
            recovery_conditions={'final_image': 'fixture-image'})
        self.lease = self.manager.acquire(self.request)
        self.backup = self.root / 'backup';self.backup.write_bytes(b'offline-backup-bytes')
        self.evidence = {}
        # Exercise the existing real managed runner; reports remain isolated.
        for kind in ('backup', 'verify'):
            report = {**self.ref(self.backup), 'bytes': self.backup.stat().st_size,
                'partition_table_sha256': 'fixture-partition', 'backup_sha256': digest(self.backup),
                'backup_bytes': self.backup.stat().st_size, 'readback_sha256': digest(self.backup),
                'digest_matched': True, 'status': 'PASS', 'device_identity': self.request['identity']}
            attempt = self.command(kind, report)
            self.evidence[kind + '_evidence'] = {**report, 'kind': kind, 'attempt_id': attempt['id'],
                'device_id': accepted.DEVICE_ID, 'lease_generation': 1, 'coordinator_generation': 2,
                'cleanup_ok': True, 'report_path': attempt['report_path'], 'report_sha256': attempt['report_sha256']}
        final_report = dict(status='PASS', device_identity=self.request['identity'], hello_image='fixture-image',
            physical_verified=False, **{key: True for key in device.FINAL_CHECKS})
        original = device.new_id
        with patch.object(device, 'new_id', side_effect=lambda prefix: accepted.RESTORE_ID if prefix == 'device-attempt' else original(prefix)):
            self.final = self.command('restore', final_report)
        with self.store.transaction() as db:
            lease = self.store.read(db, 'device', accepted.DEVICE_ID)
            historical = []
            for index in range(79):
                identifier = 'old-attempt-' + str(index)
                row = {'id': identifier, 'status': 'FAIL', 'stage': 'monitor',
                    'device_id': accepted.DEVICE_ID, 'lease_generation': 1,
                    'report_path': str(self.root / ('missing-report-' + str(index))),
                    # Reuse our genuinely stopped managed executor identity.
                    # Invented PGIDs can name an unrelated leaderless group.
                    'command': ['python3', 'old-device-worker.py'],
                    'process_group': self.final['process_group'], 'ended_at': self.final['ended_at']}
                self.store.save_record(db, 'device_attempt', identifier, row);historical.append(identifier)
            lease.update(self.evidence, state='held', historical_execution_unknown=True)
            lease['attempts'] = historical + lease['attempts']
            self.store.put(db, 'device', accepted.DEVICE_ID, lease)
            self.lease = lease
        self.assertEqual(len(self.lease['attempts']), 82)
        approval = self.root / accepted.DECISION_PATH;approval.parent.mkdir(parents=True);approval.write_text('Explicit synthetic offline approval; no live authorization.\n')
        self.freeze_history()
        self.policy = {'FROZEN_HISTORY_REFERENCE': self.frozen_reference, 'DECISION_SHA256': digest(approval), 'OPERATION_ID': self.lease['operation_id'],
            'RESTORE_RECORD_SHA256': self.final['record_sha256'], 'RESTORE_REPORT_SHA256': self.final['report_sha256']}
        self.patches = patch.multiple(accepted, **self.policy);self.patches.start();self.addCleanup(self.patches.stop)
        # A fake serial module supplies only passive USB identity; no port opens.
        modules = self.root / 'modules';tools = modules / 'serial/tools';tools.mkdir(parents=True)
        (modules / 'serial/__init__.py').write_text('')
        (tools / '__init__.py').write_text('')
        (tools / 'list_ports.py').write_text("import json,os\ndef comports():\n return [type('Port',(),p)() for p in json.loads(os.environ['FIXTURE_PORTS'])]\n")
        (tools / 'list_ports_osx.py').write_text('def GetIOServicesByType(kind): return []\n')
        self.endpoints = [{'device': self.request['port'], 'vid': 12346, 'pid': 4097,
                           'serial_number': 'fixture', 'location': 'offline'}]
        self.env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONPATH': str(modules),
                    'FIXTURE_PORTS': json.dumps(self.endpoints)}

    def freeze_history(self):
        """Construct the synthetic preapproval anchor, never called by CLI."""
        items = []
        for identifier in self.lease['attempts'][:-1]:
            row = self.store.get('device_attempt', identifier)
            report = Path(row['report_path']) if row.get('report_path') else None
            items.append({'id': identifier, 'record_sha256': row['record_sha256'],
                'report_path': row.get('report_path'), 'report_available': bool(report and report.is_file()),
                'report_sha256': digest(report) if report and report.is_file() else None})
        path = self.root / 'approved-history81.json'
        path.write_text(json.dumps({'attempt_ids': self.lease['attempts'][:-1], 'attempts': items}))
        self.frozen_reference = self.ref(path)
        if hasattr(self, 'policy'):
            self.policy['FROZEN_HISTORY_REFERENCE'] = self.frozen_reference
            accepted.FROZEN_HISTORY_REFERENCE = self.frozen_reference

    def approve_fixture_history_row(self, row):
        """An explicit synthetic setup step before the mutation under test."""
        path = Path(row['record_path'])
        payload = {key: value for key, value in row.items() if key not in ('record_path', 'record_sha256')}
        path.write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n')
        row = {**payload, 'record_path': str(path), 'record_sha256': digest(path)}
        with self.store.transaction() as db:self.store.put(db, 'device_attempt', row['id'], row)
        self.freeze_history()

    def ref(self, path):
        return {'path': str(path), 'sha256': digest(path)}

    def command(self, stage, report):
        path = self.root / (stage + '.json')
        argv = [sys.executable, '-c', "import os;open(os.environ['ESPOCKET_DEVICE_REPORT'],'x').write(" + repr(json.dumps(report)) + ")"]
        result = self.manager.run(accepted.DEVICE_ID, self.lease['token'], 1, argv,
            stage=stage, recovery=True, confirmed_stopped=True, report_path=path, port_check=lambda _: None)
        self.assertEqual(result['status'], 'RECORDED', result.get('error'))
        return result

    def cli(self, action, *, extra=(), policy=None, env=None):
        argv = ['--root', str(self.root), '--owner', 'main', '--coordinator-generation', '2', action,
            '--device-id', accepted.DEVICE_ID, '--token', self.lease['token'], '--generation', '1',
            '--thread-id', 'coordinator', '--operator-thread-id', 'operator', '--probe-python', sys.executable,
            *map(str, extra)]
        # Real CLI parser in a subprocess; only fixed policy identities are
        # synthetic. No production environment switch or probe bypass exists.
        code = ("import sys;sys.path.insert(0," + repr(str(Path(device.__file__).parent)) + ");"
            "import device,device_accepted_release as a;from unittest.mock import patch;"
            "p=patch.multiple(a,**" + repr(self.policy if policy is None else policy) + ");p.start();"
            "raise SystemExit(device.main(" + repr(argv) + "))")
        return subprocess.run([sys.executable, '-B', '-c', code], capture_output=True, text=True, env=env or self.env)

    def prepare(self):
        collected = self.cli('accepted-release-input');self.assertEqual(collected.returncode, 0, collected.stderr)
        self.report = self.root / 'operator.json';self.report.write_text(collected.stdout)
        report = json.loads(collected.stdout)
        self.authorization = self.root / 'authorization.json';self.authorization.write_text(json.dumps(report['authorization']))
        self.native = self.root / 'native.json'
        native = {'observed_at': device.now(), 'snapshot': {'thread': {'id': 'operator', 'hostId': 'local',
            'cwd': str(self.root), 'status': {'type': 'idle'}}, 'turns': [{'id': 'done', 'status': 'completed',
            'startedAt': 1, 'completedAt': 2, 'items': [{'type': 'commandExecution', 'status': 'completed',
            'exitCode': 0, 'output': {'text': 'ESPOCKET_DEVICE_UNKNOWN_OBSERVATION_SHA256=' + digest(self.report)}}]}]}}
        self.native.write_text(json.dumps(native))
        self.bind_references()
        self.extra = ['--request', self.authorization, '--native', self.native, '--operator-report', self.report]
        return report

    def bind_references(self):
        report = json.loads(self.report.read_text())
        request = {**report['authorization'], 'native': accepted._file(self.native),
                   'operator_report': accepted._file(self.report)}
        self.authorization.write_text(json.dumps(request))

    def release(self, **kwargs):
        return self.cli('accepted-release', extra=self.extra, **kwargs)

    def state(self):
        return {kind: self.store.list(kind) for kind in ('device', 'operation', 'device_attempt', accepted.KIND, 'device-closure')}

    def test_real_cli_release_retains_unknown_and_next_admission(self):
        self.prepare();before = self.state();result = self.release()
        self.assertEqual(result.returncode, 0, result.stderr);receipt = json.loads(result.stdout)
        lease = self.store.get('device', accepted.DEVICE_ID)
        self.assertEqual(lease['state'], 'released');self.assertTrue(lease['historical_execution_unknown'])
        self.assertEqual(lease['attempts'], self.lease['attempts']);self.assertEqual(self.store.list('device_attempt'), before['device_attempt'])
        self.assertFalse(receipt['physical_verified']);self.assertFalse(receipt['acceptance_eligible'])
        self.assertEqual(receipt['execution_closure'], 'unknown');self.assertEqual(self.store.list('device-closure'), [])
        self.assertEqual(self.store.get('operation', lease['operation_id'])['result']['status'], 'user_accepted_release')
        after = self.state();replay = self.release();self.assertEqual(replay.returncode, 0, replay.stderr)
        self.assertEqual(json.loads(replay.stdout), receipt);self.assertEqual(after, self.state())
        new = self.manager.acquire(self.request);self.assertEqual(new['generation'], 2)
        self.assertNotEqual(new['token'], lease['token']);self.assertEqual(len(self.store.list(accepted.KIND)), 1)
        self.assertEqual(self.release().returncode, 2)

    def test_default_finalizers_stay_strict(self):
        with self.assertRaises(device.WorkflowError):self.manager.release(accepted.DEVICE_ID, self.lease['token'], 1)
        with self.assertRaises(device.WorkflowError):self.manager.recover(accepted.DEVICE_ID, attempt_id=accepted.RESTORE_ID)
        self.assertFalse(self.store.list('device-closure'))

    def test_no_approval_and_wrong_decision_cannot_write(self):
        self.prepare();before = self.state();self.authorization.write_text('{}')
        self.assertEqual(self.release().returncode, 2);self.assertEqual(before, self.state())
        (self.root / accepted.DECISION_PATH).write_text('not approved')
        self.assertEqual(self.cli('accepted-release-input').returncode, 2);self.assertEqual(before, self.state())

    def test_wrong_identity_token_generation_owner_and_unbound_thread(self):
        self.prepare();before = self.state()
        for flag,value in [('--token','wrong'),('--generation','2'),('--coordinator-generation','3'),
                           ('--owner','wrong'),('--thread-id','unbound'),('--operator-thread-id','coordinator')]:
            with self.subTest(flag=flag):
                self.assertEqual(self.cli('accepted-release', extra=[*self.extra,flag,value]).returncode, 2)
                self.assertEqual(before, self.state())

    def test_history_command_state_and_operation_drift_rejected(self):
        self.prepare();original = self.store.get('device', accepted.DEVICE_ID)
        for change in ({'command': {'argv':['still-active']}}, {'identity': {'usb_serial':'changed'}},
                       {'restore_ok': False}, {'historical_execution_unknown': False},
                       {'attempts': original['attempts'][:-1]}, {'state':'released'}):
            with self.subTest(change=change), self.store.transaction() as db:
                self.store.put(db,'device',accepted.DEVICE_ID,{**original,**change})
            before=self.state();self.assertEqual(self.release().returncode,2);self.assertEqual(before,self.state())
        with self.store.transaction() as db:
            self.store.put(db,'device',accepted.DEVICE_ID,original)
            row=self.store.read(db,'device_attempt','old-attempt-0');row['error']='changed history'
            self.store.put(db,'device_attempt',row['id'],row)
        before=self.state();self.assertEqual(self.release().returncode,2);self.assertEqual(before,self.state())

    def test_new_history_file_appearance_is_drift(self):
        self.prepare();before=self.state();(self.root/'missing-report-0').write_text('new historical bytes')
        self.assertEqual(self.release().returncode,2);self.assertEqual(before,self.state())

    def test_old_success_not_final_and_unapproved_final_hash(self):
        self.prepare();before=self.state()
        for key in ('RESTORE_RECORD_SHA256','RESTORE_REPORT_SHA256','OPERATION_ID'):
            with self.subTest(key=key):
                self.assertEqual(self.release(policy={**self.policy,key:'unapproved'}).returncode,2)
                self.assertEqual(before,self.state())

    def test_final_reports_backup_candidate_and_native_tamper_rejected(self):
        self.prepare()
        for path in (Path(self.final['report_path']),self.backup,self.candidate,self.profile,self.report,self.native):
            with self.subTest(path=path):
                old=path.read_bytes();before=self.state();path.write_bytes(old+b' ')
                self.assertEqual(self.release().returncode,2);self.assertEqual(before,self.state());path.write_bytes(old)
        final=Path(self.final['report_path']);old=final.read_bytes();final.unlink()
        self.assertEqual(self.release().returncode,2);final.write_bytes(old)

    def test_endpoint_drift_and_serial_connection_lock_rejected(self):
        self.prepare();before=self.state()
        env={**self.env,'FIXTURE_PORTS':json.dumps([{**self.endpoints[0],'serial_number':'changed'}])}
        self.assertEqual(self.release(env=env).returncode,2);self.assertEqual(before,self.state())
        for prefix in ('', 'connection-'):
            path=self.store.runtime_dir/(prefix+hashlib.sha256(accepted.DEVICE_ID.encode()).hexdigest()+'.lock')
            with path.open('a+b') as lock:
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                self.assertEqual(self.release().returncode,2);self.assertEqual(before,self.state())
        # A real unrelated process holding the emulated serial file is denied.
        holder = subprocess.Popen([sys.executable,'-c',
            "import sys,time;f=open(sys.argv[1]);print('held',flush=True);time.sleep(30)",str(self.port)],
            stdout=subprocess.PIPE,text=True)
        try:
            self.assertEqual(holder.stdout.readline().strip(),'held')
            self.assertEqual(self.release().returncode,2);self.assertEqual(before,self.state())
        finally:
            holder.terminate();holder.wait(timeout=5);holder.stdout.close()

    def test_concurrent_cli_release_finishes_operation_once(self):
        self.prepare()
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda _:self.release(),range(2)))
        self.assertTrue(any(result.returncode==0 for result in results))
        self.assertTrue(all(result.returncode in (0,2) for result in results))
        self.assertEqual(len(self.store.list(accepted.KIND)),1)
        ends=[event for event in self.store.events(1000) if event['kind']=='operation-end']
        self.assertEqual(len(ends),1)

    def test_native_stale_active_and_newer_ledger_observation_rejected(self):
        self.prepare();original=json.loads(self.native.read_text());before=self.state()
        stale=copy.deepcopy(original);stale['observed_at']=(datetime.now(timezone.utc)-timedelta(seconds=301)).isoformat()
        active=copy.deepcopy(original);active['snapshot']['thread']['status']['type']='active'
        active_turn=copy.deepcopy(original);active_turn['snapshot']['turns'].append({'id':'new','status':'inProgress','startedAt':3})
        for value in (stale,active,active_turn):
            self.native.write_text(json.dumps(value));self.bind_references()
            self.assertEqual(self.release().returncode,2);self.assertEqual(before,self.state())
        self.native.write_text(json.dumps(original))
        self.bind_references()
        with self.store.transaction() as db:
            self.store.put(db,'recovery','new-native',{'native_evidence':{'thread':{'id':'operator'},
                'observed_at':device.now(),'evidence_sha256':'changed'}})
        self.assertEqual(self.release().returncode,2)

    def test_atomic_rollback_orphan_is_not_a_receipt_and_retry_once(self):
        self.prepare();before=self.state();original=self.store.save_record
        def failure(db,kind,key,payload):
            result=original(db,kind,key,payload)
            if kind==accepted.KIND:raise RuntimeError('Injected after immutable file/index write')
            return result
        with patch.object(self.store,'save_record',side_effect=failure),patch.dict(os.environ,self.env):
            with self.assertRaisesRegex(RuntimeError,'Injected'):
                accepted.release(self.manager,accepted.DEVICE_ID,self.lease['token'],1,'coordinator','operator',
                    request_path=self.authorization,native_path=self.native,operator_report=self.report)
        self.assertEqual(before,self.state())
        orphans=list((self.store.runtime_dir/'records'/accepted.KIND).glob('*.json'));self.assertEqual(len(orphans),1)
        self.assertEqual(self.release().returncode,0);self.assertEqual(len(self.store.list(accepted.KIND)),1)
        self.assertEqual(len(list((self.store.runtime_dir/'records'/accepted.KIND).glob('*.json'))),2)

    def test_replay_rechecks_fingerprints_and_blocks_next_admission_drift(self):
        self.prepare();self.assertEqual(self.release().returncode,0);before=self.state();self.backup.write_bytes(b'changed')
        self.assertEqual(self.release().returncode,2);self.assertEqual(before,self.state())
        with self.assertRaises(device.WorkflowError):self.manager.acquire(self.request)

    def test_probe_process_identity_reuse_and_unrelated_rows(self):
        lease=self.lease;endpoint={**self.endpoints[0],'provider':None}
        def raw(ps,ports=None,holder=''):
            return [{'argv':[],'exit_code':0,'stderr':'','stdout':json.dumps(ports or [endpoint])},
                    {'argv':[],'exit_code':0,'stderr':'','stdout':ps},
                    {'argv':[],'exit_code':1,'stderr':'','stdout':holder}]
        rows=[{'process_group':42,'ended_at':'2026-10-01T00:00:00+00:00','command':['device-worker-binary']}]
        for ps in ('1 0 1 S init\n','1 0 1 S init\n99 1 99 S unrelated\n'):
            with patch.object(accepted,'_run',side_effect=raw(ps)),patch.object(device,'_process_stamp',return_value=None):
                proof=accepted.current_probe(lease,rows,sys.executable);self.assertEqual(proof['identity']['known_process_stamps'],{'42':None})
        for ps,stamp in [('42 1 42 S worker\n','Wed Sep 30 12:00:00 2026'),
                         ('1 0 1 S init\n55 1 42 S child\n',None),
                         ('1 0 1 S init\n55 1 55 S device-worker-binary\n',None)]:
            with patch.object(accepted,'_run',side_effect=raw(ps)),patch.object(device,'_process_stamp',return_value=stamp),self.assertRaises(device.WorkflowError):
                accepted.current_probe(lease,rows,sys.executable)
        with patch.object(accepted,'_run',side_effect=raw('42 1 42 S unrelated\n')),patch.object(device,'_process_stamp',return_value='Fri Oct 02 12:00:00 2026'):
            self.assertEqual(accepted.current_probe(lease,rows,sys.executable)['identity']['known_process_stamps']['42'],'Fri Oct 02 12:00:00 2026')

    def test_probe_never_exempts_known_executor_in_audit_ancestry(self):
        rows=[{'process_group':os.getpid(),'ended_at':'2099-01-01T00:00:00+00:00','command':['device-worker-binary']}]
        ps=f'{os.getpid()} 1 {os.getpid()} S device-worker-binary\n'
        output=[{'stdout':json.dumps([{**self.endpoints[0],'provider':None}]),'stderr':'','exit_code':0},
                {'stdout':ps,'stderr':'','exit_code':0},{'stdout':'','stderr':'','exit_code':1}]
        with patch.object(accepted,'_run',side_effect=output),patch.object(device,'_process_stamp',return_value='Fri Oct 02 12:00:00 2026'),self.assertRaises(device.WorkflowError):
            accepted.current_probe(self.lease,rows,sys.executable)

    def test_nested_known_descendants_are_audited_before_collect(self):
        with self.store.transaction() as db:
            row=self.store.read(db,'device_attempt','old-attempt-0')
            row['report']={'known_descendants':[{'pid':os.getpid(),'start_stamp':device._process_stamp(os.getpid())}]}
        self.approve_fixture_history_row(row)
        before=self.state();result=self.cli('accepted-release-input')
        self.assertEqual(result.returncode,2);self.assertIn('still active',result.stderr)
        self.assertEqual(before,self.state())

    def test_bound_historical_observer_known_descendants_are_audited(self):
        report=self.root/'old-operator-report.json'
        report.write_text(json.dumps({'observed_at':device.now(),
            'known_descendants':[{'pid':os.getpid(),'start_stamp':device._process_stamp(os.getpid())}]}))
        with self.store.transaction() as db:
            self.store.save_record(db,'device-historical-unknown-wait','old-observer',
                {'id':'old-observer','device_id':accepted.DEVICE_ID,
                 'binding':{'operation_id':self.lease['operation_id']},
                 'operator_report':{**self.ref(report),'bytes':report.stat().st_size}})
        before=self.state();result=self.cli('accepted-release-input')
        self.assertEqual(result.returncode,2);self.assertIn('still active',result.stderr)
        self.assertEqual(before,self.state())

    def historical_observer(self, *, active=True):
        report = self.root / 'old-operator-report.json'
        report.write_text(json.dumps({'observed_at': device.now(), 'known_descendants':
            [{'pid': os.getpid(), 'start_stamp': device._process_stamp(os.getpid())}] if active else []}))
        with self.store.transaction() as db:
            receipt = self.store.save_record(db, 'device-historical-unknown-wait', 'old-observer',
                {'id': 'old-observer', 'device_id': accepted.DEVICE_ID,
                 'binding': {'operation_id': self.lease['operation_id']},
                 'operator_report': {**self.ref(report), 'bytes': report.stat().st_size}})
        return report, receipt

    def precollect_observer_drift(self, *, missing):
        report, receipt = self.historical_observer()
        immutable = Path(receipt['record_path']).read_bytes()
        original_stamp = device._process_stamp(os.getpid())
        if missing:report.unlink()
        else:report.write_text('{}')
        before = self.state();result = self.cli('accepted-release-input')
        self.assertEqual(result.returncode, 2)
        self.assertIn('Required release input missing or changed', result.stderr)
        self.assertEqual(before, self.state())
        self.assertEqual(Path(receipt['record_path']).read_bytes(), immutable)
        self.assertEqual(device._process_stamp(os.getpid()), original_stamp)
        self.assertEqual(self.store.get('device', accepted.DEVICE_ID)['state'], 'held')
        self.assertEqual(self.store.get('operation', self.lease['operation_id'])['status'], 'active')

    def test_changed_bound_observer_report_before_collect_is_rejected(self):
        self.precollect_observer_drift(missing=False)

    def test_missing_bound_observer_report_before_collect_is_rejected(self):
        self.precollect_observer_drift(missing=True)

    def test_bound_observer_report_after_collect_is_rejected(self):
        report, _ = self.historical_observer(active=False)
        self.prepare();before = self.state();report.write_text('{}')
        result = self.release()
        self.assertEqual(result.returncode, 2)
        self.assertIn('Required release input missing or changed', result.stderr)
        self.assertEqual(before, self.state())

    def test_historical_observer_immutable_record_and_index_integrity(self):
        _, receipt = self.historical_observer(active=False)
        record = Path(receipt['record_path']);original = record.read_bytes()
        for missing in (False, True):
            with self.subTest(missing=missing):
                if missing:record.unlink()
                else:record.write_bytes(original + b' ')
                before = self.state();result = self.cli('accepted-release-input')
                self.assertEqual(result.returncode, 2)
                self.assertIn('Immutable device-historical-unknown-wait', result.stderr)
                self.assertEqual(before, self.state());record.write_bytes(original)
        for change in ({'reason': 'changed index'}, {'device_id': 'another-device'},
                       {'binding': {'operation_id': 'another-operation'}}):
            with self.subTest(change=change):
                with self.store.transaction() as db:
                    self.store.put(db, 'device-historical-unknown-wait', receipt['id'], {**receipt, **change})
                before = self.state();result = self.cli('accepted-release-input')
                self.assertEqual(result.returncode, 2)
                self.assertIn('disagrees with immutable bytes', result.stderr)
                self.assertEqual(before, self.state())

    def observer_index_redirection(self, *, clone):
        report, receipt = self.historical_observer(active=True)
        record = Path(receipt['record_path']);original = record.read_bytes();report_bytes = report.read_bytes()
        stamp = device._process_stamp(os.getpid())
        intact = self.cli('accepted-release-input')
        self.assertEqual(intact.returncode, 2);self.assertIn('still active', intact.stderr)
        with self.store.transaction() as db:
            other = self.store.save_record(db, 'device-historical-unknown-wait', 'other-observer',
                {'id': 'other-observer', 'device_id': 'other-device', 'binding': {'operation_id': 'other-operation'}})
            changed = dict(other) if clone else {**receipt, 'id': other['id']}
            self.store.put(db, 'device-historical-unknown-wait', receipt['id'], changed)
        before = self.state();result = self.cli('accepted-release-input')
        self.assertEqual(result.returncode, 2);self.assertIn('database key/index identity', result.stderr)
        self.assertEqual(before, self.state());self.assertEqual(record.read_bytes(), original)
        self.assertEqual(report.read_bytes(), report_bytes);self.assertEqual(device._process_stamp(os.getpid()), stamp)

    def test_observer_payload_id_alias_cannot_hide_known_executor(self):
        self.observer_index_redirection(clone=False)

    def test_observer_complete_payload_clone_cannot_hide_known_executor(self):
        self.observer_index_redirection(clone=True)

    def test_deleted_observer_index_cannot_hide_known_executor(self):
        report, receipt = self.historical_observer(active=True)
        original = Path(receipt['record_path']).read_bytes();report_bytes = report.read_bytes()
        intact = self.cli('accepted-release-input')
        self.assertEqual(intact.returncode, 2);self.assertIn('still active', intact.stderr)
        with self.store.transaction() as db:
            db.execute('DELETE FROM objects WHERE kind=? AND id=?', ('device-historical-unknown-wait', receipt['id']))
        before = self.state();result = self.cli('accepted-release-input')
        self.assertEqual(result.returncode, 2);self.assertIn('index/event membership', result.stderr)
        self.assertEqual(before, self.state());self.assertEqual(Path(receipt['record_path']).read_bytes(), original)
        self.assertEqual(report.read_bytes(), report_bytes)

    def test_missing_report_descendant_deletion_cannot_change_approved_history(self):
        row = self.store.get('device_attempt', 'old-attempt-0')
        stamp = device._process_stamp(os.getpid())
        row['report'] = {'known_descendants': [{'pid': os.getpid(), 'start_stamp': stamp}]}
        self.approve_fixture_history_row(row)  # Construct trusted fixture before the tested deletion.
        original_anchor = Path(self.frozen_reference['path']).read_bytes()
        intact = self.cli('accepted-release-input')
        self.assertEqual(intact.returncode, 2);self.assertIn('still active', intact.stderr)
        row = self.store.get('device_attempt', row['id']);self.assertFalse(Path(row['report_path']).exists())
        with self.store.transaction() as db:self.store.put(db, 'device_attempt', row['id'], {**row, 'report': {}})
        before = self.state();result = self.cli('accepted-release-input')
        self.assertEqual(result.returncode, 2);self.assertIn('disagrees with immutable bytes', result.stderr)
        self.assertEqual(before, self.state());self.assertEqual(device._process_stamp(os.getpid()), stamp)
        self.assertEqual(Path(self.frozen_reference['path']).read_bytes(), original_anchor)

    def test_valid_preapproved_anchor_allows_release_and_preserves_missing_reports(self):
        original = Path(self.frozen_reference['path']).read_bytes()
        report = self.prepare()
        self.assertEqual(report['authorization']['binding']['files']['approved_history']['sha256'], self.frozen_reference['sha256'])
        self.assertEqual(self.release().returncode, 0)
        self.assertEqual(Path(self.frozen_reference['path']).read_bytes(), original)
        self.assertFalse((self.root / 'missing-report-0').exists())
        self.assertTrue(self.store.get('device', accepted.DEVICE_ID)['historical_execution_unknown'])

    def test_missing_or_changed_approved_anchor_fails_closed(self):
        anchor = Path(self.frozen_reference['path']);original = anchor.read_bytes()
        for missing in (False, True):
            with self.subTest(missing=missing):
                if missing:anchor.unlink()
                else:anchor.write_bytes(original + b' ')
                before = self.state();result = self.cli('accepted-release-input')
                self.assertEqual(result.returncode, 2);self.assertEqual(before, self.state());anchor.write_bytes(original)

    def test_missing_or_changed_committed_observer_event_fails_closed(self):
        _, receipt = self.historical_observer(active=False)
        kind = 'device-historical-unknown-wait'
        with self.store.transaction() as db:
            event = dict(db.execute('SELECT * FROM events WHERE kind=?', (kind,)).fetchone())
        for payload in (None, json.dumps({'id': receipt['id'], 'record_path': '/different-record'})):
            with self.subTest(payload=payload):
                with self.store.transaction() as db:
                    if payload is None:db.execute('DELETE FROM events WHERE seq=?', (event['seq'],))
                    else:db.execute('UPDATE events SET payload=? WHERE seq=?', (payload, event['seq']))
                before = self.state();result = self.cli('accepted-release-input')
                self.assertEqual(result.returncode, 2);self.assertEqual(before, self.state())
                with self.store.transaction() as db:
                    db.execute('INSERT OR REPLACE INTO events(seq,at,kind,payload) VALUES(?,?,?,?)',
                        (event['seq'], event['at'], event['kind'], event['payload']))

    def test_rolled_back_observer_orphan_is_not_committed_membership(self):
        with self.assertRaisesRegex(RuntimeError, 'rollback'):
            with self.store.transaction() as db:
                self.store.save_record(db, 'device-historical-unknown-wait', 'orphan-observer',
                    {'id': 'orphan-observer', 'device_id': accepted.DEVICE_ID,
                     'binding': {'operation_id': self.lease['operation_id']},
                     'known_descendants': [{'pid': os.getpid(), 'start_stamp': device._process_stamp(os.getpid())}]})
                raise RuntimeError('rollback')
        self.assertTrue((self.store.runtime_dir / 'records/device-historical-unknown-wait/orphan-observer.json').exists())
        self.prepare();self.assertEqual(self.release().returncode, 0)

    def test_fresh_native_bound_report_known_descendant_is_audited(self):
        report=self.prepare()
        report['known_descendants']=[{'pid':os.getpid(),'start_stamp':device._process_stamp(os.getpid())}]
        self.report.write_text(json.dumps(report))
        native=json.loads(self.native.read_text())
        native['snapshot']['turns'][0]['items'][0]['output']['text']='ESPOCKET_DEVICE_UNKNOWN_OBSERVATION_SHA256='+digest(self.report)
        self.native.write_text(json.dumps(native));self.bind_references()
        before=self.state();result=self.release()
        self.assertEqual(result.returncode,2);self.assertIn('still active',result.stderr)
        self.assertEqual(before,self.state())


class SingleMissingAcceptedReleaseTests(unittest.TestCase):
    """New policy pins are synthetic; all real entry/lock/probe code remains."""
    def setUp(self):
        self.case = AcceptedReleaseTests()
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)
        c = self.case
        kind = 'device-historical-unknown-wait'
        self.missing = c.root / 'single-missing-report.json'
        self.identifier = 'device-historical-unknown-ef1a5b31125b4690bc88b62c5bb4eeb5'
        self.members = []
        self.reports = []
        # Recreate the historical producer input, not a hand-authored digest.
        # Only the isolated fixture's read seam supplies the prior recovery row;
        # operation/attempt reads and both token encodings use production code.
        historical_lease = {**c.lease, 'state': 'recovery', 'restore_ok': False,
            'command': {'argv': c.final['command'], 'attempt': c.final['id'],
                        'pgid': c.final['process_group']}}
        read = c.store.read
        with c.store.transaction() as db, patch.object(c.store, 'read',
                side_effect=lambda conn, kind, key: historical_lease
                if kind == 'device' and key == accepted.DEVICE_ID else read(conn, kind, key)):
            self.historical_input = device.historical_observation_input(c.store, db, accepted.DEVICE_ID)
        self.historical_binding = self.historical_input['binding']
        with c.store.transaction() as db:
            for i in range(84):
                identifier = self.identifier if i == 0 else 'fixture-observer-%03d' % i
                path = self.missing if i == 0 else c.root / ('observer-%03d.json' % i)
                value = {'observed_at': c.final['ended_at'], 'known_descendants': []}
                path.write_text(json.dumps(value))
                native = c.root / ('observer-native-%03d.json' % i)
                native.write_text(json.dumps({'fixture': i}))
                row = c.store.save_record(db, kind, identifier, {'id': identifier,
                    'device_id': accepted.DEVICE_ID, 'binding': self.historical_binding,
                    'operator_report': {**c.ref(path), 'bytes': path.stat().st_size},
                    'native': {**c.ref(native), 'bytes': native.stat().st_size}})
                event = dict(db.execute('SELECT seq,payload FROM events WHERE kind=? AND json_extract(payload,"$.id")=?',
                    (kind, identifier)).fetchone())
                self.members.append({'id': identifier, 'membership': {'seq': event['seq'], 'payload': json.loads(event['payload'])},
                    'row_sha256': device._digest(row), 'record': {**c.ref(row['record_path']), 'bytes': Path(row['record_path']).stat().st_size, 'state': 'file'},
                    'native_expected': row['native'], 'native_actual': {**row['native'], 'state': 'file'},
                    'report_expected': row['operator_report'], 'report_actual': {**row['operator_report'], 'state': 'file'}})
                if i: self.reports.append(value)
            attempts = [accepted.integration.immutable(c.store, db, 'device_attempt', i) for i in c.lease['attempts']]
        self.missing.unlink()
        self.members[0]['report_actual'] = {'path': str(self.missing), 'state': 'missing'}
        self.members.sort(key=lambda v: v['id'])
        member = next(v for v in self.members if v['id'] == self.identifier)
        command = {'argv': c.final['command'], 'attempt': c.final['id'],
            'manager_pid': c.final['process_group'], 'manager_stamp': 'Sat Oct 24 22:38:43 2026',
            'pgid': c.final['process_group'], 'process_stamp': 'Sat Oct 24 22:38:43 2026',
            'recovery': True, 'stage': 'restore', 'started_at': c.final['started_at']}
        fields = {'observed_at': c.final['ended_at'], 'known_descendants': [], 'retained_command': command}
        baseline = accepted._known_processes(attempts + self.reports)
        projection = {'not_original_report': True, 'original_report_state': 'missing',
            'original_report_reference': member['report_expected'], 'source_derived_fields': fields,
            'projection_known_processes': accepted._known_processes([fields]),
            'baseline_known_processes': baseline, 'augmented_known_processes': accepted._known_processes(attempts + self.reports + [fields]),
            'added_numeric_pids': [], 'baseline_known_pid_count': len(baseline),
            'augmented_known_pid_count': len(baseline), 'all_baseline_pids_retained': True}
        def write(name, value):
            path = c.root / name;path.write_text(json.dumps(value))
            return {**c.ref(path), 'bytes': path.stat().st_size}
        inputs = [{'id': a['id'], 'row_sha256': device._digest(a),
            'record': {**c.ref(a['record_path']), 'bytes': Path(a['record_path']).stat().st_size, 'state': 'file'},
            'known_processes': accepted._known_processes([a]), 'command': a.get('command'), 'ended_at': a.get('ended_at')}
            for a in attempts]
        self.exception = {'operation_id': c.lease['operation_id'], 'decision_id': 'accept-single-missing-observer-release-20261103-01',
            'decision': write('single-missing-decision', 'Synthetic approved single exception'),
            'member': member, 'membership': write('members84.json', self.members),
            'approved_attempts': write('attempts82.json', inputs), 'projection': write('projection.json', projection),
            'sources': {'diagnosis': write('diagnosis.json', {'fixture': 'diagnosis'}),
                'builder': write('builder.py', 'fixed fixture builder'),
                'original_module': write('original.py', 'fixed fixture module'),
                'source_native': write('source-native.jsonl', 'fixed fixture native'),
                'command_events': write('source-events.json', 'fixed fixture events'),
                'reconstruction_script': write('reconstruct.py', 'fixed fixture reconstruction'),
                'restored_current_activation': write('sibling-current.json', {'binding': self.historical_binding, 'retained_command': command}),
                'restored_http': write('sibling-http.json', {'binding': self.historical_binding, 'retained_command': command})}}
        c.policy['SINGLE_MISSING_POLICY'] = self.exception
        c.cli = self.cli

    def cli(self, action, *, extra=(), policy=None, env=None):
        c = self.case
        argv = ['--root', str(c.root), '--owner', 'main', '--coordinator-generation', '2', action,
            '--device-id', accepted.DEVICE_ID, '--token', c.lease['token'], '--generation', '1',
            '--thread-id', 'coordinator', '--operator-thread-id', 'operator', '--probe-python', sys.executable, *map(str, extra)]
        code = ("import sys;sys.path.insert(0," + repr(str(Path(device.__file__).parent)) + ");"
            "import device,device_accepted_release as a;from unittest.mock import patch;"
            "p=patch.multiple(a,create=True,**" + repr(c.policy if policy is None else policy) + ");p.start();"
            "raise SystemExit(device.main(" + repr(argv) + "))")
        return subprocess.run([sys.executable, '-B', '-c', code], capture_output=True, text=True, env=env or c.env)

    def test_single_missing_historical_producer_json_token_domain(self):
        c = self.case
        raw = hashlib.sha256(c.lease['token'].encode()).hexdigest()
        self.assertEqual(self.historical_input['token_sha256'], raw)
        self.assertEqual(self.historical_binding['token_sha256'], device._digest(c.lease['token']))
        self.assertNotEqual(self.historical_binding['token_sha256'], raw)
        result = self.cli('accepted-release-input')
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_single_missing_raw_token_domain_is_not_accepted(self):
        producer = device.historical_observation_input
        def wrong_domain(*args):
            value = producer(*args)
            value['binding']['token_sha256'] = value['token_sha256']
            return value
        fixture = SingleMissingAcceptedReleaseTests()
        try:
            with patch.object(device, 'historical_observation_input', side_effect=wrong_domain):
                fixture.setUp()
            result = fixture.denied()
            self.assertIn('approved lease token identity differs', result.stderr)
        finally:
            fixture.doCleanups()

    def test_single_missing_real_cli_release_replay_and_next_acquire(self):
        c = self.case
        collected = c.prepare()
        self.assertEqual(len(collected['authorization']['binding']['observations']), 84)
        self.assertEqual(len(collected['authorization']['binding']['history']), 82)
        before = c.state();result = c.release()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.missing.exists())
        receipt = json.loads(result.stdout)
        self.assertEqual(receipt['execution_closure'], 'unknown')
        self.assertFalse(receipt['physical_verified']);self.assertFalse(receipt['acceptance_eligible'])
        self.assertEqual(before['device_attempt'], c.state()['device_attempt'])
        self.assertEqual(json.loads(c.release().stdout), receipt)
        with patch.object(accepted, 'SINGLE_MISSING_POLICY', self.exception, create=True):
            new = c.manager.acquire(c.request)
        self.assertEqual(new['generation'], 2)
        self.assertNotEqual(new['token'], c.lease['token'])


    def denied(self, action='accepted-release-input', **kwargs):
        c = self.case;before = c.state()
        result = self.cli('accepted-release', extra=kwargs.pop('extra', c.extra), **kwargs) if action == 'release' else self.cli(action, **kwargs)
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertEqual(c.state(), before)
        return result

    def test_single_missing_wrong_decision_and_operation_denied(self):
        for field in ('decision_id', 'operation_id'):
            original = self.exception[field]
            self.exception[field] = 'wrong'
            self.denied()
            self.exception[field] = original
        path = Path(self.exception['decision']['path']);original = path.read_bytes()
        path.write_bytes(b'wrong approval');self.denied();path.write_bytes(original)

    def test_single_missing_fixed_sources_native_and_baselines_cannot_drift(self):
        refs = [self.exception[k] for k in ('membership', 'approved_attempts', 'projection')]
        refs += list(self.exception['sources'].values())
        refs += [self.exception['member']['native_expected'], self.exception['member']['record']]
        for ref in refs:
            with self.subTest(path=ref['path']):
                path = Path(ref['path']);original = path.read_bytes()
                path.write_bytes(original + b' ');self.denied();path.write_bytes(original)
                path.unlink();self.denied();path.write_bytes(original)

    def test_single_missing_report_appearance_files_directories_and_links_denied(self):
        target = self.case.root / 'target';target.write_text('file')
        for kind in ('file', 'directory', 'symlink', 'dangling'):
            with self.subTest(kind=kind):
                if kind == 'file': self.missing.write_text('new report')
                elif kind == 'directory': self.missing.mkdir()
                else: self.missing.symlink_to(target if kind == 'symlink' else self.case.root / 'absent-target')
                result = self.denied();self.assertIn('path appeared', result.stderr)
                if kind == 'directory': self.missing.rmdir()
                else: self.missing.unlink()

    def test_single_missing_other_report_loss_or_drift_denied(self):
        report = next(m for m in self.members if m['id'] != self.identifier)['report_expected']
        path = Path(report['path']);original = path.read_bytes()
        path.unlink();self.denied();path.write_bytes(original)
        path.write_text('{}');self.denied();path.write_bytes(original)

    def test_single_missing_member_and_committed_event_removal_cannot_fall_back(self):
        c = self.case;kind = 'device-historical-unknown-wait'
        with c.store.transaction() as db:
            db.execute('DELETE FROM objects WHERE kind=? AND id=?', (kind, self.identifier))
            db.execute('DELETE FROM events WHERE kind=? AND json_extract(payload,"$.id")=?', (kind, self.identifier))
        result = self.denied();self.assertIn('complete84', result.stderr)

    def test_single_missing_wrong_event_or_member_and_added_member_denied(self):
        c = self.case;kind = 'device-historical-unknown-wait'
        with c.store.transaction() as db:
            event = dict(db.execute('SELECT * FROM events WHERE kind=? AND json_extract(payload,"$.id")=?', (kind, self.identifier)).fetchone())
            db.execute('UPDATE events SET seq=? WHERE seq=?', (event['seq'] + 100000, event['seq']))
        self.denied()
        with c.store.transaction() as db:
            db.execute('UPDATE events SET seq=? WHERE seq=?', (event['seq'], event['seq'] + 100000))
            c.store.save_record(db, kind, 'extra-member', {'id': 'extra-member', 'device_id': accepted.DEVICE_ID,
                'binding': self.historical_binding})
        self.denied()

    def rewrite_projection(self, mutate):
        path = Path(self.exception['projection']['path'])
        value = json.loads(path.read_text());mutate(value)
        path.write_text(json.dumps(value))
        self.exception['projection'] = {**self.case.ref(path), 'bytes': path.stat().st_size}

    def test_single_missing_unknown_projection_fields_and_coverage_loss_denied(self):
        original = Path(self.exception['projection']['path']).read_bytes()
        mutations = [lambda p: p.update(unknown_executor={'pid': 123}),
            lambda p: p['source_derived_fields'].update(unrecognized_processes=[123]),
            lambda p: p['source_derived_fields']['retained_command'].update(unknown_pid=123),
            lambda p: p['source_derived_fields']['retained_command'].update(manager_pid=True),
            lambda p: p['source_derived_fields']['retained_command'].update(manager_stamp=None),
            lambda p: p['baseline_known_processes'].clear(),
            lambda p: p['augmented_known_processes'].clear(),
            lambda p: p['projection_known_processes'].clear(),
            lambda p: p.update(all_baseline_pids_retained=False)]
        for mutate in mutations:
            with self.subTest(mutation=mutate):
                path = Path(self.exception['projection']['path']);path.write_bytes(original)
                self.rewrite_projection(mutate);self.denied()

    def test_single_missing_source_command_mapping_mismatch_denied(self):
        key = 'restored_http';path = Path(self.exception['sources'][key]['path'])
        sibling = json.loads(path.read_text());sibling['retained_command']['argv'] = ['different.py']
        path.write_text(json.dumps(sibling))
        self.exception['sources'][key] = {**self.case.ref(path), 'bytes': path.stat().st_size}
        result = self.denied();self.assertIn('source-to-executor mapping', result.stderr)

    def test_single_missing_release_and_replay_recheck_absence_and_next_acquire(self):
        c = self.case;c.prepare();self.missing.mkdir();self.denied('release');self.missing.rmdir()
        self.assertEqual(c.release().returncode, 0)
        self.missing.symlink_to(c.root / 'dangling');self.denied('release')
        with patch.object(accepted, 'SINGLE_MISSING_POLICY', self.exception):
            with self.assertRaises(device.WorkflowError):c.manager.acquire(c.request)

    def test_single_missing_atomic_recheck_rejects_post_probe_appearance(self):
        c = self.case;c.prepare();before = c.state();probe = accepted.current_probe
        def appearance(*args):
            value = probe(*args);self.missing.mkdir();return value
        with patch.multiple(accepted, **c.policy), patch.object(accepted, 'current_probe', side_effect=appearance), patch.dict(os.environ, c.env):
            with self.assertRaisesRegex(device.WorkflowError, 'path appeared'):
                accepted.release(c.manager, accepted.DEVICE_ID, c.lease['token'], 1, 'coordinator', 'operator',
                    request_path=c.authorization, native_path=c.native, operator_report=c.report)
        self.assertEqual(c.state(), before)

    def test_single_missing_atomic_rollback_keeps_held_state_and_retry_once(self):
        c = self.case;c.prepare();before = c.state();save = c.store.save_record
        def failure(db, kind, key, payload):
            value = save(db, kind, key, payload)
            if kind == accepted.KIND: raise RuntimeError('single-missing atomic failure')
            return value
        with patch.multiple(accepted, **c.policy), patch.object(c.store, 'save_record', side_effect=failure), patch.dict(os.environ, c.env):
            with self.assertRaisesRegex(RuntimeError, 'atomic failure'):
                accepted.release(c.manager, accepted.DEVICE_ID, c.lease['token'], 1, 'coordinator', 'operator',
                    request_path=c.authorization, native_path=c.native, operator_report=c.report)
        self.assertEqual(before, c.state());result = c.release()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(c.store.list(accepted.KIND)), 1)

    def test_single_missing_wrong_tokens_generation_and_stale_native_stay_denied(self):
        c = self.case;c.prepare()
        for flag, value in [('--token', 'wrong'), ('--generation', '2'), ('--coordinator-generation', '3'),
                            ('--owner', 'wrong'), ('--thread-id', 'unbound')]:
            self.denied('release', extra=[*c.extra, flag, value])
        native = json.loads(c.native.read_text())
        native['observed_at'] = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        c.native.write_text(json.dumps(native));c.bind_references();self.denied('release')


    def approve_fixture_executor(self, changes):
        """Synthetic preapproval setup only; production never refreezes inputs."""
        c = self.case
        projected = json.loads(Path(self.exception['projection']['path']).read_text())
        command = projected['source_derived_fields']['retained_command'];command.update(changes)
        item = next(m for m in self.members if m['id'] != self.identifier)
        report_path = Path(item['report_expected']['path'])
        report = {'observed_at': c.final['ended_at'], 'manager_pid': command['manager_pid'],
            'process_group': command['pgid'], 'known_descendants': [
                {'pid': command['manager_pid'], 'start_stamp': command['manager_stamp']},
                {'pid': command['pgid'], 'start_stamp': command['process_stamp']}]}
        report_path.write_text(json.dumps(report));reference = {**c.ref(report_path), 'bytes': report_path.stat().st_size}
        with c.store.transaction() as db:
            row = c.store.read(db, 'device-historical-unknown-wait', item['id'])
            row['operator_report'] = reference
            payload = {k: v for k, v in row.items() if k not in ('record_path', 'record_sha256')}
            record = Path(row['record_path']);record.write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n')
            row['record_sha256'] = digest(record)
            c.store.put(db, 'device-historical-unknown-wait', item['id'], row)
            attempts = [accepted.integration.immutable(c.store, db, 'device_attempt', i) for i in c.lease['attempts']]
        item.update(row_sha256=device._digest(row), record={**c.ref(record), 'bytes': record.stat().st_size, 'state': 'file'},
            report_expected=reference, report_actual={**reference, 'state': 'file'})
        reports = [json.loads(Path(m['report_expected']['path']).read_text()) for m in self.members if m['id'] != self.identifier]
        def known(rows):return json.loads(json.dumps(accepted._known_processes(rows)))
        fields = projected['source_derived_fields'];baseline = known(attempts + reports)
        projected.update(baseline_known_processes=baseline, projection_known_processes=known([fields]),
            augmented_known_processes=known(attempts + reports + [fields]), baseline_known_pid_count=len(baseline),
            augmented_known_pid_count=len(baseline))
        for key, value in [('membership', self.members), ('projection', projected)]:
            path = Path(self.exception[key]['path']);path.write_text(json.dumps(value))
            self.exception[key] = {**c.ref(path), 'bytes': path.stat().st_size}
        for key in ('restored_current_activation', 'restored_http'):
            path = Path(self.exception['sources'][key]['path'])
            sibling = json.loads(path.read_text());sibling['retained_command'] = command;path.write_text(json.dumps(sibling))
            self.exception['sources'][key] = {**c.ref(path), 'bytes': path.stat().st_size}

    def test_single_missing_projected_current_pid_is_never_exempted(self):
        self.approve_fixture_executor({'manager_pid': os.getpid(), 'manager_stamp': device._process_stamp(os.getpid())})
        result = self.denied();self.assertIn('still active', result.stderr)

    def test_single_missing_projected_leaderless_group_rejected(self):
        helper = FixtureProcessIsolationTests()
        with helper.leaderless_group() as (pgid, worker):
            self.approve_fixture_executor({'pgid': pgid})
            result = self.denied();self.assertIn('group remains', result.stderr)
            self.assertIsNone(worker.poll())


    def test_single_missing_cannot_adopt_changed_row_and_matching_new_token(self):
        c = self.case
        with c.store.transaction() as db:
            row = c.store.read(db, 'device', accepted.DEVICE_ID)
            row['token'] = 'coordinated-new-token'
            c.store.put(db, 'device', accepted.DEVICE_ID, row)
        c.lease['token'] = row['token']
        result = self.denied();self.assertIn('approved lease token', result.stderr)


class FixtureProcessIsolationTests(unittest.TestCase):
    @contextlib.contextmanager
    def leaderless_group(self):
        # Both processes are our direct children, so even after the leader
        # exits we can stop and wait every process without adopting an orphan.
        leader = subprocess.Popen([sys.executable, '-B', '-c',
            "import sys;print('ready',flush=True);sys.stdin.read(1)"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, process_group=0)
        worker = None
        try:
            self.assertEqual(leader.stdout.readline().strip(), 'ready')
            worker = subprocess.Popen([sys.executable, '-B', '-c',
                "import time;print('ready',flush=True);time.sleep(60)"],
                stdout=subprocess.PIPE, text=True, process_group=leader.pid)
            self.assertEqual(worker.stdout.readline().strip(), 'ready')
            leader.stdin.close();leader.wait(timeout=5)
            self.assertIsNone(device._process_stamp(leader.pid))
            self.assertEqual(os.getpgid(worker.pid), leader.pid)
            yield leader.pid, worker
        finally:
            if leader.poll() is None:leader.terminate()
            leader.wait(timeout=5)
            if worker is not None:
                if worker.poll() is None:worker.terminate()
                worker.wait(timeout=5);worker.stdout.close()
            if not leader.stdin.closed:leader.stdin.close()
            leader.stdout.close()

    @contextlib.contextmanager
    def prepared_fixture(self, indices=None):
        case = AcceptedReleaseTests('test_history_command_state_and_operation_drift_rejected')
        def fixture_range(*args):
            return indices if indices is not None and args == (79,) else builtins.range(*args)
        try:
            # Only vary the fixture's historical indices, never production
            # process inspection. This deterministically collides the old
            # 99000+index expression with a real unrelated leaderless group.
            with patch.object(sys.modules[AcceptedReleaseTests.__module__], 'range', fixture_range, create=True):
                case.setUp()
            yield case
        finally:
            case.doCleanups()

    def test_fixture_history_ignores_unrelated_leaderless_group(self):
        with self.leaderless_group() as (pgid, worker):
            with self.prepared_fixture(builtins.range(pgid - 99000, pgid - 99000 + 79)) as case:
                case.prepare()
                self.assertIsNone(worker.poll())

    def test_real_known_leaderless_group_is_still_rejected(self):
        with self.leaderless_group() as (pgid, worker):
            with self.prepared_fixture() as case:
                row = case.store.get('device_attempt', 'old-attempt-0')
                row['process_group'] = pgid
                case.approve_fixture_history_row(row)
                before = case.state();result = case.cli('accepted-release-input')
                self.assertEqual(result.returncode, 2)
                self.assertIn('Known executor group remains', result.stderr)
                self.assertEqual(before, case.state());self.assertIsNone(worker.poll())


class HistoricalCommandSignatureTests(unittest.TestCase):
    prepared_fixture = FixtureProcessIsolationTests.prepared_fixture

    @contextlib.contextmanager
    def worker(self, root):
        script = root / 'unrelated-host-worker.py'
        script.write_text("import sys;print('ready',flush=True);sys.stdin.read(1)\n")
        process = subprocess.Popen([sys.executable, '-B', str(script)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(process.stdout.readline().strip(), 'ready')
            yield process, script
        finally:
            process.stdin.close()
            process.wait(timeout=5)
            process.stdout.close()

    def option_history(self, case, script):
        row = case.store.get('device_attempt', 'old-attempt-0')
        row['command'] = ['-B', str(script)]
        case.approve_fixture_history_row(row)
        return row

    def test_option_argv0_allows_unrelated_python_and_real_cli_release(self):
        with self.prepared_fixture() as case, self.worker(case.root) as (process, script):
            self.option_history(case, case.root / 'stopped-device-monitor.py')
            case.prepare()
            result = case.release()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIsNone(process.poll())

    def test_option_argv0_keeps_real_historical_script_rejection(self):
        with self.prepared_fixture() as case, self.worker(case.root) as (process, script):
            self.option_history(case, script)
            before = case.state();result = case.cli('accepted-release-input')
            self.assertEqual(result.returncode, 2)
            self.assertIn('Possible current device executor remains', result.stderr)
            self.assertEqual(before, case.state());self.assertIsNone(process.poll())

    def test_option_argv0_keeps_real_known_pid_rejection(self):
        with self.prepared_fixture() as case, self.worker(case.root) as (process, script):
            row = self.option_history(case, case.root / 'stopped-device-monitor.py')
            row['known_descendants'] = [{'pid': process.pid,
                'start_stamp': device._process_stamp(process.pid)}]
            case.approve_fixture_history_row(row)
            before = case.state();result = case.cli('accepted-release-input')
            self.assertEqual(result.returncode, 2)
            self.assertIn('Known descendant/executor is still active', result.stderr)
            self.assertEqual(before, case.state());self.assertIsNone(process.poll())

    def test_option_argv0_captured_guardian_uuid_and_host_python(self):
        # Faithful relevant rows from the actual passive prepare denial. Only
        # hardware/OS observations are replayed; current_probe is unchanged.
        with self.prepared_fixture() as case:
            rows = [{'command': ['-B', '/historical/stopped-device-monitor.py']}]
            commands = [
                '/Applications/CUALockScreenGuardian CC4B6B2C-1C90-49AF-89E3-B23A7F73B9FB',
                '/opt/homebrew/Python -B -m unittest discover -s /host/tests',
            ]
            for command in commands:
                observed = [
                    {'exit_code': 0, 'stderr': '', 'stdout': json.dumps(case.endpoints)},
                    {'exit_code': 0, 'stderr': '', 'stdout': '1 0 1 S init\n99999 1 99999 S ' + command + '\n'},
                    {'exit_code': 1, 'stderr': '', 'stdout': ''},
                ]
                with self.subTest(command=command), patch.object(accepted, '_run', side_effect=observed):
                    proof = accepted.current_probe(case.lease, rows, sys.executable)
                    self.assertEqual(proof['identity']['known_process_stamps'], {})

    def test_true_executable_basename_remains_a_signature(self):
        with self.prepared_fixture() as case:
            observed = [
                {'exit_code': 0, 'stderr': '', 'stdout': json.dumps(case.endpoints)},
                {'exit_code': 0, 'stderr': '', 'stdout': '1 0 1 S init\n99999 1 99999 S /runtime/device-monitor-binary --quiet\n'},
                {'exit_code': 1, 'stderr': '', 'stdout': ''},
            ]
            with patch.object(accepted, '_run', side_effect=observed), self.assertRaisesRegex(
                    device.WorkflowError, 'Possible current device executor remains'):
                accepted.current_probe(case.lease, [{'command': ['/historical/device-monitor-binary']}], sys.executable)


if __name__ == '__main__':
    unittest.main()
