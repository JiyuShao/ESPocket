"""Offline force boundary tests; no device opened and no cleanup inferred."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import sys
import subprocess
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import device_force
import test_device


class ForceTests(unittest.TestCase):
    def setUp(self):
        self.fixture = test_device.DeviceTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.tearDown)
        f = self.fixture
        self.manager, self.store = f.manager, f.store
        request = f.acceptance_request()
        request['identity'] = {'vid': '12346', 'pid': '4097', 'usb_serial': 'fixture'}
        request['recovery_conditions'] = {'final_image': request['expected_image']}
        lease = self.manager.acquire(request)
        lease.update(state='recovery', command={'argv': ['old-monitor'], 'pgid': None},
                     partition={'factory': '0x60000'})
        evidence = []
        for kind in ('backup', 'verify'):
            ref = f.reference(kind + '.bin')
            item = dict(kind=kind, attempt_id=kind+'-attempt', device_id='board-01',
                lease_generation=1, coordinator_generation=1, cleanup_ok=True,
                bytes=Path(ref['path']).stat().st_size, **ref)
            if kind == 'verify':
                item.update(digest_matched=True, backup_sha256=evidence[0]['sha256'], backup_bytes=evidence[0]['bytes'])
            with self.store.transaction() as db:
                self.store.save_record(db, 'device_attempt', item['attempt_id'], dict(item,
                    id=item['attempt_id'], stage=kind, status='RECORDED', exit_code=0, report=item))
            lease['attempts'].append(item['attempt_id'])
            lease[kind+'_evidence'] = item
            evidence.append(item)
        lease['runtime_data_conditions'] = dict(mode='preserve', backup=evidence[0]['sha256'],
            readback=evidence[1]['sha256'], rollback=evidence[0]['sha256'])
        with self.store.transaction() as db:
            self.store.put(db, 'device', 'board-01', lease)
        self.lease = lease
        keys = ('purpose', 'identity', 'batch', 'build_id', 'candidate', 'profile', 'data_conditions',
                'expected_image', 'recovery_conditions', 'partition', 'runtime_data_conditions')
        self.request = {key: (request if key in request else lease)[key] for key in keys}
        self.request['port'] = '/dev/new-fixture'
        for key in ('candidate', 'profile'):
            self.request[key] = test_device.device._reference(self.request[key])
        self.source = f.root/'human.json'
        self.source.write_text(json.dumps(dict(instruction_id='force-once', force_authorized=True,
            received=True, user_message={'text': 'one-shot force'})))
        self.auth = dict(id='force-once', force_authorized=True, one_shot=True,
            coordinator_owner='main', coordinator_generation=1, device_id='board-01',
            token_sha256=hashlib.sha256(lease['token'].encode()).hexdigest(), lease_generation=1,
            lease_sha256=device_force.digest(lease), request_sha256=device_force.digest(self.request),
            source={'path': str(self.source), 'sha256': hashlib.sha256(self.source.read_bytes()).hexdigest()},
            expires_at=(datetime.now(timezone.utc)+timedelta(seconds=240)).isoformat())
        self.auth_path=f.root/'auth.json'
        self.observation=dict(observed_at=device_force.now(), ports=[dict(device='/dev/new-fixture',
            vid=12346, pid=4097, serial_number='fixture')])

    def run_force(self, **kwargs):
        self.auth_path.write_text(json.dumps(self.auth))
        with patch.object(device_force, 'observe', return_value=self.observation), \
             patch.object(device_force.device, '_port_blocker', return_value=None):
            return device_force.force_prepare(self.manager, 'board-01', self.lease['token'], 1,
                authorization=self.auth_path, request=self.request, reason='explicit risk', probe_python=sys.executable, **kwargs)

    def test_override_preserves_unknown_and_active_reservation(self):
        operation=self.store.get('operation', self.lease['operation_id'])
        result=self.run_force()
        lease=result['lease']
        for key in ('token','generation','operation_id','attempts','backup_evidence','verify_evidence'):
            self.assertEqual(lease[key], self.lease[key])
        self.assertEqual(self.store.get('operation', operation['id']), operation)
        self.assertEqual(result['override']['previous_lease'], self.lease)
        self.assertEqual(result['override']['history_status'], 'UNKNOWN')
        self.assertFalse(lease['preflight_ok'])
        self.assertFalse(lease['candidate_verified'])
        self.assertIsNone(lease['command'])
        with self.assertRaises(test_device.WorkflowError):
            self.manager.release('board-01', lease['token'], 1)
        with self.assertRaises(test_device.WorkflowError):
            self.run_force()
        with self.assertRaisesRegex(test_device.WorkflowError, 'UNKNOWN historical'):
            self.manager.recover('board-01', attempt_id='unused')

    def test_cli_dispatch_and_busy_port_denial(self):
        self.auth_path.write_text(json.dumps(self.auth))
        request_path = self.fixture.root/'force-request.json'
        request_path.write_text(json.dumps(self.request))
        with patch.object(device_force, 'force_prepare', return_value={'status':'FORCE_PREPARED'}) as handler:
            self.assertEqual(device_force.device.main(['--root', str(self.fixture.root), '--owner', 'main',
                '--coordinator-generation', '1', 'force-prepare', '--device-id', 'board-01',
                '--token', self.lease['token'], '--generation', '1', '--authorization', str(self.auth_path),
                '--request', str(request_path), '--reason', 'explicit risk', '--probe-python', sys.executable]), 0)
            self.assertEqual(handler.call_args.kwargs['request'], self.request)
        with patch.object(device_force, 'observe', return_value=self.observation), \
             patch.object(device_force.device, '_port_blocker', return_value='external process'):
            with self.assertRaisesRegex(test_device.WorkflowError, 'busy'):
                device_force.force_prepare(self.manager, 'board-01', self.lease['token'], 1,
                    authorization=self.auth_path, request=self.request, reason='explicit risk', probe_python=sys.executable)
        self.assertEqual(self.store.get('device', 'board-01'), self.lease)

    def test_observer_requires_successful_actual_enumeration(self):
        for result in (subprocess.CompletedProcess([], 1, '', 'ImportError'),
                       subprocess.CompletedProcess([], 0, 'null', '')):
            with patch.object(device_force.subprocess, 'run', return_value=result):
                with self.assertRaises(test_device.WorkflowError): device_force.observe(sys.executable)
        with self.assertRaises(test_device.WorkflowError):
            device_force.force_prepare(self.manager, 'board-01', self.lease['token'], 1,
                authorization=self.auth_path, request=self.request, reason='force', probe_python=sys.executable)

    def test_bad_authorization_and_stale_lease_do_not_mutate(self):
        for key, value in (('force_authorized',False),('token_sha256','bad'),('lease_generation',2),
                           ('lease_sha256','changed'),('request_sha256','changed')):
            with self.subTest(key=key):
                original=self.auth[key]; self.auth[key]=value
                with self.assertRaises(test_device.WorkflowError): self.run_force()
                self.auth[key]=original
                self.assertEqual(self.store.get('device','board-01'),self.lease)
        self.assertFalse(self.store.list('device-force-override'))

    def test_changed_candidate_profile_and_observation_deny(self):
        for key in ('candidate','profile'):
            target=Path(self.request[key]['path']); content=target.read_bytes()
            target.write_bytes(b'drift')
            with self.assertRaises(test_device.WorkflowError): self.run_force()
            target.write_bytes(content)
        self.observation['ports'][0]['serial_number']='other-device'
        with self.assertRaises(test_device.WorkflowError): self.run_force()
        self.assertEqual(self.store.get('device','board-01'),self.lease)

    def test_expired_source_changed_lease_and_pipeline_drift_deny(self):
        self.auth['expires_at'] = (datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat()
        with self.assertRaises(test_device.WorkflowError): self.run_force()
        self.auth['expires_at'] = (datetime.now(timezone.utc)+timedelta(seconds=240)).isoformat()
        self.source.write_text('{}')
        with self.assertRaises(test_device.WorkflowError): self.run_force()
        self.source.write_text(json.dumps(dict(instruction_id='force-once', force_authorized=True,
            received=True, user_message={'text': 'one-shot force'})))
        with self.store.transaction() as db:
            self.store.put(db, 'device', 'board-01', dict(self.lease, updated_at='changed'))
        with self.assertRaises(test_device.WorkflowError): self.run_force()
        with self.store.transaction() as db:
            self.store.put(db, 'device', 'board-01', self.lease)
        elf=Path(self.request['candidate']['path']).parent/'fixture.elf'
        elf.write_bytes(b'changed ELF')
        with self.assertRaises(test_device.WorkflowError): self.run_force()
        self.assertFalse(self.store.list('device-force-override'))

    def test_record_failure_precedes_mutation_and_ordinary_run_stays_denied(self):
        with patch.object(self.store,'save_record',side_effect=OSError('disk unavailable')):
            with self.assertRaises(OSError): self.run_force()
        self.assertEqual(self.store.get('device','board-01'),self.lease)
        with self.store.transaction() as db:
            self.store.put(db, 'device', 'board-01', dict(self.lease, state='held'))
        with self.assertRaisesRegex(test_device.WorkflowError, 'Unreconciled prior command'):
            self.manager.run('board-01',self.lease['token'],1,['irrelevant'],stage='deploy',
                report_path=self.fixture.root/'unused.json')


if __name__ == '__main__': unittest.main()
