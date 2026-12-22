"""Offline lease contention, subprocess fencing and immutable device evidence."""
import concurrent.futures
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / 'device.py'
spec = importlib.util.spec_from_file_location('device', SOURCE)
device = importlib.util.module_from_spec(spec)
spec.loader.exec_module(device)
Store, WorkflowError = device.Store, device.WorkflowError
try:
    PROCESS_INSPECTION_AVAILABLE = device._process_stamp(os.getpid()) is not None
except WorkflowError:
    PROCESS_INSPECTION_AVAILABLE = False


class DeviceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)
        self.store = Store(self.root)
        self.manager = device.DeviceManager(self.store, 'main', 1)
        self.request = dict(purpose='diagnostic', diagnostic_reason='Offline protocol/control fixture only', device_id='board-01', identity={'usb_serial': 'unit-a'}, port='/dev/offline-a',
            holder='device-worker', batch='batch-1', expected_image='image-a',
            candidate=self.reference('candidate.json'), profile=self.reference('profile.json'),
            data_conditions={'mode': 'preserve', 'backup': 'backup-sha', 'rollback': 'old-image-sha'},
            recovery_conditions={'final_image': 'image-a'})
        self.lease = None

    def tearDown(self):
        self.temp.cleanup()

    def reference(self, name):
        path = self.root / name
        path.write_text('{}\n')
        return {'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}

    def acquire(self):
        self.lease = self.manager.acquire(self.request)
        return self.lease

    def report(self, stage='preflight'):
        report = {'status': 'PASS', 'device_identity': self.request['identity'], 'hello_image': 'image-a',
                  'physical_verified': False}
        if stage == 'preflight':
            report.update(data_conditions_checked=True, backup_ready=True, rollback_ready=True,
                          external_port_free=True, partition_table_sha256='partition-sha',
                          deployed_artifact_sha256=self.request['candidate']['sha256'])
        if stage == 'deploy':
            report.update(deployed_artifact_sha256=self.request['candidate']['sha256'], filesystem_action='preserve')
        if stage == 'restore':
            report.update({key: True for key in device.FINAL_CHECKS})
            report['old_processes_stopped'] = True
        return report

    def command(self, stage='preflight', report=None, code=None, **kwargs):
        path = self.root / ('report-' + str(time.monotonic_ns()) + '.json')
        if code is None:
            code = "import json,os;open(os.environ['ESPOCKET_DEVICE_REPORT'],'x').write(" + repr(json.dumps(report or self.report(stage))) + ")"
        manager = kwargs.pop('manager', self.manager)
        return manager.run(self.lease['device_id'], self.lease['token'], self.lease['generation'],
            [sys.executable, '-c', code], stage=stage, report_path=path, port_check=lambda _: None, **kwargs)

    def recovery_restore(self, *, manager=None, stop_old=False):
        manager = manager or self.manager
        report = self.report('restore')
        report['hello_image'] = self.request['recovery_conditions']['final_image']
        code = ("import sys;sys.path.insert(0," + repr(str(SOURCE.parent)) + ");"
                "from device import require_managed;require_managed('/dev/offline-a',recovery_allowed=True,"
                "stages=('restore',),expected_image=" + repr(report['hello_image']) + ");"
                "import os;open(os.environ['ESPOCKET_DEVICE_REPORT'],'x').write(" + repr(json.dumps(report)) + ")")
        result = self.command('restore', code=code, manager=manager, recovery=True,
                              confirmed_stopped=True, stop_old=stop_old)
        self.assertEqual(result['status'], 'RECORDED', result.get('error'))
        return manager.recover('board-01', attempt_id=result['id'])

    def absence_fixture(self):
        lease = self.acquire()
        with self.store.transaction() as db:
            self.store.put(db, 'instruction', 'bound', {'coordinator_owner': 'main',
                'coordinator_generation': 1, 'instruction': {'target_thread_id': 'coordinator'}})
        return lease

    def wait(self, **kwargs):
        return self.manager.external_wait('board-01', self.lease['token'], 1, 'coordinator', **kwargs)

    def test_diagnostic_missing_data_conditions_records_managed_attempt(self):
        del self.request['data_conditions']
        self.acquire()
        result = self.command()
        self.assertEqual(result['status'], 'RECORDED', result.get('error'))
        self.assertEqual(result['data_conditions'], {})
        self.assertTrue(self.store.list('device_attempt'))
        self.assertEqual(self.store.list('device')[0]['data_conditions'], {})

    def test_diagnostic_request_malformed_fields_rejected_without_reservation(self):
        cases = [None, [], {'data_conditions': None}, {'data_conditions': []},
                 {'recovery_conditions': None}, {'recovery_conditions': []},
                 {'recovery_conditions': {'final_image': 1}}, {'device_id': []},
                 {'batch': {}}, {'expected_image': None}, {'diagnostic_reason': []},
                 {'candidate': {'path': [], 'sha256': 'bad'}}]
        for value in cases:
            request = {**self.request, **value} if isinstance(value, dict) else value
            with self.subTest(value=value), self.assertRaises(WorkflowError):
                self.manager.acquire(request)
            self.assertEqual(self.store.list('device'), [])
            self.assertEqual(self.store.list('operation'), [])
            self.assertEqual(self.store.list('device_attempt'), [])

    def test_acceptance_missing_data_still_rejected_before_reservation(self):
        for data in (None, {}, {'mode': 'preserve'}, {'mode': 'erase-approved', 'backup': 'a', 'rollback': 'b'}):
            request = {**self.request, 'purpose': 'acceptance'}
            if data is None:
                del request['data_conditions']
            else:
                request['data_conditions'] = data
            with self.subTest(data=data), self.assertRaises(WorkflowError):
                self.manager.acquire(request)
            self.assertEqual(self.store.list('device'), [])
            self.assertEqual(self.store.list('operation'), [])

    def test_malformed_stored_fields_rejected_before_command_or_recovery_write(self):
        self.acquire()
        for recovery in (False, True):
            for changes in ({'data_conditions': None}, {'recovery_conditions': []}, {'profile': None}):
                with self.subTest(recovery=recovery, changes=changes):
                    before = {**self.lease, **changes, 'state': 'recovery' if recovery else 'held'}
                    with self.store.transaction() as db:
                        self.store.put(db, 'device', 'board-01', before)
                    with self.assertRaises(WorkflowError):
                        self.command(recovery=recovery, confirmed_stopped=recovery)
                    self.assertEqual(self.store.list('device')[0], before)
                    self.assertEqual(self.store.list('device_attempt'), [])
                    self.assertEqual(self.store.list('operation')[0]['status'], 'active')

    def test_missing_diagnostic_data_failed_attempt_keeps_occupancy_then_recovers(self):
        del self.request['data_conditions']
        original = self.acquire()
        failed = self.command(code='raise RuntimeError("fixture failed monitor")')
        self.assertEqual(failed['status'], 'FAIL')
        self.assertIn('exit', failed['error'])
        with self.assertRaises(WorkflowError):
            self.manager.acquire(self.request)
        retained = self.store.list('device')[0]
        self.assertEqual(retained['state'], 'recovery')
        self.assertEqual(retained['token'], original['token'])
        released = self.recovery_restore()
        self.assertEqual(released['state'], 'released')
        failure = next(x for x in self.store.list('device_attempt') if x['id'] == failed['id'])
        self.assertEqual(failure['status'], 'FAIL')
        self.assertEqual(released['generation'], original['generation'])

    def test_legacy_gen7_missing_data_same_identity_recovery_continues(self):
        original = self.acquire()
        # Isolated historical fixture matches the observed pre-try failure:
        # intent exists, pgid is null, and no immutable attempt was finalized.
        legacy = {**original, 'generation': 7, 'state': 'recovery',
                  'command': {'attempt': 'legacy-pretry-failure', 'pgid': None,
                              'stage': 'monitor', 'argv': [sys.executable, '-c', 'pass']}}
        del legacy['data_conditions']
        with self.store.transaction() as db:
            self.store.put(db, 'device', 'board-01', legacy)
        self.lease = legacy
        result = self.command('monitor', recovery=True, confirmed_stopped=True)
        self.assertEqual(result['status'], 'RECORDED', result.get('error'))
        self.assertEqual(result['data_conditions'], {})
        current = self.store.list('device')[0]
        for key in ('token', 'generation', 'operation_id'):
            self.assertEqual(current[key], legacy[key])
        self.assertEqual(current['state'], 'recovery')
        abandoned = next(x for x in self.store.list('device_attempt') if x['id'] == 'legacy-pretry-failure')
        self.assertEqual(abandoned['status'], 'FAIL')
        self.assertIn('without final evidence', abandoned['error'])
        with self.assertRaises(WorkflowError):
            self.manager.acquire(self.request)
        released = self.recovery_restore()
        self.assertEqual(released['state'], 'released')
        self.assertEqual(released['generation'], 7)
        self.assertEqual(released['token'], legacy['token'])
        self.assertEqual(self.store.list('operation')[0]['status'], 'released')
        self.assertEqual(next(x for x in self.store.list('device_attempt') if x['id'] == abandoned['id']), abandoned)

    def test_malformed_command_argv_does_not_persist_intent(self):
        self.acquire()
        before = self.store.list('device')[0]
        for argv in ('not-an-argv-list', [sys.executable, None], [sys.executable, {}], [], ['']):
            with self.subTest(argv=argv), self.assertRaises(WorkflowError):
                self.manager.run('board-01', self.lease['token'], self.lease['generation'], argv,
                                 stage='preflight', report_path=self.root / 'unused-report.json',
                                 port_check=lambda _: None)
            self.assertEqual(self.store.list('device')[0], before)
            self.assertEqual(self.store.list('device_attempt'), [])

    def test_cli_acquire_normalizes_diagnostic_and_rejects_malformed(self):
        path = self.root / 'request.json'
        prefix = [sys.executable, '-B', str(SOURCE), '--root', str(self.root), '--owner', 'main',
                  '--coordinator-generation', '1', 'acquire', '--request', str(path)]
        for changes in ({'data_conditions': None}, {'purpose': 'acceptance', 'data_conditions': {}},
                        {'recovery_conditions': {'final_image': None}}):
            path.write_text(json.dumps({**self.request, **changes}))
            result = subprocess.run(prefix, capture_output=True, text=True)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertNotIn('Traceback', result.stderr)
            self.assertFalse(self.store.list('device'))
        request = {k: v for k, v in self.request.items() if k != 'data_conditions'}
        path.write_text(json.dumps(request))
        result = subprocess.run(prefix, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.lease = json.loads(result.stdout)
        self.assertEqual(self.lease['data_conditions'], {})
        # The same CLI-created lease reaches the real managed runner successfully.
        managed = self.command()
        self.assertEqual(managed['status'], 'RECORDED', managed.get('error'))

    def test_absence_wait_bounds_and_binding_fail_closed(self):
        self.absence_fixture()
        for seconds in (0, -1, 601, 1.5, True):
            with self.subTest(seconds=seconds), self.assertRaises(WorkflowError):
                self.wait(seconds=seconds)
        with self.assertRaisesRegex(WorkflowError, 'bound coordinator'):
            self.manager.external_wait('board-01', self.lease['token'], 1, 'unbound')
        with self.assertRaisesRegex(WorkflowError, 'stale'):
            self.manager.external_wait('board-01', 'bad-token', 1, 'coordinator')
        self.assertEqual(self.store.list('device-absence-wait'), [])

    def test_absence_probe_requires_actual_complete_process_and_port_results(self):
        self.absence_fixture()
        good_ports = subprocess.CompletedProcess([], 0, '[]\n', '')
        good_ps = subprocess.CompletedProcess([], 0, '1 0 1 S /sbin/launchd\n', '')
        cases = [
            (subprocess.CompletedProcess([], 1, '', 'ImportError'), good_ps),
            (subprocess.CompletedProcess([], 0, '[{"device":"new-port"}]', ''), good_ps),
            (subprocess.CompletedProcess([], 0, 'null', ''), good_ps),
            (subprocess.CompletedProcess([], 0, 'invalid', ''), good_ps),
            (good_ports, subprocess.CompletedProcess([], 1, '', 'permission denied')),
            (good_ports, subprocess.CompletedProcess([], 0, '', '')),
            (good_ports, subprocess.CompletedProcess([], 0, 'malformed', '')),
            (good_ports, subprocess.CompletedProcess([], 0, '2 1 2 S monitor /dev/offline-a', '')),
        ]
        for ports, processes in cases:
            with self.subTest(ports=ports.stdout, ps=processes.stdout), \
                    patch.object(device.subprocess, 'run', side_effect=[ports, processes]), \
                    self.assertRaises(WorkflowError):
                device._absence_probe(self.lease, sys.executable)
        with patch.object(device.subprocess, 'run', side_effect=[good_ports, good_ps]):
            proof = device._absence_probe(self.lease, sys.executable)
        self.assertEqual(proof['processes']['stdout'], good_ps.stdout)
        self.assertEqual(proof['ports']['stdout'], good_ports.stdout)
        self.assertFalse(self.store.list('device-absence-wait'))

    def test_absence_virtual_endpoint_requires_exact_provider_not_name(self):
        provider = {'usb': False, 'driver': 'com.apple.IOUserBluetoothSerialDriver',
                    'user_class': 'IOUserPseudoSerial', 'uart_name': None}
        endpoint = {'device': '/dev/cu.Bluetooth-Incoming-Port', 'vid': None, 'pid': None,
                    'serial_number': None, 'location': None, 'provider': provider}
        self.assertTrue(device._virtual_endpoint(endpoint))
        for key in ('vid', 'pid', 'serial_number', 'location'):
            with self.subTest(key=key):
                self.assertIsNone(device._virtual_endpoint({**endpoint, key: 1}))
        for replacement in (None, {}, {**provider, 'usb': True}, {**provider, 'driver': 'unknown'}):
            self.assertIsNone(device._virtual_endpoint({**endpoint, 'provider': replacement}))
        self.assertIsNone(device._virtual_endpoint({'device': '/dev/unknown'}))

    def test_absence_probe_rejects_live_manager_group_and_unknown_command(self):
        self.absence_fixture()
        ports = subprocess.CompletedProcess([], 0, '[]', '')
        for command, row in [
            ({'manager_pid': 2, 'pgid': 3, 'argv': ['specific-monitor']}, '2 1 4 S manager'),
            ({'manager_pid': 2, 'pgid': 3, 'argv': ['specific-monitor']}, '4 1 3 S child'),
            ({'manager_pid': 2, 'pgid': 3, 'argv': ['specific-monitor']}, '4 1 3 Z zombie'),
            ({'manager_pid': 2, 'pgid': None, 'argv': ['specific-monitor']}, '1 0 1 S init')]:
            with self.subTest(command=command, row=row), patch.object(device.subprocess, 'run',
                    side_effect=[ports, subprocess.CompletedProcess([], 0, row, '')]), self.assertRaises(WorkflowError):
                device._absence_probe({**self.lease, 'command': command}, sys.executable)

    @unittest.skipUnless(PROCESS_INSPECTION_AVAILABLE, 'Process inspection unavailable')
    def test_absence_wait_preserves_actual_failed_runner_immutable_attempt_shape(self):
        self.absence_fixture()
        result = self.command(code='raise SystemExit(1)')
        self.assertEqual(result['status'], 'FAIL')
        self.assertTrue(result['cleanup_ok'])
        retained = self.store.get('device', 'board-01')
        attempt = self.store.get('device_attempt', result['id'])
        device._immutable(attempt)
        self.assertEqual(attempt['command'], retained['command']['argv'])
        self.assertEqual(attempt['process_group'], retained['command']['pgid'])
        before = {kind: self.store.list(kind) for kind in ('device', 'operation', 'device_attempt')}
        with self.assertRaisesRegex(WorkflowError, 'trusted descendant closure'):
            self.wait()
        self.assertEqual(before, {kind: self.store.list(kind) for kind in before})

    def test_absence_wait_never_mutates_device_operation_or_history(self):
        self.absence_fixture()
        before = {kind: self.store.list(kind) for kind in ('device', 'operation', 'device_attempt')}
        proof = {'python': sys.executable, 'python_sha256': 'fixture-proof'}
        with patch.object(device, '_absence_probe', return_value=proof):
            first, second = self.wait(seconds=1), self.wait(seconds=600)
        self.assertNotEqual(first['id'], second['id'])
        device._immutable(first)
        self.assertFalse(first['physical_verified'])
        self.assertFalse(first['acceptance_eligible'])
        self.assertTrue(first['never_flash'])
        self.assertEqual(before, {kind: self.store.list(kind) for kind in before})

    def test_contention_is_atomic_and_never_ttl_reissued(self):
        barrier = threading.Barrier(2)
        def acquire():
            barrier.wait()
            try:
                return self.manager.acquire(self.request)['generation']
            except WorkflowError:
                return 'blocked'
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda _: acquire(), range(2)))
        self.assertCountEqual(results, [1, 'blocked'])
        with self.store.transaction() as db:
            lease = self.store.read(db, 'device', 'board-01')
            lease['updated_at'] = '1970-01-01T00:00:00Z'
            self.store.put(db, 'device', 'board-01', lease)
        with self.assertRaisesRegex(WorkflowError, 'TTL'):
            self.manager.acquire(self.request)
        self.assertEqual(len(self.store.list('operation')), 1)

    @unittest.skipUnless(PROCESS_INSPECTION_AVAILABLE, "Live subprocess tests need process-inspection permission")
    def test_preflight_restore_release_port_change_and_stale_token(self):
        first = self.acquire()
        with self.assertRaisesRegex(WorkflowError, 'Preflight'):
            self.command('screenshot')
        self.assertEqual(self.command()['status'], 'RECORDED')
        self.assertEqual(self.command('screenshot')['status'], 'RECORDED')
        with self.assertRaisesRegex(WorkflowError, 'restore'):
            self.manager.release('board-01', first['token'], 1)
        self.assertEqual(self.command('restore')['status'], 'RECORDED')
        self.manager.release('board-01', first['token'], 1)
        self.request['port'] = '/dev/offline-new'
        second = self.acquire()
        self.assertEqual(second['generation'], 2)
        self.assertEqual(len(self.store.list('device')), 1)
        with self.assertRaisesRegex(WorkflowError, 'stale'):
            self.manager.release('board-01', first['token'], 1)
        request = {**self.request, 'device_id': 'other-board'}
        with self.assertRaisesRegex(WorkflowError, 'different inventory'):
            self.manager.acquire(request)

    @unittest.skipUnless(PROCESS_INSPECTION_AVAILABLE, "Live subprocess tests need process-inspection permission")
    def test_release_preserves_immutable_managed_closure_across_reacquire(self):
        self.acquire()
        self.command()
        restored = self.command('restore')
        released = self.manager.release('board-01', self.lease['token'], 1)
        key = device.closure_id('board-01', 1)
        closure = self.store.get('device-closure', key)
        self.assertEqual(closure['lease'], released)
        self.assertEqual(closure['lease']['attempts'][-1], restored['id'])
        self.assertEqual(closure['attempts'][restored['id']], restored['record_sha256'])
        self.assertEqual(closure['operation']['status'], 'released')
        self.assertFalse(closure['physical_verified'])
        original = Path(closure['record_path']).read_bytes()
        self.acquire()
        self.assertEqual(self.lease['generation'], 2)
        self.assertEqual(self.store.get('device-closure', key), closure)
        self.assertEqual(Path(closure['record_path']).read_bytes(), original)
        self.assertIsNone(self.store.get('device-closure', device.closure_id('board-01', 2)))
        self.command(); self.command('restore')
        self.manager.release('board-01', self.lease['token'], 2)
        self.assertEqual(Path(closure['record_path']).read_bytes(), original)
        self.assertEqual(len(self.store.list('device-closure')), 2)

    @unittest.skipUnless(PROCESS_INSPECTION_AVAILABLE, "Live subprocess tests need process-inspection permission")
    def test_failed_unrestored_unknown_or_changed_report_cannot_create_closure(self):
        self.acquire(); self.command()
        with self.assertRaises(WorkflowError):
            self.manager.release('board-01', self.lease['token'], 1)
        restore = self.command('restore')
        with self.store.transaction() as db:
            lease = self.store.read(db, 'device', 'board-01')
            self.store.put(db, 'device', 'board-01', {**lease, 'historical_execution_unknown': True})
        with self.assertRaisesRegex(WorkflowError, 'UNKNOWN'):
            self.manager.release('board-01', self.lease['token'], 1)
        with self.store.transaction() as db:
            self.store.put(db, 'device', 'board-01', lease)
        Path(restore['report_path']).write_text('{"status":"PASS"}')
        with self.assertRaisesRegex(WorkflowError, 'changed'):
            self.manager.release('board-01', self.lease['token'], 1)
        self.assertEqual(self.store.list('device-closure'), [])
        failed = self.command('restore', code='raise SystemExit(7)')
        self.assertEqual(failed['status'], 'FAIL')
        with self.assertRaises(WorkflowError):
            self.manager.release('board-01', self.lease['token'], 1)
        self.assertEqual(self.store.list('device-closure'), [])
        self.assertEqual(self.store.get('device', 'board-01')['state'], 'recovery')

    @unittest.skipUnless(PROCESS_INSPECTION_AVAILABLE, "Live subprocess tests need process-inspection permission")
    def test_recover_finalization_retains_consumed_restore_and_closure(self):
        self.acquire()
        self.command(code='raise SystemExit(7)')
        recovered = self.recovery_restore()
        key = device.closure_id('board-01', 1)
        closure = self.store.get('device-closure', key)
        self.assertIsNotNone(closure, 'Successful recover must preserve finalized generation')
        recovery = self.store.get('device_attempt', recovered['attempts'][-1])
        restored = self.store.get('device_attempt', recovery['restore_attempt'])
        self.assertEqual(closure['restore_attempt'], restored['id'])
        self.assertEqual(closure['lease'], recovered)
        self.assertEqual(closure['operation']['status'], 'released')
        self.assertEqual(closure['operation']['result']['status'], 'recovered')
        self.assertEqual(closure['attempts'][restored['id']], restored['record_sha256'])
        self.assertEqual(closure['attempts'][recovery['id']], recovery['record_sha256'])
        self.assertIs(restored['recovery'], True)
        self.assertIs(restored['acceptance_eligible'], False)
        original = Path(closure['record_path']).read_bytes()
        self.acquire(); self.command(); self.command('restore')
        self.manager.release('board-01', self.lease['token'], 2)
        self.assertEqual(self.store.get('device-closure', key), closure)
        self.assertEqual(Path(closure['record_path']).read_bytes(), original)

    @unittest.skipUnless(PROCESS_INSPECTION_AVAILABLE, "Live subprocess tests need process-inspection permission")
    def test_recover_failed_restore_or_UNKNOWN_never_creates_closure(self):
        self.acquire(); self.command(code='raise SystemExit(7)')
        failed = self.command('restore', code='raise SystemExit(9)', recovery=True, confirmed_stopped=True)
        with self.assertRaises(WorkflowError):
            self.manager.recover('board-01', attempt_id=failed['id'])
        self.assertEqual(self.store.list('device-closure'), [])
        restored = self.command('restore', recovery=True, confirmed_stopped=True)
        self.assertEqual(restored['status'], 'RECORDED')
        with self.store.transaction() as db:
            lease = self.store.read(db, 'device', 'board-01')
            self.store.put(db, 'device', 'board-01', {**lease, 'historical_execution_unknown': True})
        with self.assertRaisesRegex(WorkflowError, 'UNKNOWN'):
            self.manager.recover('board-01', attempt_id=restored['id'])
        self.assertEqual(self.store.list('device-closure'), [])
        self.assertEqual(self.store.get('device', 'board-01')['state'], 'recovery')
        self.assertEqual(self.store.get('operation', lease['operation_id'])['status'], 'active')

    @unittest.skipUnless(PROCESS_INSPECTION_AVAILABLE, "Live subprocess tests need process-inspection permission")
    def test_guard_enforces_process_group_image_profile_and_owner(self):
        self.acquire()
        code = ("import sys;sys.path.insert(0," + repr(str(SOURCE.parent)) + ");from device import require_managed;"
                "require_managed('/dev/offline-a',expected_image='image-a',device_id='board-01');"
                "import json,os;open(os.environ['ESPOCKET_DEVICE_REPORT'],'x').write(" + repr(json.dumps(self.report())) + ")")
        self.assertEqual(self.command(code=code)['status'], 'RECORDED')
        with patch.dict(os.environ, {'ESPOCKET_DEVICE_ROOT': str(self.root), 'ESPOCKET_DEVICE_ID': 'board-01',
                'ESPOCKET_DEVICE_TOKEN': self.lease['token'], 'ESPOCKET_DEVICE_GENERATION': '1'}):
            with self.assertRaisesRegex(WorkflowError, 'process group'):
                device.require_managed('/dev/offline-a')
        stale = device.DeviceManager(self.store, 'main', 0)
        with self.assertRaisesRegex(WorkflowError, 'old coordinator'):
            self.command(manager=stale)
        Path(self.request['profile']['path']).write_text('changed')
        with self.assertRaisesRegex(WorkflowError, 'fingerprint'):
            self.command()

    @unittest.skipUnless(PROCESS_INSPECTION_AVAILABLE, "Live subprocess tests need process-inspection permission")
    def test_failed_command_requires_explicit_recovery_and_preserves_attempt(self):
        self.acquire()
        result = self.command(code='raise SystemExit(7)')
        self.assertEqual(result['status'], 'FAIL')
        self.assertEqual(self.store.get('device', 'board-01')['state'], 'recovery')
        with self.assertRaises(WorkflowError):
            self.manager.acquire(self.request)
        bad = self.report('restore')
        bad['cleanup_verified'] = False
        with self.assertRaisesRegex(WorkflowError, 'restore'):
            self.manager.recover('board-01', bad)
        failed_restore = self.command('restore', bad, recovery=True, confirmed_stopped=True)
        self.assertEqual(failed_restore['status'], 'FAIL')
        self.assertIn('cleanup_verified', failed_restore['error'])
        restored = self.recovery_restore()
        self.assertEqual(restored['state'], 'released')
        self.assertEqual(self.store.get('device_attempt', result['id'])['status'], 'FAIL')
        self.assertFalse(json.loads(Path(result['record_path']).read_text())['physical_verified'])
        self.assertEqual(self.acquire()['generation'], 2)

    @unittest.skipUnless(PROCESS_INSPECTION_AVAILABLE, "Live subprocess tests need process-inspection permission")
    def test_identity_disconnect_missing_report_and_fresh_fs_fail(self):
        for mode in ('identity', 'disconnect', 'report', 'fresh'):
            with self.subTest(mode=mode):
                self.acquire()
                if mode == 'fresh':
                    self.command()
                    report = self.report('deploy')
                    report['filesystem_action'] = 'fresh'
                    result = self.command('deploy', report)
                elif mode == 'identity':
                    report = self.report()
                    report['device_identity'] = {'usb_serial': 'someone-else'}
                    result = self.command(report=report)
                else:
                    result = self.command(code='raise OSError("disconnect")' if mode == 'disconnect' else 'pass')
                self.assertEqual(result['status'], 'FAIL')
                self.assertEqual(self.store.get('device', 'board-01')['state'], 'recovery')
                self.recovery_restore()

    @unittest.skipUnless(PROCESS_INSPECTION_AVAILABLE, "Live subprocess tests need process-inspection permission")
    def test_external_port_owner_is_not_killed(self):
        self.acquire()
        with patch.object(device, '_stop_group') as stop:
            result = self.manager.run('board-01', self.lease['token'], 1, [sys.executable, '-c', 'pass'],
                stage='preflight', report_path=self.root / 'external.json',
                port_check=lambda _: 'external port ownership: pid 123')
            self.assertEqual(result['status'], 'FAIL')
            self.assertIn('external port', result['error'])
            stop.assert_not_called()

    @unittest.skipUnless(PROCESS_INSPECTION_AVAILABLE, "Live subprocess tests need process-inspection permission")
    def test_parallel_commands_are_rejected_without_disturbing_owner(self):
        self.acquire()
        ready = self.root / 'ready'
        code = ("import time,pathlib,json,os;pathlib.Path(" + repr(str(ready)) + ").touch();time.sleep(.35);"
                "open(os.environ['ESPOCKET_DEVICE_REPORT'],'x').write(" + repr(json.dumps(self.report())) + ")")
        with concurrent.futures.ThreadPoolExecutor(1) as pool:
            pending = pool.submit(self.command, code=code)
            deadline = time.monotonic() + 3
            while not ready.exists() and time.monotonic() < deadline:
                time.sleep(.01)
            self.assertTrue(ready.exists())
            with self.assertRaisesRegex(WorkflowError, 'Another command'):
                self.command()
            self.assertEqual(pending.result()['status'], 'RECORDED')

    @unittest.skipUnless(PROCESS_INSPECTION_AVAILABLE, "Live subprocess tests need process-inspection permission")
    def test_leftover_child_and_cleanup_failure_require_recovery(self):
        self.acquire()
        result = self.command(code='import subprocess,sys;subprocess.Popen([sys.executable,"-c","import time;time.sleep(30)"])')
        self.assertEqual(result['status'], 'FAIL')
        self.assertIn('descendants', result['error'])
        self.assertFalse(device._group_alive(result['process_group']))
        self.recovery_restore()
        self.acquire()
        with patch.object(device, '_stop_group', return_value=False):
            result = self.command(code='raise SystemExit(4)')
        self.assertFalse(result['cleanup_ok'])
        self.assertEqual(self.store.get('device', 'board-01')['state'], 'recovery')

    @unittest.skipUnless(PROCESS_INSPECTION_AVAILABLE, "Live subprocess tests need process-inspection permission")
    def test_lease_loss_kills_old_group_and_current_coordinator_recovers(self):
        self.acquire()
        ready = self.root / 'ready'
        code = "import pathlib,time;pathlib.Path(" + repr(str(ready)) + ").touch();time.sleep(30)"
        with concurrent.futures.ThreadPoolExecutor(1) as pool:
            pending = pool.submit(self.command, code=code)
            deadline = time.monotonic() + 3
            while not ready.exists() and time.monotonic() < deadline:
                time.sleep(.01)
            self.assertTrue(ready.exists())
            with self.store.transaction() as db:
                lease = self.store.read(db, 'device', 'board-01')
                self.store.put(db, 'device', 'board-01', {**lease, 'coordinator_owner': 'next', 'coordinator_generation': 2})
            result = pending.result(timeout=4)
        self.assertEqual(result['status'], 'FAIL')
        self.assertIn('old coordinator', result['error'])
        self.assertFalse(device._group_alive(result['process_group']))
        retained = self.store.get('device', 'board-01')
        self.assertEqual(retained['state'], 'held')
        self.assertEqual(retained['coordinator_generation'], 2)
        self.assertEqual(retained['operation_id'], self.lease['operation_id'])
        current = device.DeviceManager(self.store, 'next', 2)
        self.recovery_restore(manager=current)
        self.assertEqual(self.store.get('device', 'board-01')['state'], 'released')

    @unittest.skipUnless(PROCESS_INSPECTION_AVAILABLE, "Live subprocess tests need process-inspection permission")
    def test_crashed_manager_preserves_abandoned_attempt_and_requires_stop(self):
        self.acquire()
        ready = self.root / 'crash-ready'
        code = "import pathlib,time;pathlib.Path(" + repr(str(ready)) + ").touch();time.sleep(30)"
        runner = ("import sys;sys.path.insert(0," + repr(str(SOURCE.parent)) + ");from device import DeviceManager,Store;"
                  "m=DeviceManager(Store(" + repr(str(self.root)) + "),'main',1);"
                  "m.run('board-01'," + repr(self.lease['token']) + ",1," + repr([sys.executable, '-c', code]) +
                  ",stage='preflight',report_path=" + repr(str(self.root / 'crashed.json')) + ",port_check=lambda _:None)")
        process = subprocess.Popen([sys.executable, '-c', runner])
        pgid = None
        try:
            deadline = time.monotonic() + 3
            while not ready.exists() and time.monotonic() < deadline:
                time.sleep(.01)
            self.assertTrue(ready.exists())
            lease = self.store.get('device', 'board-01')
            pgid = lease['command']['pgid']
            process.kill()
            process.wait(timeout=2)
            self.assertEqual(device.device_status(self.store)[0]['state'], 'recovery')
            with self.assertRaisesRegex(WorkflowError, 'still active'):
                self.recovery_restore()
            self.recovery_restore(stop_old=True)
            attempt = self.store.get('device_attempt', lease['command']['attempt'])
            self.assertEqual(attempt['status'], 'FAIL')
            self.assertFalse(attempt['physical_verified'])
            self.assertFalse(device._group_alive(pgid))
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=2)
            if pgid:
                device._stop_group(pgid)

    @unittest.skipUnless(PROCESS_INSPECTION_AVAILABLE, "Live subprocess tests need process-inspection permission")
    def test_native_report_bridge_preserves_evidence_limits(self):
        self.acquire()
        self.command()
        native = {'status': 'PASS', 'identity': {'image_identity': 'image-a'},
                  'identity_kind': 'test-image', 'candidate_manifest_sha256': 'fixture-manifest',
                  'artifact_sha256': self.request['candidate']['sha256'],
                  'inputType': 'synthetic-input', 'physicalInputVerified': False}
        code = ("import sys;sys.path.insert(0," + repr(str(SOURCE.parent)) + ");"
                "from device import publish_managed_report;publish_managed_report(" + repr(native) +
                ",port='/dev/offline-a',expected_image='image-a',device_id='board-01')")
        result = self.command('screenshot', code=code)
        self.assertEqual(result['status'], 'RECORDED')
        self.assertFalse(result['physical_verified'])
        self.assertFalse(result['report']['physical_verified'])
        self.assertEqual(result['report']['device_identity_source'], 'operator-inventory')
        self.assertEqual(result['report']['native_report']['inputType'], 'synthetic-input')

    @unittest.skipUnless(PROCESS_INSPECTION_AVAILABLE, "Live subprocess tests need process-inspection permission")
    def test_timeout_and_lease_state_change_cancel_process_group(self):
        for reason in ('timeout', 'recovery'):
            with self.subTest(reason=reason):
                self.acquire()
                ready = self.root / ('cancel-' + reason)
                code = "import pathlib,time;pathlib.Path(" + repr(str(ready)) + ").touch();time.sleep(30)"
                if reason == 'timeout':
                    result = self.command(code=code, timeout=.1)
                else:
                    with concurrent.futures.ThreadPoolExecutor(1) as pool:
                        pending = pool.submit(self.command, code=code)
                        deadline = time.monotonic() + 3
                        while not ready.exists() and time.monotonic() < deadline:
                            time.sleep(.01)
                        self.assertTrue(ready.exists())
                        with self.store.transaction() as db:
                            lease = self.store.read(db, 'device', 'board-01')
                            self.store.put(db, 'device', 'board-01', {**lease, 'state': 'recovery'})
                        result = pending.result(timeout=3)
                self.assertEqual(result['status'], 'FAIL')
                self.assertIn('timed out' if reason == 'timeout' else 'recovery handling', result['error'])
                self.assertFalse(device._group_alive(result['process_group']))
                self.assertEqual(self.store.get('device', 'board-01')['state'], 'recovery')
                self.recovery_restore()

    @unittest.skipUnless(PROCESS_INSPECTION_AVAILABLE, "Live subprocess tests need process-inspection permission")
    def test_parallel_descendants_cannot_copy_one_connection_token(self):
        self.acquire()
        ready = self.root / 'connection-ready'
        child = ("import sys,time,pathlib;sys.path.insert(0," + repr(str(SOURCE.parent)) + ");"
                 "from device import require_managed;require_managed('/dev/offline-a');"
                 "pathlib.Path(" + repr(str(ready)) + ").touch();time.sleep(.3)")
        second = ("import sys;sys.path.insert(0," + repr(str(SOURCE.parent)) + ");"
                  "from device import require_managed;require_managed('/dev/offline-a')")
        code = ("import subprocess,sys,pathlib,time,os;"
                "first=subprocess.Popen([sys.executable,'-c'," + repr(child) + "]);"
                "deadline=time.monotonic()+2;"
                "exec(\"while not pathlib.Path(" + repr(str(ready)) + ").exists() and time.monotonic()<deadline: time.sleep(.01)\");"
                "result=subprocess.run([sys.executable,'-c'," + repr(second) + "],capture_output=True,text=True);"
                "assert result.returncode and 'already holds the managed serial connection' in result.stderr,result.stderr;"
                "assert first.wait()==0;open(os.environ['ESPOCKET_DEVICE_REPORT'],'x').write(" + repr(json.dumps(self.report())) + ")")
        result = self.command(code=code)
        self.assertEqual(result['status'], 'RECORDED', result.get('error'))

    def test_single_physical_device_capacity_and_unknown_process_state(self):
        self.acquire()
        another = {**self.request, 'device_id': 'board-02', 'identity': {'usb_serial': 'unit-b'}, 'port': '/dev/other'}
        with self.assertRaisesRegex(WorkflowError, 'Only one physical device'):
            self.manager.acquire(another)
        with patch.object(device.subprocess, 'run', side_effect=PermissionError('ps denied')):
            self.assertTrue(device._group_alive(99999))
            with self.assertRaisesRegex(WorkflowError, 'inspection unavailable'):
                device._process_stamp(99999)
            with self.store.transaction() as db:
                lease = self.store.read(db, 'device', 'board-01')
                lease['command'] = {'manager_pid': 99999, 'manager_stamp': 'old'}
                self.store.put(db, 'device', 'board-01', lease)
            projected = device.device_status(self.store)[0]
            self.assertEqual(projected['state'], 'recovery')
            self.assertIn('unavailable', projected['recovery_reason'])
        self.assertEqual(self.store.get('device', 'board-01')['state'], 'held')

    @unittest.skipUnless(PROCESS_INSPECTION_AVAILABLE, "Live subprocess tests need process-inspection permission")
    def test_recovery_restore_retains_lease_and_operation_until_consumed(self):
        first = self.acquire()
        failed = self.command(code='raise SystemExit(9)')
        ready = self.root / 'recovery-ready'
        report = self.report('restore')
        code = ("import sys,time,pathlib;sys.path.insert(0," + repr(str(SOURCE.parent)) + ");"
                "from device import require_managed;require_managed('/dev/offline-a',recovery_allowed=True,stages=('restore',));"
                "pathlib.Path(" + repr(str(ready)) + ").touch();time.sleep(.25);"
                "import os;open(os.environ['ESPOCKET_DEVICE_REPORT'],'x').write(" + repr(json.dumps(report)) + ")")
        with concurrent.futures.ThreadPoolExecutor(1) as pool:
            pending = pool.submit(self.command, 'restore', code=code, recovery=True, confirmed_stopped=True)
            deadline = time.monotonic() + 3
            while not ready.exists() and time.monotonic() < deadline:
                time.sleep(.01)
            self.assertTrue(ready.exists())
            active = self.store.get('device', 'board-01')
            self.assertEqual(active['state'], 'recovery')
            self.assertEqual((active['token'], active['generation'], active['operation_id']),
                             (first['token'], first['generation'], first['operation_id']))
            self.assertEqual(self.store.get('operation', first['operation_id'])['status'], 'active')
            with self.assertRaises(WorkflowError):
                self.manager.acquire(self.request)
            result = pending.result(timeout=3)
        self.assertEqual(result['status'], 'RECORDED', result.get('error'))
        self.assertFalse(result['acceptance_eligible'])
        self.assertEqual(self.store.get('device', 'board-01')['state'], 'recovery')
        with self.assertRaises(WorkflowError):
            self.manager.recover('board-01', report)
        stale = device.DeviceManager(self.store, 'other', first['coordinator_generation'])
        with self.assertRaisesRegex(WorkflowError, 'stale'):
            stale.recover('board-01', attempt_id=result['id'])
        restored = self.manager.recover('board-01', attempt_id=result['id'])
        self.assertEqual(restored['state'], 'released')
        self.assertEqual(self.store.get('operation', first['operation_id'])['status'], 'released')
        self.assertEqual(self.store.get('device_attempt', failed['id'])['status'], 'FAIL')

    @unittest.skipUnless(PROCESS_INSPECTION_AVAILABLE, "Live subprocess tests need process-inspection permission")
    def test_recovery_requires_opt_in_stage_stop_confirmation_and_current_fence(self):
        self.acquire()
        self.command(code='raise SystemExit(3)')
        Path(self.request['candidate']['path']).unlink()
        Path(self.request['profile']['path']).write_text('old input changed')
        with self.assertRaisesRegex(WorkflowError, 'Confirm old executors'):
            self.command('restore', recovery=True)
        for stage in ('deploy', 'test', 'manual', 'screenshot'):
            with self.assertRaisesRegex(WorkflowError, 'only allow'):
                self.command(stage, recovery=True, confirmed_stopped=True)
        for owner, generation in (('main', 0), ('other', 1)):
            stale = device.DeviceManager(self.store, owner, generation)
            with self.subTest(owner=owner, generation=generation), self.assertRaisesRegex(WorkflowError, 'stale'):
                self.command('restore', recovery=True, confirmed_stopped=True, manager=stale)
        denied = ("import sys;sys.path.insert(0," + repr(str(SOURCE.parent)) + ");"
                  "from device import require_managed;require_managed('/dev/offline-a')")
        result = self.command('monitor', code=denied, recovery=True, confirmed_stopped=True)
        self.assertEqual(result['status'], 'FAIL')
        observed = self.report('monitor')
        observed['hello_image'] = 'observed-old-image'
        allowed = ("import sys;sys.path.insert(0," + repr(str(SOURCE.parent)) + ");"
                   "from device import require_managed;require_managed('/dev/offline-a',recovery_allowed=True,stages=('monitor',));"
                   "import os;open(os.environ['ESPOCKET_DEVICE_REPORT'],'x').write(" + repr(json.dumps(observed)) + ")")
        result = self.command('monitor', code=allowed, recovery=True, confirmed_stopped=True)
        self.assertEqual(result['status'], 'RECORDED', result.get('error'))
        with self.assertRaisesRegex(WorkflowError, 'restore attempt'):
            self.manager.recover('board-01', attempt_id=result['id'])
        # Corruption/missing candidate inputs must not prevent restoring baseline.
        self.assertEqual(self.recovery_restore()['state'], 'released')

    @unittest.skipUnless(PROCESS_INSPECTION_AVAILABLE, "Live subprocess tests need process-inspection permission")
    def test_recovery_report_tampering_never_releases_reservation(self):
        first = self.acquire()
        self.command(code='raise SystemExit(2)')
        result = self.command('restore', recovery=True, confirmed_stopped=True)
        self.assertEqual(result['status'], 'RECORDED')
        report = Path(result['report_path'])
        report.write_text(json.dumps({**self.report('restore'), 'hello_image': 'forged'}))
        with self.assertRaisesRegex(WorkflowError, 'fingerprint'):
            self.manager.recover('board-01', attempt_id=result['id'])
        self.assertEqual(self.store.get('device', 'board-01')['state'], 'recovery')
        self.assertEqual(self.store.get('operation', first['operation_id'])['status'], 'active')
        self.assertEqual(self.recovery_restore()['state'], 'released')

    def acceptance_request(self, data_conditions=None, *, closure=None, include_closure=True):
        # Small archive fixture tests the gate; it does not run IDF or hardware.
        import integration
        directory = self.root / 'archive'
        directory.mkdir()
        snapshot = {'schema_version': 1, 'status': 'prepared', 'product_files': {'fixture': 'offline'}}
        fingerprint = hashlib.sha256(json.dumps(snapshot, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        snapshot['input_fingerprint'] = fingerprint
        files = {'configuration/sdkconfig': b'CONFIG_TEST=y', 'configuration/dependencies.lock': b'lock',
                 'flasher_args.json': b'{"flash_files":{"0x10000":"app.bin"}}', 'flash_args': b'0x10000 app.bin',
                 'project_description.json': b'{"project_name":"fixture"}', 'fixture.elf': b'offline ELF',
                 'inputs/input-snapshot.json': json.dumps(snapshot).encode(),
                 'inputs/sdkconfig.original': b'CONFIG_TEST=y', 'app.bin': b'offline firmware fixture'}
        manifest = {'schema_version': 1, 'status': 'built_candidate', 'image_kind': 'product_candidate', 'deployed': False,
                    'physical_validation': False, 'reliability_fixture': None, 'patch_set': 'production', 'input_fingerprint': fingerprint,
                    'extensions': {'profile': 'standalone', 'count': 0, 'redistributable': True},
                    'flash_files': {'0x10000': 'app.bin'}, 'artifacts': {}}
        for name, content in files.items():
            target = directory / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            manifest['artifacts'][name] = {'bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest()}
        manifest['image_identity'] = hashlib.sha256(json.dumps(
            {key: manifest.get(key) for key in ('image_kind', 'input_fingerprint', 'patch_set', 'reliability_fixture')},
            sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        (directory / 'manifest.json').write_text(json.dumps(manifest))
        candidate = integration.candidate_manifest(directory)
        profile = Path(self.request['profile']['path'])
        profile_snapshot = self.root / 'frozen-profile'
        profile_snapshot.write_bytes(profile.read_bytes())
        config = directory / 'inputs/sdkconfig.original'
        item = lambda path, frozen: {'path': str(path), 'snapshot_path': str(frozen),
            'sha256': hashlib.sha256(frozen.read_bytes()).hexdigest(), 'bytes': frozen.stat().st_size}
        log = self.root / 'build.log'
        log.write_text('Offline fixture; no IDF execution claim.\n')
        if data_conditions is None:
            data_conditions = self.request['data_conditions']
        batch = {'id': 'batch-fixture', 'status': 'frozen',
                 'commit': 'fixed-commit', 'configuration': [item(config, config)],
                 'profiles': [item(profile, profile_snapshot)], 'data': data_conditions}
        if include_closure:
            batch['closure'] = closure if closure is not None else {
                'kind': 'vertical-slice', 'scope': ['offline-fixture'],
                'behavior': 'The fixture reaches its managed device entry point',
                'automated_acceptance': ['The runner verifies the candidate image'],
                'failure_paths': ['A failed hello retains recovery'],
                'rollback': 'Restore baseline and preserve user data', 'human_boundary': [],
            }
        with self.store.transaction() as db:
            self.store.save_record(db, 'batch', 'batch-fixture', batch)
            self.store.save_record(db, 'build', 'build-fixture', {'id': 'build-fixture', 'batch_id': 'batch-fixture',
                'commit': 'fixed-commit', 'status': 'built_candidate', 'patch_set': 'production', 'candidate': candidate,
                'results': [{'exit_code': 0, 'log_path': str(log), 'log_sha256': hashlib.sha256(log.read_bytes()).hexdigest()}]})
        return {**self.request, 'purpose': 'acceptance', 'batch': 'batch-fixture', 'build_id': 'build-fixture',
                'data_conditions': data_conditions,
                'candidate': {'path': str(directory / 'app.bin'), 'sha256': manifest['artifacts']['app.bin']['sha256']},
                'expected_image': manifest['artifacts']['fixture.elf']['sha256'][:9]}

    def test_screenshot_guard_requires_the_immutable_build_for_the_verified_lease(self):
        request = self.acceptance_request()
        lease = self.manager.acquire(request)
        with self.store.transaction() as db:
            current = self.store.read(db, 'device', 'board-01')
            current.update(candidate_verified=True, command={'stage': 'screenshot', 'pgid': os.getpgrp()})
            self.store.put(db, 'device', 'board-01', current)
            build = self.store.read(db, 'build', request['build_id'])
        env = {'ESPOCKET_DEVICE_ROOT': str(self.root), 'ESPOCKET_DEVICE_ID': 'board-01',
               'ESPOCKET_DEVICE_TOKEN': lease['token'], 'ESPOCKET_DEVICE_GENERATION': str(lease['generation'])}
        with patch.dict(os.environ, env), patch.object(device, '_CONNECTIONS', {}):
            candidate = build['candidate']
            args = {'expected_image': request['expected_image'], 'stages': ('screenshot',)}
            for field in ('manifest_sha256', 'input_fingerprint', 'artifacts'):
                with self.subTest(field=field), self.assertRaisesRegex(WorkflowError, 'immutable build'):
                    device.require_managed(request['port'], screenshot_candidate={**candidate, field: None}, **args)
            try:
                self.assertEqual(device.require_managed(request['port'], screenshot_candidate=candidate,
                                                        **args)['build_id'], request['build_id'])
            finally:
                for stream in device._CONNECTIONS.values():
                    stream.close()

    def test_acceptance_binds_build_manifest_profile_configuration_and_data(self):
        request = self.acceptance_request()
        wrong = self.reference('unfrozen-profile.json')
        with self.assertRaisesRegex(WorkflowError, 'Profile'):
            self.manager.acquire({**request, 'profile': wrong})
        with self.assertRaisesRegex(WorkflowError, 'hello'):
            self.manager.acquire({**request, 'expected_image': 'arbitrary-image'})
        with self.assertRaisesRegex(WorkflowError, 'Data conditions'):
            self.manager.acquire({**request, 'data_conditions': {**request['data_conditions'], 'backup': 'other'}})
        result = self.manager.acquire(request)
        self.assertEqual(result['purpose'], 'acceptance')
        self.assertFalse(result['physical_verified'])

    def test_acceptance_reports_require_product_candidate_identity(self):
        request = self.acceptance_request()
        lease = self.manager.acquire(request)
        valid = {'status': 'PASS', 'device_identity': request['identity'],
                 'data_conditions_checked': True, 'backup_ready': True,
                 'rollback_ready': True, 'external_port_free': True,
                 'hello_image': request['expected_image'],
                 'partition_table_sha256': 'partition-sha',
                 'deployed_artifact_sha256': request['candidate']['sha256'],
                 'identity_kind': 'product-candidate',
                 'candidate_manifest_sha256': lease['candidate_manifest_sha256'],
                 'artifact_sha256': request['candidate']['sha256']}
        for update in ({'identity_kind': None}, {'identity_kind': 'test-image'},
                       {'candidate_manifest_sha256': 'wrong'}, {'artifact_sha256': 'wrong'}):
            with self.subTest(update=update):
                with self.assertRaisesRegex(WorkflowError, 'Product Candidate'):
                    device.DeviceManager._report(lease, 'preflight', {**valid, **update})
        device.DeviceManager._report(lease, 'preflight', valid)
        self.assertTrue(lease['preflight_ok'])

    def test_acceptance_requires_built_batch_and_diagnostic_cannot_accept(self):
        request = {**self.request, 'purpose': 'acceptance'}
        with self.assertRaises(WorkflowError):
            self.manager.acquire(request)
        self.acquire()
        for stage in ('test', 'manual'):
            with self.assertRaisesRegex(WorkflowError, 'Diagnostic'):
                self.command(stage)

    def test_acceptance_rejects_legacy_batch_without_mutation(self):
        request = self.acceptance_request(include_closure=False)
        before = self.promotion_snapshot()
        with self.assertRaisesRegex(WorkflowError, 'Closed-slice metadata is required'):
            self.manager.acquire(request)
        self.assertEqual(self.promotion_snapshot(), before)
        self.assertFalse(self.store.list('device'))
        self.assertFalse(self.store.list('operation'))

    def test_acceptance_rejects_incomplete_batch_without_mutation(self):
        request = self.acceptance_request(closure={'kind': 'vertical-slice'})
        before = self.promotion_snapshot()
        with self.assertRaisesRegex(WorkflowError, 'closed-slice scope'):
            self.manager.acquire(request)
        self.assertEqual(self.promotion_snapshot(), before)

    def test_recovery_promotion_rejects_legacy_batch_without_mutation(self):
        lease, acceptance, backup, verify = self.promotion_fixture(include_closure=False)
        self.assert_promotion_rejected(lease, acceptance, backup, verify,
            'Closed-slice metadata is required before freezing or acceptance')

    def test_recovery_promotion_rejects_missing_human_boundary_without_mutation(self):
        lease, acceptance, backup, verify = self.promotion_fixture(closure={
            'kind': 'vertical-slice', 'scope': ['offline-fixture'], 'behavior': 'Visible result',
            'automated_acceptance': ['Host assertion'], 'failure_paths': ['Recovery retained'],
            'rollback': 'Restore baseline'})
        self.assert_promotion_rejected(lease, acceptance, backup, verify,
            'Closed-slice human_boundary must be an explicit list of text')

    def promotion_fixture(self, *, readback=b'flash-image' * 128, verify_fields=None, omit_verify_fields=(),
                          closure=None, include_closure=True, frozen_data=None, aliased_evidence=False):
        if frozen_data is None:
            frozen_data = {"device_preconditions": {"partition": "fixed"},
                           "filesystem": {"mode": "migrate", "preserve": True},
                           "rollback": {"identity": "full-flash"}}
        acceptance = self.acceptance_request(frozen_data, closure=closure, include_closure=include_closure)
        diagnostic = {**self.request, 'data_conditions': {'legacy_placeholder': True}}
        lease = self.manager.acquire(diagnostic)
        with self.store.transaction() as db:
            lease = self.store.read(db, 'device', 'board-01')
            lease['state'] = 'recovery'
            # Prior failed attempts remain immutable evidence after rejection or promotion.
            self.store.save_record(db, 'device_attempt', 'prior-failed-attempt',
                {'id': 'prior-failed-attempt', 'status': 'FAILED', 'error': 'old boot failure'})
            lease['attempts'].append('prior-failed-attempt')
            self.store.put(db, 'device', 'board-01', lease)
        evidence = []
        for kind, content in (('backup', b'flash-image' * 128), ('verify', readback)):
            image = self.root / (kind + '-full-flash.bin')
            if aliased_evidence:
                (self.root / 'evidence-alias').mkdir(exist_ok=True)
                image = self.root / 'evidence-alias' / '..' / image.name
            image.write_bytes(content)
            item = {'device_id': 'board-01', 'lease_generation': lease['generation'],
                    'coordinator_generation': 1, 'cleanup_ok': True, 'bytes': len(content),
                    'sha256': hashlib.sha256(content).hexdigest(), 'path': str(image),
                    'kind': kind, 'attempt_id': kind + '-attempt'}
            if kind == 'verify':
                item.update(digest_matched=True, backup_sha256=evidence[0]['sha256'],
                            backup_bytes=evidence[0]['bytes'])
                item.update(verify_fields or {})
                for key in omit_verify_fields:
                    item.pop(key)
            report_path = self.root / (kind + '-report.json')
            report_path.write_text(json.dumps(item))
            with self.store.transaction() as db:
                self.store.save_record(db, 'device_attempt', item['attempt_id'],
                    {**item, 'id': item['attempt_id'], 'stage': kind, 'status': 'RECORDED',
                     'recovery': True, 'exit_code': 0, 'report': item, 'report_path': str(report_path),
                     'report_sha256': hashlib.sha256(report_path.read_bytes()).hexdigest()})
                current = self.store.read(db, 'device', 'board-01')
                current['attempts'].append(item['attempt_id'])
                self.store.put(db, 'device', 'board-01', current)
            evidence.append(item)
        backup, verify = evidence
        migration = self.root / 'migration-manifest.json'
        migration.write_text('{"retained":231,"updated":5,"invalidated":6}\n')
        runtime = {'mode': 'migrate', 'backup': backup['sha256'], 'readback': verify['sha256'],
                   'rollback': backup['sha256'], 'migration_manifest': {
                       'path': str(migration), 'sha256': hashlib.sha256(migration.read_bytes()).hexdigest()}}
        request = {**acceptance, 'partition': {'factory': '0x60000', 'littlefs': '0xe60000'},
                   'runtime_data_conditions': runtime,
                   'recovery_conditions': {'final_image': acceptance['expected_image']}}
        return self.store.get('device', 'board-01'), request, backup, verify

    def promotion_snapshot(self):
        # Compare the entire isolated database, including token/generation,
        # active operation, attempts and events, plus immutable evidence bytes.
        with self.store.transaction() as db:
            database = '\n'.join(db.iterdump())
        files = {str(path.relative_to(self.root)): path.read_bytes()
                 for path in self.root.rglob('*') if path.is_file()
                 and path.suffix in ('.json', '.bin') and '.git' not in path.parts}
        return database, files

    def assert_promotion_rejected(self, lease, request, backup, verify, message):
        before = self.promotion_snapshot()
        with self.assertRaises(WorkflowError) as raised:
            self.manager.transition_to_acceptance('board-01', lease['token'], lease['generation'],
                request, backup=backup, verify=verify)
        self.assertEqual(str(raised.exception), message)
        self.assertEqual(self.promotion_snapshot(), before)

    def test_diagnostic_recovery_promotes_with_real_backup_verify_and_migration(self):
        lease, acceptance, backup, verify = self.promotion_fixture()
        self.assertNotEqual(backup['attempt_id'], verify['attempt_id'])
        self.assertNotEqual(backup['path'], verify['path'])
        self.assertEqual(backup['sha256'], verify['sha256'])
        original_operation = self.store.get('operation', lease['operation_id'])
        prior_failure = self.store.get('device_attempt', 'prior-failed-attempt')
        promoted = self.manager.transition_to_acceptance(
            'board-01', lease['token'], lease['generation'], acceptance, backup=backup, verify=verify)
        self.assertEqual(promoted['purpose'], 'acceptance')
        for key in ('token', 'generation', 'operation_id', 'attempts'):
            self.assertEqual(promoted[key], lease[key])
        self.assertEqual(self.store.get('operation', lease['operation_id']), original_operation)
        self.assertEqual(self.store.get('device_attempt', 'prior-failed-attempt'), prior_failure)
        self.assertEqual(promoted['runtime_data_conditions']['mode'], 'migrate')
        self.assertEqual(promoted['data_conditions'], acceptance['data_conditions'])
        self.assertFalse(promoted['restore_ok'])
        with self.store.transaction() as db:
            ordinary = self.manager._lease(db, 'board-01', lease['token'], lease['generation'])
        self.assertEqual(ordinary['state'], 'held')
        preflight = {'status': 'PASS', 'device_identity': acceptance['identity'],
                     'identity_kind': 'product-candidate',
                     'candidate_manifest_sha256': promoted['candidate_manifest_sha256'],
                     'artifact_sha256': promoted['candidate_artifact_sha256'],
                     'bootloader_identity': 'bootloader-fixed',
                     'partition_table_sha256': 'partition-fixed', 'backup_sha256': backup['sha256'],
                     'readback_sha256': verify['sha256']}
        with self.store.transaction() as db:
            current = self.store.read(db, 'device', 'board-01')
            device.DeviceManager._report(current, 'preflight', preflight)
            self.store.put(db, 'device', 'board-01', current)
            self.assertTrue(current['preflight_ok'])
            self.assertFalse(current['candidate_verified'])
            with self.assertRaisesRegex(WorkflowError, '^Deployment hello/artifact fingerprint mismatch$'):
                device.DeviceManager._report(current, 'deploy',
                    {'status': 'PASS', 'device_identity': acceptance['identity'],
                     'identity_kind': 'product-candidate',
                     'candidate_manifest_sha256': current['candidate_manifest_sha256'],
                     'artifact_sha256': current['candidate_artifact_sha256'],
                     'hello_image': 'old-image', 'deployed_artifact_sha256': acceptance['candidate']['sha256'],
                     'filesystem_action': 'migrate'})

    def promoted_runtime_fixture(self, mode='preserve'):
        frozen_data = {'mode': 'preserve-current-user-data', 'littlefs': 'Retain live LittleFS and NVS'}
        lease, request, backup, verify = self.promotion_fixture(
            frozen_data=frozen_data if mode == 'preserve' else None, aliased_evidence=True)
        request['runtime_data_conditions']['mode'] = mode
        request['recovery_conditions'] = self.request['recovery_conditions']
        self.lease = self.manager.transition_to_acceptance(
            'board-01', lease['token'], lease['generation'], request, backup=backup, verify=verify)
        return request, backup, verify

    def test_promoted_frozen_data_runs_real_preflight_deploy_and_test(self):
        self.run_promoted_stages('preserve')

    def test_promoted_migration_runs_real_preflight_deploy_and_test(self):
        self.run_promoted_stages('migrate')

    def test_promoted_recovery_reads_and_restore_keep_frozen_data_and_occupancy(self):
        request, backup, verify = self.promoted_runtime_fixture()
        for item in (backup, verify, request['candidate'], request['profile']):
            Path(item['path']).unlink()
        self.run_promoted_recovery(request, backup, verify)

    def test_promoted_recovery_cannot_release_unknown_history(self):
        request, backup, verify = self.promoted_runtime_fixture()
        with self.store.transaction() as db:
            current = self.store.read(db, 'device', 'board-01')
            current['historical_execution_unknown'] = True
            self.store.put(db, 'device', 'board-01', current)
        restore = self.run_promoted_recovery(request, backup, verify)
        before = self.promotion_snapshot()
        with self.assertRaisesRegex(WorkflowError, 'Historical execution remains UNKNOWN'):
            self.manager.recover('board-01', attempt_id=restore['id'])
        self.assertEqual(self.promotion_snapshot(), before)

    def run_promoted_recovery(self, request, backup, verify):
        image = request['recovery_conditions']['final_image']
        for stage in ('monitor', 'backup', 'verify', 'restore'):
            report = {'status': 'PASS', 'device_identity': request['identity'], 'hello_image': image}
            if stage in ('backup', 'verify'):
                report.update(partition_table_sha256='partition-fixed', backup_sha256=backup['sha256'],
                              backup_bytes=backup['bytes'], readback_sha256=verify['sha256'],
                              digest_matched=True)
            if stage == 'restore':
                report.update({key: True for key in device.FINAL_CHECKS})
            code = ("import json,os,sys;sys.path.insert(0," + repr(str(SOURCE.parent)) + ");"
                    "from device import require_managed;lease=require_managed('/dev/offline-a',"
                    "expected_image=" + repr(image) + ",stages=(" + repr(stage) + ",),recovery_allowed=True);"
                    "assert lease['data_conditions']==" + repr(request['data_conditions']) + ";"
                    "open(os.environ['ESPOCKET_DEVICE_REPORT'],'x').write(" + repr(json.dumps(report)) + ")")
            result = self.command(stage, report, code=code, recovery=True, confirmed_stopped=True)
            self.assertEqual(result['status'], 'RECORDED')
            current = self.store.get('device', 'board-01')
            self.assertEqual(current['state'], 'recovery')
            self.assertEqual(current['data_conditions'], request['data_conditions'])
            for key in ('token', 'generation', 'operation_id'):
                self.assertEqual(current[key], self.lease[key])
            self.assertEqual(self.store.get('operation', current['operation_id'])['status'], 'active')
        self.assertTrue(current['restore_ok'])
        return result

    def test_promoted_recovery_retains_token_generation_and_stopped_executor_fences(self):
        self.promoted_runtime_fixture()
        for token, generation, confirmed, message in (
                ('wrong-token', self.lease['generation'], True, 'existing unreleased token/generation'),
                (self.lease['token'], 99, True, 'existing unreleased token/generation'),
                (self.lease['token'], self.lease['generation'], False, 'Confirm old executors stopped')):
            with self.subTest(token=token, generation=generation, confirmed=confirmed):
                before = self.promotion_snapshot()
                with self.assertRaisesRegex(WorkflowError, message):
                    self.manager.run('board-01', token, generation, [sys.executable, '-c', 'pass'],
                        stage='monitor', recovery=True, confirmed_stopped=confirmed,
                        report_path=self.root / 'must-not-exist.json', port_check=lambda _: None)
                self.assertEqual(self.promotion_snapshot(), before)
        with self.store.transaction() as db:
            current = self.store.read(db, 'device', 'board-01')
            current['command'] = {'attempt': 'unknown-active', 'pgid': 999999}
            self.store.put(db, 'device', 'board-01', current)
        before = self.promotion_snapshot()
        with patch.object(device, '_group_alive', return_value=True):
            with self.assertRaisesRegex(WorkflowError, 'Old process group is still active'):
                self.command('monitor', recovery=True, confirmed_stopped=True)
        self.assertEqual(self.promotion_snapshot(), before)

    def run_promoted_stages(self, mode):
        request, backup, verify = self.promoted_runtime_fixture(mode)
        frozen_data = request['data_conditions']
        for stage, report in (
                ('preflight', {'bootloader_identity': 'bootloader-fixed',
                               'partition_table_sha256': 'partition-fixed',
                               'backup_sha256': backup['sha256'], 'readback_sha256': verify['sha256']}),
                ('deploy', {'hello_image': request['expected_image'],
                            'deployed_artifact_sha256': request['candidate']['sha256'],
                            'filesystem_action': mode}),
                ('test', {'hello_image': request['expected_image']})):
            report.update(status='PASS', device_identity=request['identity'],
                         identity_kind='product-candidate',
                         candidate_manifest_sha256=self.lease['candidate_manifest_sha256'],
                         artifact_sha256=self.lease['candidate_artifact_sha256'])
            code = ("import json,os,sys;sys.path.insert(0," + repr(str(SOURCE.parent)) + ");"
                    "from device import require_managed;lease=require_managed('/dev/offline-a',"
                    "expected_image=" + repr(request['expected_image']) + ",stages=(" + repr(stage) + ",));"
                    "assert lease['data_conditions']==" + repr(frozen_data) + ";"
                    "assert lease['runtime_data_conditions']['mode']==" + repr(mode) + ";"
                    "open(os.environ['ESPOCKET_DEVICE_REPORT'],'x').write(" + repr(json.dumps(report)) + ")")
            result = self.command(stage, report, code=code)
            self.assertEqual(result['status'], 'RECORDED')
            self.assertEqual(result['returncode'], 0)
            current = self.store.get('device', 'board-01')
            self.assertEqual(current['data_conditions'], frozen_data)
            for key in ('token', 'generation', 'operation_id'):
                self.assertEqual(current[key], self.lease[key])
            self.assertEqual(result['data_conditions'], frozen_data)

    def assert_promoted_run_rejected(self, message, *, token=None, generation=None):
        before = self.promotion_snapshot()
        report = self.root / 'rejected-command-report.json'
        with self.assertRaisesRegex(WorkflowError, message):
            self.manager.run('board-01', token or self.lease['token'],
                self.lease['generation'] if generation is None else generation,
                [sys.executable, '-c', 'raise AssertionError("must not execute")'],
                stage='preflight', report_path=report, port_check=lambda _: None)
        self.assertEqual(self.promotion_snapshot(), before)
        self.assertFalse(report.exists())

    def test_promoted_run_rejects_runtime_and_evidence_drift_before_intent(self):
        self.promoted_runtime_fixture()
        original = self.store.get('device', 'board-01')
        cases = [
            ('runtime_data_conditions', None, 'require runtime data conditions'),
            ('runtime_data_conditions', {}, 'Explicit preserve/migrate/erase-approved'),
            ('runtime_data_conditions', {**original['runtime_data_conditions'], 'mode': 'fresh'},
             'Explicit preserve/migrate/erase-approved'),
            ('runtime_data_conditions', {**original['runtime_data_conditions'], 'backup': 'fake'},
             'must bind backup and independent readback'),
            ('runtime_data_conditions', {**original['runtime_data_conditions'], 'readback': 'fake'},
             'must bind backup and independent readback'),
            ('runtime_data_conditions', {k: v for k, v in original['runtime_data_conditions'].items()
                                         if k != 'rollback'}, 'Backup and rollback'),
            ('runtime_data_conditions', {**original['runtime_data_conditions'], 'rollback': 'fake'},
             'rollback must bind'),
            ('runtime_data_conditions', {**original['runtime_data_conditions'], 'mode': 'erase-approved',
                                        'erase_authorized': True}, 'must remain preserved'),
            ('backup_evidence', None, 'Managed backup evidence is required'),
            ('verify_evidence', None, 'Managed verify evidence is required'),
            ('backup_evidence', {**original['backup_evidence'], 'lease_generation': 99},
             'another device lease'),
            ('verify_evidence', {**original['verify_evidence'], 'attempt_id': 'missing'},
             'attempt is missing'),
            ('data_conditions', {'mode': 'preserve-current-user-data', 'littlefs': 'changed'},
             'Data conditions differ from frozen batch'),
            ('historical_execution_unknown', True, 'Historical execution remains UNKNOWN'),
            ('command', {'attempt': 'unknown-active-command'}, 'Unreconciled prior command'),
        ]
        for key, value, message in cases:
            with self.subTest(field=key, value=value):
                with self.store.transaction() as db:
                    self.store.put(db, 'device', 'board-01', {**original, key: value})
                self.assert_promoted_run_rejected(message)
        with self.store.transaction() as db:
            self.store.put(db, 'device', 'board-01', original)
        self.assert_promoted_run_rejected('token/generation is stale', token='wrong-token')
        self.assert_promoted_run_rejected('token/generation is stale', generation=99)

    def test_promoted_run_rejects_changed_backup_readback_and_migration_files(self):
        _, backup, verify = self.promoted_runtime_fixture('migrate')
        current = self.store.get('device', 'board-01')
        for path, message in ((Path(backup['path']), 'fingerprint changed'),
                              (Path(verify['path']), 'fingerprint changed'),
                              (self.root / 'migration-manifest.json', 'fingerprint')):
            with self.subTest(path=path):
                original = path.read_bytes()
                path.write_bytes(b'x' * len(original))
                self.assert_promoted_run_rejected(message)
                path.write_bytes(original)
        report = self.root / 'verify-report.json'
        report.write_text('{}')
        self.assert_promoted_run_rejected('report changed or is missing')
        self.assertEqual(self.store.get('device', 'board-01'), current)

    def test_raw_acquire_cannot_supply_promoted_runtime_authority(self):
        request = self.acceptance_request()
        before = self.promotion_snapshot()
        for authority in ('runtime_data_conditions', 'transitioned_at', 'backup_evidence',
                          'verify_evidence', 'diagnostic_recovery_conditions'):
            with self.subTest(authority=authority):
                with self.assertRaisesRegex(WorkflowError, 'require managed diagnostic promotion'):
                    self.manager.acquire({**request, authority: {'fake': True}})
                self.assertEqual(self.promotion_snapshot(), before)

    def test_promotion_requires_verified_rollback_and_preserves_frozen_mode(self):
        lease, request, backup, verify = self.promotion_fixture(
            frozen_data={'mode': 'preserve-current-user-data'})
        request['runtime_data_conditions']['mode'] = 'preserve'
        missing = {k: v for k, v in request['runtime_data_conditions'].items() if k != 'rollback'}
        self.assert_promotion_rejected(lease, {**request, 'runtime_data_conditions': missing},
            backup, verify, 'Backup and rollback inputs are required')
        self.assert_promotion_rejected(lease, {**request, 'runtime_data_conditions': {
            **request['runtime_data_conditions'], 'rollback': 'fake'}}, backup, verify,
            'Runtime rollback must bind the verified current backup')
        self.assert_promotion_rejected(lease, {**request, 'runtime_data_conditions': {
            **request['runtime_data_conditions'], 'mode': 'migrate'}}, backup, verify,
            'Frozen current user data must remain preserved')

    def test_promotion_rejects_readback_digest_mismatch_at_equal_size(self):
        lease, request, backup, verify = self.promotion_fixture(readback=b'wrong-image' * 128)
        self.assertEqual(backup['bytes'], verify['bytes'])
        self.assertNotEqual(backup['sha256'], verify['sha256'])
        self.assertTrue(verify['digest_matched'])  # A false producer declaration cannot grant promotion.
        self.assert_promotion_rejected(lease, request, backup, verify,
            'Independent readback fingerprint does not match the backup')

    def test_promotion_rejects_readback_size_mismatch(self):
        lease, request, backup, verify = self.promotion_fixture(readback=b'truncated')
        self.assertNotEqual(backup['bytes'], verify['bytes'])
        self.assertTrue(verify['digest_matched'])
        self.assert_promotion_rejected(lease, request, backup, verify,
            'Independent readback covers a different backup size')

    def test_promotion_rejects_false_digest_match_declaration(self):
        lease, request, backup, verify = self.promotion_fixture(verify_fields={'digest_matched': False})
        self.assertEqual(backup['sha256'], verify['sha256'])
        self.assert_promotion_rejected(lease, request, backup, verify,
            'Independent verify evidence must record a matching digest')

    def test_promotion_rejects_missing_digest_match_declaration(self):
        lease, request, backup, verify = self.promotion_fixture(omit_verify_fields=('digest_matched',))
        self.assertNotIn('digest_matched', verify)
        self.assert_promotion_rejected(lease, request, backup, verify,
            'Independent verify evidence must record a matching digest')

    def test_promotion_rejects_declared_backup_digest_mismatch(self):
        lease, request, backup, verify = self.promotion_fixture(verify_fields={'backup_sha256': 'false-backup'})
        self.assert_promotion_rejected(lease, request, backup, verify,
            'Independent verify evidence does not match the backup')

    def test_promotion_rejects_declared_backup_size_mismatch(self):
        lease, request, backup, verify = self.promotion_fixture(verify_fields={'backup_bytes': 1})
        self.assert_promotion_rejected(lease, request, backup, verify,
            'Independent verify evidence covers a different backup size')

    def test_diagnostic_recovery_promotion_rejects_unverified_or_fresh_migration(self):
        lease, request, backup, verify = self.promotion_fixture()
        missing_manifest = {**request, 'runtime_data_conditions': {
            key: value for key, value in request['runtime_data_conditions'].items()
            if key != 'migration_manifest'}}
        self.assert_promotion_rejected(lease, missing_manifest, backup, verify,
            'Migration requires an immutable migration manifest')
        promoted = self.manager.transition_to_acceptance('board-01', lease['token'], lease['generation'],
            request, backup=backup, verify=verify)
        before = self.promotion_snapshot()
        report = {'status': 'PASS', 'device_identity': promoted['identity'],
                  'hello_image': promoted['expected_image'],
                  'identity_kind': 'product-candidate',
                  'candidate_manifest_sha256': promoted['candidate_manifest_sha256'],
                  'artifact_sha256': promoted['candidate_artifact_sha256'],
                  'deployed_artifact_sha256': promoted['candidate']['sha256'], 'filesystem_action': 'fresh'}
        with self.assertRaisesRegex(WorkflowError,
                '^Deployment must record filesystem action; fresh LittleFS is not migration$'):
            device.DeviceManager._report(promoted, 'deploy', report)
        self.assertFalse(promoted['candidate_verified'])
        self.assertEqual(self.promotion_snapshot(), before)

    def test_promotion_rejects_tampered_attempt_report_file(self):
        lease, _, _, verify = self.promotion_fixture()
        with self.store.transaction() as db:
            # Prove the untampered image and immutable report reach the full gate.
            checked = device._managed_read_only_evidence(verify, kind='verify', lease=lease,
                                                        store=self.store, db=db)
            self.assertEqual(checked, {**verify, 'path': str(Path(verify['path']).resolve())})
            attempt = self.store.read(db, 'device_attempt', verify['attempt_id'])
        path = Path(attempt['report_path'])
        original_image = Path(verify['path']).read_bytes()
        path.write_text(json.dumps({**verify, 'bytes': verify['bytes'] + 1}))
        before = self.promotion_snapshot()
        with self.store.transaction() as db:
            with self.assertRaisesRegex(WorkflowError,
                    '^Managed verify evidence attempt report changed or is missing$'):
                device._managed_read_only_evidence(verify, kind='verify', lease=lease,
                                                  store=self.store, db=db)
        self.assertEqual(Path(verify['path']).read_bytes(), original_image)
        self.assertEqual(self.promotion_snapshot(), before)

    def test_offline_parser_and_direct_guarded_clis(self):
        root = SOURCE.parents[2]
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
        parser = root / 'scripts/firmware/verify_m2_lifecycle.py'
        result = subprocess.run([sys.executable, str(parser), '--self-test'], capture_output=True, text=True, env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('parser self-test', result.stdout)
        manifest = self.root / 'screenshot-candidate.json'
        manifest.write_text(json.dumps({'extensions': {'profile': 'standalone', 'count': 0, 'redistributable': True}}))
        commands = [('run_device_tests.py', '--port', '/dev/offline', '--device-id', 'board-01', '--expected-image', 'image-a'),
                    ('capture_device_screen.py', '--port', '/dev/offline', '--expected-image', 'image-a',
                     '--candidate-manifest', str(manifest)),
                    ('diagnose_syscore_boot.py', '--port', '/dev/offline'),
                    ('run_keyboard_isolation_probe.py', '--port', '/dev/offline', '--device-id', 'board-01',
                     '--expected-image', 'image-a', '--output', str(self.root / 'probe')),
                    ('verify_m2_lifecycle.py', '--port', '/dev/offline')]
        for command in commands:
            result = subprocess.run([sys.executable, str(root / 'scripts/firmware' / command[0]), *command[1:]],
                                    capture_output=True, text=True, env=env)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('active managed device lease', result.stderr)
            self.assertNotIn('No module named', result.stderr)


if __name__ == '__main__':
    unittest.main()
