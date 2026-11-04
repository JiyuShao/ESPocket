"""Fixed instruction planning remains separate from actual device acquisition."""
import hashlib
import json
import unittest
from unittest import mock

import test_control
import control
import device
import integration
import work_frontier
from state import WorkflowError


class WorkFrontierTests(unittest.TestCase):
    def setUp(self):
        self.e = test_control.ControlTests()
        self.e.setUp()
        self.addCleanup(self.e.doCleanups)

    def ref(self, name, content):
        path = self.e.root / name
        path.write_text(content)
        return {'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}

    def item(self, identifier='installed-window'):
        request = {'device_id': 'fixture', 'identity': {'usb_serial': 'fixture'},
                   'port': '/dev/fixture', 'holder': 'operator', 'batch': 'fixture',
                   'expected_image': 'fixture', 'purpose': 'diagnostic',
                   'diagnostic_reason': 'Read-only fixture observation',
                   'candidate': self.ref('candidate', 'candidate'),
                   'profile': self.ref('profile', 'profile'),
                   'recovery_conditions': {'final_image': 'fixture'}}
        return {'id': identifier, 'ticket': self.e.ticket, 'resource_class': 'device-installed',
                'resources': dict(device.RESOURCES), 'category': 'performance',
                'question': 'Observe installed image', 'stop_condition': 'One bounded sample',
                'window_seconds': 30, 'recovery_seconds': 30,
                'request': self.ref('request.json', json.dumps(request)),
                'capability': self.ref('capability.json', '{"read_only":true}'), 'prerequisites': []}

    def register(self, *items):
        self.e.payload['work_items'] = list(items)
        self.e.write_instruction()
        self.e.sync()

    def test_plan_is_concrete_without_launch_and_acquire_consumes_existing_event(self):
        self.register(self.item())
        plan = self.e.plan()
        actions = [a for a in plan['actions'] if a['action'] == 'start_device_work']
        self.assertEqual(len(actions), 1)
        self.assertNotIn('dispatch', [a['action'] for a in plan['actions']])
        with self.e.store.transaction() as db:
            self.assertEqual(self.e.store.rows(db, 'device'), [])
        lease = device.DeviceManager(self.e.store, 'main', 1).acquire(actions[0]['request'])
        self.assertEqual(lease['state'], 'held')
        projection = self.e.plan()
        self.assertNotIn('start_device_work', [a['action'] for a in projection['actions']])
        self.assertFalse(projection['device_status'][0]['physical_idle_verified'])
        self.assertEqual(projection['device_status'][0]['last_work_item'], actions[0]['work_item'])
        with self.assertRaisesRegex(WorkflowError, 'already acquired'):
            device.DeviceManager(self.e.store, 'main', 1).acquire(actions[0]['request'])

    def test_drift_and_tampered_request_rechecked_at_actual_acquire(self):
        item = self.item()
        self.register(item)
        action = next(a for a in self.e.plan()['actions'] if a['action'] == 'start_device_work')
        request = dict(action['request'], port='/dev/other')
        with self.assertRaisesRegex(WorkflowError, 'differs'):
            device.DeviceManager(self.e.store, 'main', 1).acquire(request)
        (self.e.root / 'capability.json').write_text('changed')
        self.assertIn('prepare_device_work', self.e.actions())
        with self.assertRaisesRegex(WorkflowError, 'changed'):
            device.DeviceManager(self.e.store, 'main', 1).acquire(action['request'])

    def test_resource_refusal_replans_same_item_without_new_queue(self):
        self.register(self.item())
        with mock.patch.object(self.e.store, 'check_capacity', side_effect=WorkflowError('fixture capacity')):
            plan = self.e.plan()
        self.assertIn('reconcile_capacity', [a['action'] for a in plan['actions']])
        self.assertEqual(plan['device_work'][0]['state'], 'resource_wait')
        self.assertIn('start_device_work', self.e.actions())

    def test_prerequisite_wait_does_not_hide_next_ready_serial_window(self):
        first = self.item('missing-candidate')
        first['category'] = 'acceptance'
        first['prerequisites'] = [{'kind': 'build', 'id': 'missing-build', 'status': 'built_candidate'}]
        second = self.item('ready-installed')
        self.register(first, second)
        actions = self.e.plan()['actions']
        self.assertEqual(sum(a['action'] == 'start_device_work' for a in actions), 1)
        self.assertIn('prepare_device_work', [a['action'] for a in actions])

    def test_host_resources_enforced_at_actual_claim(self):
        resources = {'workers': 1, 'cpu': 1, 'memory_mb': 128, 'disk_mb': 32}
        self.register({'id': 'light', 'ticket': self.e.ticket, 'resource_class': 'host-light',
                       'resources': resources})
        action = next(a for a in self.e.plan()['actions'] if a['action'] == 'dispatch')
        self.assertEqual(action['resources'], resources)
        with self.assertRaisesRegex(WorkflowError, 'Actual claim resources'):
            self.e.claim()
        package = dict(self.e.package(), resources=resources)
        import run
        self.assertEqual(run.claim(self.e.store, 'main', 1, package)['resources'], resources)

    def test_duplicate_ids_and_device_writer_resources_rejected(self):
        item = self.item()
        value = dict(self.e.payload, work_items=[item, item])
        with self.assertRaises(WorkflowError):
            work_frontier.descriptions(value)
        item['resources']['builds'] = 0
        with self.assertRaises(WorkflowError):
            work_frontier.descriptions(dict(self.e.payload, work_items=[item]))

    def test_only_one_serial_action_and_occupied_lease_is_retained(self):
        self.register(self.item('one'), self.item('two'))
        actions = [a for a in self.e.plan()['actions'] if a['action'] == 'start_device_work']
        self.assertEqual(len(actions), 1)
        lease = device.DeviceManager(self.e.store, 'main', 1).acquire(actions[0]['request'])
        plan = self.e.plan()
        self.assertNotIn('start_device_work', [a['action'] for a in plan['actions']])
        self.assertTrue(any(x['state'] == 'recovery_or_occupied' for x in plan['device_work']))
        with self.e.store.transaction() as db:
            self.assertEqual(self.e.store.read(db, 'device', 'fixture'), lease)

    def test_paused_ticket_blocks_planning_and_actual_launch(self):
        self.register(self.item())
        action = next(a for a in self.e.plan()['actions'] if a['action'] == 'start_device_work')
        with self.e.store.transaction() as db:
            self.e.store.put(db, 'ticket-control', self.e.ticket, {'state': 'paused', 'reason': 'fixture'})
        plan = self.e.plan()
        self.assertNotIn('start_device_work', [a['action'] for a in plan['actions']])
        self.assertTrue(any(x.get('state') == 'prerequisite_wait' for x in plan['waiting']))
        with self.assertRaisesRegex(WorkflowError, 'paused'):
            device.DeviceManager(self.e.store, 'main', 1).acquire(action['request'])

    def test_conflicting_host_descriptions_are_not_silently_overwritten(self):
        first = {'id': 'one', 'ticket': self.e.ticket, 'resource_class': 'host-light',
                 'resources': {'workers': 1, 'cpu': 1, 'memory_mb': 128, 'disk_mb': 32}}
        second = dict(first, id='two', resources=dict(first['resources'], memory_mb=256))
        with self.assertRaisesRegex(WorkflowError, 'Conflicting host'):
            work_frontier.host_descriptions({'a': {'instruction': dict(self.e.payload, work_items=[first])},
                                             'b': {'instruction': dict(self.e.payload, work_items=[second])}})

    def test_named_items_have_independent_existing_progress_entries(self):
        first, second = self.item('one'), self.item('two')
        for item in (first, second):
            item['prerequisites'] = [{'kind': 'build', 'id': 'missing', 'status': 'built_candidate'}]
        self.register(first, second)
        self.e.plan()
        with self.e.store.transaction() as db:
            entries = next(iter(self.e.store.rows(db, 'progress')))['entries']
        identities = [json.loads(key)['work_item']['id'] for key in entries if 'work_item' in json.loads(key)]
        self.assertEqual(sorted(identities), ['one', 'two'])

    def test_build_peak_arguments_rejected_before_preparation(self):
        for disk, extra in ((True, 0), (1023, 0), (1024, -1), (1024, True)):
            with self.assertRaises(WorkflowError):
                integration.build(self.e.store, 'main', 1, 'missing', '/nonexistent', '/nonexistent',
                                  disk_mb=disk, extra_disk_mb=extra)
