"""Previously acknowledged cross-effort sources survive retirement, not drift."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import control
from state import WorkflowError, canonical_json
import test_control as fixtures


class HistoricalReceiptTests(unittest.TestCase):
    def setUp(self):
        self.e = fixtures.ControlTests(methodName='runTest')
        self.e.setUp()
        self.addCleanup(self.e.doCleanups)
        self.store = self.e.store
        self.e.record.unlink()
        self.retired = '.scratch/039-parallel-delivery'
        directory = self.e.root / self.retired
        (directory / 'issues').mkdir(parents=True)
        (directory / 'records').mkdir()
        (directory / 'spec.md').write_text('# Historical effort\n')
        self.old_ticket = self.retired + '/issues/01-old.md'
        (self.e.root / self.old_ticket).write_text('# Old\nStatus: ready-for-agent\nBlocked by: None.\n')
        self.sources = []
        self.receipts = []
        # Reproduce the actual eight historical receipts without re-admitting
        # retired work: these rows represent already acknowledged source facts.
        with self.store.transaction() as db:
            current = self.store.read(db, 'control', 'coordinator')
            current['efforts'].append(self.e.effort)
            self.store.put(db, 'control', 'coordinator', current)
            self.store.put(db, 'control', 'managed-efforts', {'efforts': [self.e.effort]})
            for number in range(8):
                value = {**self.e.payload, 'id': f'historical-{number}',
                         'tickets': sorted([self.e.ticket, self.old_ticket])}
                path = directory / 'records' / f'cross-effort-{number}.md'
                path.write_text('# Acknowledged\n\n```agent-control\n' + json.dumps(value) + '\n```\n')
                receipt = {'id': value['id'], 'instruction': value,
                           'source': path.relative_to(self.e.root).as_posix(),
                           'digest': hashlib.sha256(canonical_json(value).encode()).hexdigest(),
                           'receipt': 'received', 'received_at': self.e.clock,
                           'coordinator_owner': 'main', 'coordinator_generation': 1}
                self.store.put(db, 'instruction', value['id'], receipt)
                self.sources.append(path)
                self.receipts.append(receipt)

    def assert_history_preserved(self):
        current = {item['id']: item for item in self.store.list('instruction')}
        for receipt in self.receipts:
            self.assertEqual(canonical_json(current[receipt['id']]).encode(), canonical_json(receipt).encode())
        for key in ('coordinator', 'managed-efforts'):
            self.assertNotIn(self.retired, self.store.get('control', key)['efforts'])

    def authorized(self, ticket=None):
        with self.store.transaction() as db:
            return control.authorized_ticket(self.store, db, ticket or self.e.ticket)

    def test_eight_received_sources_continue_plan_without_retired_admission(self):
        plan = self.e.plan()
        self.assertFalse(any(item['action'] == 'reconcile_changed_instruction' for item in plan['actions']), plan)
        self.assertIn({'action': 'dispatch', 'ticket': self.e.ticket}, plan['actions'])
        self.assertFalse(any(item.get('ticket') == self.old_ticket for item in plan['actions']))
        self.assert_history_preserved()

    def test_received_sources_remain_authorized_and_sync_replays_without_rewrite(self):
        self.assertTrue(self.authorized())
        self.assertFalse(self.authorized(self.old_ticket))
        replay = self.e.sync()
        self.assertEqual(replay, [{'id': value['id'], 'receipt': 'already-received'} for value in self.receipts])
        self.assert_history_preserved()

    def test_new_unreceived_retired_source_stays_excluded(self):
        path = self.sources[0].with_name('new-unreceived.md')
        value = {**self.e.payload, 'id': 'new-retired', 'tickets': [self.e.ticket]}
        path.write_text('# New\n```agent-control\n' + json.dumps(value) + '\n```\n')
        self.assertEqual(control.discover(self.e.root, 'coordinator'), {})
        self.e.sync()
        self.assertIsNone(self.store.get('instruction', 'new-retired'))
        self.assertTrue(self.authorized())
        self.assert_history_preserved()

    def test_real_edit_missing_or_duplicate_original_source_fences_continuation(self):
        path = self.sources[0]
        original = path.read_text()
        for mutation in ('edit', 'missing', 'duplicate'):
            with self.subTest(mutation=mutation):
                if mutation == 'missing':
                    path.unlink()
                elif mutation == 'duplicate':
                    path.write_text(original + original)
                else:
                    value = copy.deepcopy(self.receipts[0]['instruction'])
                    value['authorization'] += ' Unacknowledged expansion'
                    path.write_text('# Edited\n```agent-control\n' + json.dumps(value) + '\n```\n')
                self.assertFalse(self.authorized())
                plan = self.e.plan()
                self.assertIn({'action': 'reconcile_changed_instruction', 'id': 'historical-0'}, plan['actions'])
                self.assertFalse(any(item['action'] == 'dispatch' for item in plan['actions']))
                self.assertIn({'id': 'historical-0', 'receipt': 'reconciliation-required'}, self.e.sync())
                self.assert_history_preserved()
                path.write_text(original)
        self.assertTrue(self.authorized())

    def test_active_source_reusing_historical_id_with_different_digest_fails_closed_and_recovers(self):
        # Keep the acknowledged retired source immutable while an active Effort
        # record reuses its ID. The new source must not replace or disappear
        # behind the historical receipt.
        active = self.e.effort + '/records/active-collision.md'
        value = copy.deepcopy(self.receipts[0]['instruction'])
        value['authorization'] += ' Active collision'
        (self.e.root / active).write_text('# Active collision\n```agent-control\n' + json.dumps(value) + '\n```\n')
        discovered = control.discover(self.e.root, 'coordinator')
        self.assertIn(self.receipts[0]['id'], discovered)
        self.assertNotEqual(discovered[self.receipts[0]['id']]['source'], self.receipts[0]['source'])
        self.assertEqual(self.store.get('instruction', self.receipts[0]['id'])['source'], self.receipts[0]['source'])
        self.assertFalse(self.authorized())
        self.assertIn({'id': 'historical-0', 'receipt': 'reconciliation-required'}, self.e.sync())
        self.assertIn({'action': 'reconcile_changed_instruction', 'id': 'historical-0'}, self.e.plan()['actions'])
        self.assertFalse(self.authorized(self.old_ticket))
        self.assert_history_preserved()
        (self.e.root / active).unlink()
        self.assertTrue(self.authorized())
        self.e.sync()
        self.assert_history_preserved()

    def test_digest_normalization_and_original_source_identity_are_preserved(self):
        value = copy.deepcopy(self.receipts[0]['instruction'])
        value['tickets'] = list(reversed(value['tickets'])) + [self.e.ticket]
        self.sources[0].write_text('# Formatting changed\n```agent-control\n' + json.dumps(value, indent=3) + '\n```\n')
        self.assertTrue(self.authorized())
        self.e.sync()
        self.assert_history_preserved()
        original = self.sources[1]
        relocated = original.with_name('replacement.md')
        original.rename(relocated)
        self.assertTrue(self.authorized())
        plan = self.e.plan()
        self.assertFalse(any(item['action'] == 'reconcile_changed_instruction' for item in plan['actions']), plan)
        self.e.sync()
        self.assert_history_preserved()
        locations = self.store.list('instruction-location')
        self.assertEqual(len(locations), 1)
        self.assertEqual(locations[0]['original_source'], self.receipts[1]['source'])
        self.assertEqual(locations[0]['observed_source'], relocated.relative_to(self.e.root).as_posix())
        self.assertEqual(locations[0]['digest'], self.receipts[1]['digest'])
        self.e.sync()
        self.assertEqual(self.store.list('instruction-location'), locations)

    def add_independent_ready(self):
        ticket = self.e.effort + '/issues/02-work.md'
        path = self.e.root / self.e.effort / 'records' / 'independent.md'
        self.e.write_instruction(path, {**self.e.payload, 'id': 'independent-new', 'tickets': [ticket]})
        return ticket

    def test_drift_is_local_and_unrelated_receipt_and_real_claim_continue(self):
        original = self.sources[0].read_text()
        for mutation in ('edit', 'missing', 'duplicate'):
            with self.subTest(mutation=mutation):
                if mutation == 'missing':
                    self.sources[0].unlink()
                elif mutation == 'duplicate':
                    self.sources[0].write_text(original + original)
                else:
                    value = copy.deepcopy(self.receipts[0]['instruction'])
                    value['authorization'] += ' changed'
                    self.sources[0].write_text('```agent-control\n' + json.dumps(value) + '\n```\n')
                independent = self.add_independent_ready()
                replay = self.e.sync()
                self.assertIn({'id': 'historical-0', 'receipt': 'reconciliation-required'}, replay)
                self.assertIsNotNone(self.store.get('instruction', 'independent-new'))
                self.assertFalse(self.authorized())
                self.assertTrue(self.authorized(independent))
                plan = self.e.plan()
                self.assertIn({'action': 'reconcile_changed_instruction', 'id': 'historical-0'}, plan['actions'])
                self.assertIn({'action': 'dispatch', 'ticket': independent}, plan['actions'])
                self.assertFalse(any(item.get('ticket') == self.e.ticket and item['action'] == 'dispatch'
                                     for item in plan['actions']))
                self.assert_history_preserved()
                self.sources[0].write_text(original)
        # Exercise the actual claim gate, not only the plan projection.
        self.sources[0].unlink()
        package = self.e.package()
        package['ticket'] = independent
        package = fixtures.input_fixtures.package(self.store, package)
        claim = fixtures.coordinator.claim(self.store, 'main', 1, package)
        self.assertEqual(claim['ticket'], independent)
        self.assertFalse(self.authorized())
        self.assert_history_preserved()

    def test_moved_original_and_repurposed_old_path_do_not_rebind_old_receipt(self):
        # The actual recovery is in an active Effort; a new ID in retired 039
        # remains excluded by the separate retirement policy.
        self.e.write_instruction(payload={**self.e.payload, 'id': 'active-original-01'})
        self.e.sync()
        old_receipt = self.store.get('instruction', 'active-original-01')
        before = canonical_json(old_receipt).encode()
        moved = self.e.record.with_name('original-moved.md')
        self.e.record.rename(moved)
        independent = self.add_independent_ready()
        self.e.write_instruction(self.e.record, {**self.e.payload, 'id': 'pure-workflow-02',
                                               'tickets': [independent]})
        self.e.sync()
        self.assertTrue(self.authorized())
        self.assert_history_preserved()
        self.assertEqual(canonical_json(self.store.get('instruction', 'active-original-01')).encode(), before)
        self.assertIsNotNone(self.store.get('instruction', 'pure-workflow-02'))
        locations = self.store.list('instruction-location')
        self.assertEqual(len(locations), 1)
        self.assertEqual(locations[0]['instruction_id'], 'active-original-01')
        self.assertEqual(locations[0]['original_source'], old_receipt['source'])
        self.assertEqual(locations[0]['observed_source'], moved.relative_to(self.e.root).as_posix())
        self.assertEqual(locations[0]['source_sha256'], hashlib.sha256(moved.read_bytes()).hexdigest())
        # An agreeing moved file never hides a conflicting same-ID source.
        value = copy.deepcopy(old_receipt['instruction'])
        value['authorization'] += ' malicious duplicate'
        conflicting = self.e.root / self.e.effort / 'records' / 'collision.md'
        self.e.write_instruction(conflicting, value)
        self.assertFalse(self.authorized())
        self.assertTrue(self.authorized(independent))
        self.assertIn({'id': 'active-original-01', 'receipt': 'reconciliation-required'}, self.e.sync())
        self.assert_history_preserved()
        self.assertEqual(canonical_json(self.store.get('instruction', 'active-original-01')).encode(), before)
        self.assertEqual(self.store.list('instruction-location'), locations)

    def test_saved_moved_location_drift_remains_local(self):
        original = self.sources[0]
        moved = original.with_name('moved-original.md')
        original.rename(moved)
        self.e.sync()
        before = self.store.list('instruction-location')
        independent = self.add_independent_ready()
        moved.write_text(moved.read_text() * 2)
        self.assertFalse(self.authorized())
        self.assertTrue(self.authorized(independent))
        replay = self.e.sync()
        self.assertIn({'id': 'historical-0', 'receipt': 'reconciliation-required'}, replay)
        self.assertIn({'id': 'independent-new', 'receipt': 'received'}, replay)
        self.assertIn({'action': 'dispatch', 'ticket': independent}, self.e.plan()['actions'])
        self.assertEqual(self.store.list('instruction-location'), before)
        self.assert_history_preserved()

    def test_location_hash_binds_the_same_bytes_as_the_parsed_snapshot(self):
        moved = self.sources[0].with_name('moved-original.md')
        self.sources[0].rename(moved)
        snapshot_sha = hashlib.sha256(moved.read_bytes()).hexdigest()
        frontier = control.instruction_frontier
        def changed_after_observation(*args, **kwargs):
            result = frontier(*args, **kwargs)
            moved.write_text(moved.read_text() + '\nChanged after snapshot\n')
            return result
        with patch.object(control, 'instruction_frontier', side_effect=changed_after_observation):
            self.e.sync()
        location = self.store.list('instruction-location')[0]
        self.assertEqual(location['source_sha256'], snapshot_sha)
        self.assertNotEqual(location['source_sha256'], hashlib.sha256(moved.read_bytes()).hexdigest())
        self.assert_history_preserved()

    def test_fresh_all_retired_instructions_skip_work_description_validation(self):
        value = {**self.e.payload, 'id': 'retired-only-new',
                 'tickets': [self.old_ticket], 'work_items': 'Ignored retired description'}
        self.e.record.write_text('# Retired only\n```agent-control\n' + json.dumps(value) + '\n```\n')
        self.assertEqual(control.discover(self.e.root, 'coordinator'), {})
        self.e.sync()
        self.assertIsNone(self.store.get('instruction', 'retired-only-new'))
        self.assertTrue(self.authorized())
        self.assertFalse(self.authorized(self.old_ticket))
        self.assert_history_preserved()
        # The same malformed description on active work remains a real fence.
        value['tickets'] = [self.e.ticket]
        self.e.record.write_text('# Active malformed\n```agent-control\n' + json.dumps(value) + '\n```\n')
        with self.assertRaisesRegex(WorkflowError, 'work_items'):
            control.discover(self.e.root, 'coordinator')
        with self.assertRaisesRegex(WorkflowError, 'work_items'):
            self.e.sync()
        self.assert_history_preserved()
