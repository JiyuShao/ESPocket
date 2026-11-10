"""Exercise the real Stop boundary with the existing planner and a read-only journal."""
import contextlib
import hashlib
import json
import io
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import stop_hook


class StopHookTests(unittest.TestCase):
    def test_pr_ci_wait_does_not_request_recursive_continuation(self):
        result, memo = stop_hook.decide({'actions': [{'action': 'follow_pr_ci', 'pr': 6}],
                                        'waiting': []}, 'fixed', {}, self.binding, self.event,
                                       '2026-10-25T00:00:00+00:00')
        self.assertEqual(result, {})
        self.assertEqual(memo['status'], 'waiting')

    def test_failed_pr_head_is_part_of_stop_evidence(self):
        plan = {'actions': [{'action': 'inspect_failed_ci', 'pr': 6, 'head_sha': 'a' * 40,
                             'fault_id': 'fixed-failure'}], 'waiting': []}
        _, before = stop_hook.decide(plan, 'fixed', {}, self.binding, self.event,
                                     '2026-10-25T00:00:00+00:00')
        plan['actions'][0]['head_sha'] = 'b' * 40
        _, after = stop_hook.decide(plan, 'fixed', before, self.binding, self.event,
                                    '2026-10-25T00:00:01+00:00')
        self.assertNotEqual(before['evidence_sha256'], after['evidence_sha256'])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)
        effort = self.root / '.scratch/001-work'
        (effort / 'issues').mkdir(parents=True)
        (effort / 'records').mkdir()
        (effort / 'spec.md').write_text('# Spec\n')
        self.ticket = effort / 'issues/01-work.md'
        self.ticket.write_text('# Work\n**Status:** ready-for-agent\n**Blocked by:** None.\n')
        runtime = self.root / '.agent-runtime'
        runtime.mkdir()
        self.db = runtime / 'state.sqlite3'
        with contextlib.closing(sqlite3.connect(self.db)) as db, db:
            db.executescript('CREATE TABLE objects(kind TEXT,id TEXT,payload TEXT,PRIMARY KEY(kind,id));'
                             'CREATE TABLE events(seq INTEGER PRIMARY KEY,at TEXT,kind TEXT,payload TEXT);')
        self.binding = dict(session_id='orchestrator', owner='owner', generation=2,
                            max_unchanged_continuations=2, cooldown_seconds=1800)
        self.put('control', 'coordinator', dict(owner='owner', generation=2, stopping=False,
                 efforts=['.scratch/001-work']))
        self.put('control', 'budget', dict(workers=3, runtime_limit=4, cpu=3,
                 memory_mb=4096, disk_mb=4096, builds=1, integration=1))
        self.event = dict(hook_event_name='Stop', session_id='orchestrator',
                          turn_id='turn-1', cwd=str(self.root), stop_hook_active=False)

    def put(self, kind, key, value):
        with contextlib.closing(sqlite3.connect(self.db)) as db, db:
            db.execute('INSERT OR REPLACE INTO objects VALUES(?,?,?)', (kind, key, json.dumps(value)))

    def call(self, **changes):
        return stop_hook.handle({**self.event, **changes}, self.root, self.binding,
                                at='2026-10-25T00:00:00+00:00')

    def digest(self):
        return hashlib.sha256(self.db.read_bytes()).hexdigest()

    def test_main_resolves_linked_execution_checkout_to_original_journal(self):
        subprocess.run(['git', '-C', str(self.root), '-c', 'user.name=Fixture',
                        '-c', 'user.email=fixture@example.invalid', 'commit',
                        '--allow-empty', '-qm', 'fixture'], check=True)
        linked = self.root / 'linked'
        subprocess.run(['git', '-C', str(self.root), 'worktree', 'add',
                        '--detach', str(linked)], check=True, capture_output=True)
        source = linked / 'scripts/agents/stop_hook.py'
        binding = linked / 'binding.json'
        binding.write_text(json.dumps(self.binding))
        before = self.digest()
        event = {**self.event, 'cwd': str(linked)}
        with patch.object(stop_hook, '__file__', str(source)), \
                patch.object(stop_hook.sys, 'stdin', io.StringIO(json.dumps(event))), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(stop_hook.main(['--binding', str(binding)]), 0)
        result = json.loads(output.getvalue())
        self.assertEqual(result.get('decision'), 'block', result)
        self.assertEqual(self.digest(), before)
        memo = self.root / '.agent-runtime/supervision/stop-invocation-orchestrator-2.json'
        self.assertEqual(json.loads(memo.read_text())['status'], 'decided')
        self.assertFalse((linked / '.agent-runtime').exists())

    def test_action_required_blocks_even_when_shell_returned_zero(self):
        before = self.digest()
        # This is the actual boundary missing from the overnight trace: a Stop
        # event after the model wrapped its failed finish gate in a successful shell.
        with patch.object(stop_hook.Store, '__init__', side_effect=AssertionError('writable Store forbidden')):
            result = self.call(last_assistant_message='No change; finish gate returned 3; shell exit 0')
        self.assertEqual(result.get('decision'), 'block')
        self.assertIn('dispatch', result['reason'])
        self.assertEqual(self.digest(), before)
        with contextlib.closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM objects WHERE kind IN ('progress','queue')").fetchone()[0], 0)
            self.assertEqual(db.execute('SELECT count(*) FROM events').fetchone()[0], 0)

    def old_failure(self, retry_at='2026-10-24T23:59:00+00:00'):
        self.put('recovery', 'orchestrator:2', dict(
            failures=1, last_turn_id='failed-turn', last_failure_turn_id='failed-turn',
            retry_at=retry_at, seen_turns=['failed-turn'],
            native_evidence={'finished_turn': {'id': 'failed-turn', 'status': 'failed'}}))

    def test_current_stop_turn_exposes_completed_ready_and_external_frontiers(self):
        self.old_failure()
        for status, blocker, action in (
                ('resolved', 'None.', None),
                ('ready-for-agent', 'None.', 'dispatch'),
                ('ready-for-agent', 'User physical acceptance.', None)):
            with self.subTest(status=status, blocker=blocker):
                self.ticket.write_text(f'# Work\n**Status:** {status}\n**Blocked by:** {blocker}\n')
                before = self.digest()
                result = self.call()
                if action:
                    self.assertEqual(result.get('decision'), 'block')
                    self.assertIn(action, result['reason'])
                else:
                    self.assertNotIn('decision', result)
                self.assertEqual(self.digest(), before)

    def assert_readonly_failure(self, callback):
        before = self.digest()
        with contextlib.closing(sqlite3.connect(self.db)) as db:
            rows = db.execute('SELECT * FROM objects ORDER BY kind,id').fetchall()
            events = db.execute('SELECT * FROM events ORDER BY seq').fetchall()
        try:
            return callback()
        finally:
            self.assertEqual(self.digest(), before)
            with contextlib.closing(sqlite3.connect(self.db)) as db:
                self.assertEqual(db.execute('SELECT * FROM objects ORDER BY kind,id').fetchall(), rows)
                self.assertEqual(db.execute('SELECT * FROM events ORDER BY seq').fetchall(), events)

    def test_current_stop_context_preserves_pause_unknown_device_and_capacity(self):
        self.old_failure(retry_at='2026-10-25T00:10:00+00:00')
        self.put('ticket-control', '.scratch/001-work/issues/01-work.md',
                 dict(state='paused', reason='user pause'))
        self.put('device', 'unknown-device', dict(id='unknown-device', state='recovery'))
        plan, _ = self.assert_readonly_failure(lambda: stop_hook.readonly_plan(
            self.root, self.binding, '2026-10-25T00:00:00+00:00', self.event))
        self.assertEqual([a['action'] for a in plan['actions']], ['reconcile_device'])
        self.assertTrue(plan['waiting'])
        self.assertNotIn('decision', self.assert_readonly_failure(self.call))
        self.put('ticket-control', '.scratch/001-work/issues/01-work.md',
                 dict(state='running', reason='resumed'))
        self.put('control', 'budget', dict(workers=0, runtime_limit=4, cpu=0,
                 memory_mb=0, disk_mb=0, builds=1, integration=1))
        result = self.assert_readonly_failure(self.call)
        self.assertEqual(result.get('decision'), 'block')
        self.assertIn('reconcile_capacity', result['reason'])
        self.assertNotIn('resume_coordinator', result['reason'])

    def test_no_context_and_failed_turn_keep_original_retry_gate(self):
        for retry, action in (('2026-10-24T23:59:00+00:00', 'resume_coordinator'),
                              ('2026-10-25T00:10:00+00:00', 'wait_retry')):
            with self.subTest(action=action):
                self.old_failure(retry_at=retry)
                for event in (None, {**self.event, 'turn_id': 'failed-turn'}):
                    plan, _ = self.assert_readonly_failure(lambda: stop_hook.readonly_plan(
                        self.root, self.binding, '2026-10-25T00:00:00+00:00', event))
                    self.assertEqual([a['action'] for a in plan['actions']], [action])
                result = self.assert_readonly_failure(lambda: self.call(turn_id='failed-turn'))
                if action == 'resume_coordinator':
                    self.assertIn(action, result['reason'])
                else:
                    self.assertNotIn('decision', result)

    def test_planner_rejects_mismatched_projection_context_and_last_failure_turn(self):
        self.old_failure()
        for context in (('wrong', 2, 'orchestrator', 'new-turn'),
                        ('owner', 3, 'orchestrator', 'new-turn'),
                        ('owner', 2, 'other', 'new-turn'),
                        ('owner', 2, 'orchestrator', ''),
                        ('owner', 2, 'orchestrator', 'failed-turn')):
            with self.subTest(context=context):
                projection = stop_hook.ReadOnlyProjection(self.root)
                projection._stop_turn_context = context
                plan = self.assert_readonly_failure(lambda: stop_hook.control.plan(
                    projection, 'owner', 2, 'orchestrator', at='2026-10-25T00:00:00+00:00'))
                self.assertEqual([a['action'] for a in plan['actions']], ['resume_coordinator'])
        with contextlib.closing(sqlite3.connect(self.db)) as db:
            recovery = json.loads(db.execute(
                "SELECT payload FROM objects WHERE kind='recovery'").fetchone()[0])
        recovery['last_turn_id'] = 'later-ended-turn'
        self.put('recovery', 'orchestrator:2', recovery)
        result = self.assert_readonly_failure(lambda: self.call(turn_id='failed-turn'))
        self.assertIn('resume_coordinator', result['reason'])

    def test_invalid_stop_context_cannot_suppress_recovery(self):
        self.old_failure()
        for changes in ({'session_id': 'other'}, {'hook_event_name': 'SubagentStop'},
                        {'cwd': '/tmp'}, {'turn_id': None}, {'turn_id': ''}):
            with self.subTest(changes=changes):
                result = self.assert_readonly_failure(lambda: self.call(**changes))
                self.assertNotIn('decision', result)
                with self.assertRaises((ValueError, subprocess.SubprocessError)):
                    self.assert_readonly_failure(lambda: stop_hook.readonly_plan(
                        self.root, self.binding, '2026-10-25T00:00:00+00:00',
                        {**self.event, **changes}))
        self.put('control', 'coordinator', dict(owner='replacement', generation=3,
                 stopping=False, efforts=['.scratch/001-work']))
        plan, _ = self.assert_readonly_failure(lambda: stop_hook.readonly_plan(
            self.root, self.binding, '2026-10-25T00:00:00+00:00', self.event))
        self.assertIsNone(plan)

    def test_planner_failure_with_current_context_keeps_recovery_and_memo(self):
        self.old_failure()
        self.call()
        path = stop_hook.memo_path(self.root, self.binding)
        previous = path.read_bytes()
        with patch.object(stop_hook.control, 'plan', side_effect=ValueError('actual planner failure')):
            result = self.assert_readonly_failure(lambda: self.call(turn_id='next-turn'))
        self.assertIn('actual planner failure', result['systemMessage'])
        self.assertEqual(path.read_bytes(), previous)
        self.assertEqual(self.invocation()['status'], 'failed')

    def test_completed_and_external_wait_allow_stop(self):
        self.ticket.write_text('# Work\n**Status:** resolved\n**Blocked by:** None.\n')
        self.assertNotIn('decision', self.call())
        self.ticket.write_text('# Work\n**Status:** ready-for-agent\n**Blocked by:** User physical acceptance.\n')
        self.assertNotIn('decision', self.call())

    def test_pause_stop_and_plan_mode_are_respected(self):
        self.put('ticket-control', '.scratch/001-work/issues/01-work.md', dict(state='paused', reason='user pause'))
        self.assertNotIn('decision', self.call())
        self.put('control', 'coordinator', dict(owner='owner', generation=2, stopping=True, efforts=[]))
        self.assertNotIn('decision', self.call())
        self.assertNotIn('decision', self.call(permission_mode='plan'))

    def test_other_chat_or_subagent_cannot_activate_hook(self):
        with patch.object(stop_hook, 'readonly_plan', side_effect=AssertionError('must not read planner')):
            self.assertEqual(self.call(session_id='tech-lead'), {})
            self.assertEqual(self.call(hook_event_name='SubagentStop'), {})

    def test_stale_generation_and_wrong_project_preserve_ownership(self):
        self.put('control', 'coordinator', dict(owner='new-owner', generation=3, stopping=False, efforts=[]))
        before = self.digest()
        self.assertNotIn('decision', self.call())
        self.assertEqual(self.digest(), before)
        self.assertNotIn('decision', self.call(cwd='/tmp'))

    def test_unchanged_continuations_are_bounded_across_turn_ids(self):
        self.assertEqual(self.call()['decision'], 'block')
        self.assertEqual(self.call(turn_id='turn-2', stop_hook_active=True)['decision'], 'block')
        stopped = self.call(turn_id='turn-3', stop_hook_active=True)
        self.assertNotIn('decision', stopped)
        self.assertIn('无执行进展', stopped['systemMessage'])
        self.assertNotIn('decision', self.call(turn_id='turn-4'))

    def test_actual_delivery_progress_resets_continuation_budget(self):
        self.call(); self.call(turn_id='turn-2')
        self.assertNotIn('decision', self.call(turn_id='turn-3'))
        # A real immutable successful check changes the planner's material evidence.
        self.put('check', 'new-check', dict(id='new-check', status='passed', commit='fixed',
                 target_kind='integration', target_id='fixed', created_at='2026-10-25T00:00:01Z'))
        self.assertEqual(self.call(turn_id='turn-4')['decision'], 'block')

    def test_projection_cannot_write_sql_even_accidentally(self):
        store = stop_hook.ReadOnlyProjection(self.root)
        with store.transaction() as db:
            with self.assertRaises(sqlite3.OperationalError):
                db.execute("INSERT INTO events(at,kind,payload) VALUES('now','bad','{}')")

    def test_projection_record_overlay_supports_reads_without_persistence(self):
        projection = stop_hook.ReadOnlyProjection(self.root)
        before = self.digest()
        payload = {'id': 'receipt-1', 'details': {'reason': 'drift'}}
        with projection.transaction() as db:
            record = projection.save_record(db, 'device-absence-invalid', 'receipt-1', payload)
            expected_path = self.root.resolve() / '.agent-runtime/records/device-absence-invalid/receipt-1.json'
            self.assertEqual(record['record_path'], str(expected_path))
            self.assertEqual(record['record_sha256'], hashlib.sha256(
                (stop_hook.canonical_json(payload) + '\n').encode()).hexdigest())
            payload['details']['reason'] = 'caller mutation'
            record['details']['reason'] = 'return mutation'
            observed = projection.read(db, 'device-absence-invalid', 'receipt-1')
            self.assertEqual(observed['details']['reason'], 'drift')
            observed['details']['reason'] = 'reader mutation'
            self.assertEqual(projection.rows(db, 'device-absence-invalid')[0]['details']['reason'], 'drift')
            self.assertFalse(expected_path.exists())
            self.assertEqual(db.execute('SELECT count(*) FROM events').fetchone()[0], 0)
        self.assertEqual(self.digest(), before)
        fresh = stop_hook.ReadOnlyProjection(self.root)
        with fresh.transaction() as db:
            self.assertIsNone(fresh.read(db, 'device-absence-invalid', 'receipt-1'))

    def test_projection_record_rejects_duplicates_and_invalid_identifiers(self):
        self.put('device-absence-invalid', 'persisted', {'id': 'persisted'})
        projection = stop_hook.ReadOnlyProjection(self.root)
        before = self.digest()
        with projection.transaction() as db:
            projection.save_record(db, 'device-absence-invalid', 'overlay', {'id': 'overlay'})
            for key in ('persisted', 'overlay'):
                with self.subTest(duplicate=key), self.assertRaisesRegex(
                        stop_hook.WorkflowError, 'already exists'):
                    projection.save_record(db, 'device-absence-invalid', key, {'id': key})
            for kind, key in (('../escape', 'id'), ('valid', '../escape'), ('', 'id'),
                              ('valid', ''), ('valid', 'with space'), ('valid', '/absolute')):
                with self.subTest(kind=kind, key=key), self.assertRaisesRegex(
                        stop_hook.WorkflowError, 'simple identifier'):
                    projection.save_record(db, kind, key, {'id': key})
            self.assertEqual([r['id'] for r in projection.rows(db, 'device-absence-invalid')],
                             ['overlay', 'persisted'])
        self.assertEqual(self.digest(), before)
        self.assertFalse((self.root / '.agent-runtime/records').exists())

    def test_missing_or_invalid_journal_is_reported_without_creation(self):
        self.db.unlink()
        result = self.call()
        self.assertIn('systemMessage', result)
        self.assertNotIn('decision', result)
        self.assertFalse(self.db.exists())

    def test_symlink_memo_is_rejected(self):
        directory = self.root / '.agent-runtime/supervision'
        directory.mkdir()
        outside = self.root / 'outside'
        outside.write_text('preserve')
        (directory / 'stop-hook-orchestrator-2.json').symlink_to(outside)
        result = self.call()
        self.assertIn('systemMessage', result)
        self.assertNotIn('decision', result)
        self.assertEqual(outside.read_text(), 'preserve')

    def test_active_operations_and_device_recovery_do_not_spin(self):
        plan = dict(actions=[dict(action='follow_check'), dict(action='follow_operation'),
                    dict(action='repair_stalled_action', pending_action=dict(action='reconcile_device'))])
        result, memo = stop_hook.decide(plan, 'fixed', {}, self.binding, self.event,
                                       '2026-10-25T00:00:00+00:00')
        self.assertNotIn('decision', result)
        self.assertEqual(memo['status'], 'waiting')

    def test_cooldown_retries_are_bounded_and_evidence_stays_stable(self):
        self.call(); self.call(turn_id='turn-2'); self.call(turn_id='turn-3')
        result = stop_hook.handle({**self.event, 'turn_id': 'turn-4'}, self.root, self.binding,
                                  at='2026-10-25T00:30:01+00:00')
        self.assertEqual(result['decision'], 'block')

    def test_duplicate_stop_does_not_consume_continuation_budget(self):
        self.assertEqual(self.call()['decision'], 'block')
        self.assertEqual(self.call()['decision'], 'block')
        self.assertEqual(self.call(turn_id='turn-2')['decision'], 'block')
        self.assertNotIn('decision', self.call(turn_id='turn-3'))

    def test_corrupt_memo_or_invalid_event_is_visible(self):
        path = stop_hook.memo_path(self.root, self.binding)
        path.write_text('broken')
        self.assertIn('systemMessage', self.call())
        self.assertIn('systemMessage', self.call(turn_id=None))

    def invocation(self):
        return json.loads((self.root / '.agent-runtime/supervision/'
                          'stop-invocation-orchestrator-2.json').read_text())

    def test_invocation_is_visible_even_if_event_contract_fails_before_plan(self):
        before = self.digest()
        self.call(turn_id=None, last_assistant_message='private conversation')
        record = self.invocation()
        self.assertEqual(record['status'], 'failed')
        self.assertIn('turn_id', record['error'])
        self.assertNotIn('private conversation', json.dumps(record))
        self.assertEqual(self.digest(), before)

    def test_invocation_distinguishes_adapter_entry_from_decision(self):
        self.assertEqual(self.call()['decision'], 'block')
        record = self.invocation()
        self.assertEqual(record['status'], 'decided')
        self.assertEqual(record['decision'], 'block')
        self.assertEqual(record['turn_id'], 'turn-1')

    def test_invocation_records_planner_failure_without_resetting_continuations(self):
        self.call()
        path = stop_hook.memo_path(self.root, self.binding)
        previous = path.read_bytes()
        with patch.object(stop_hook, 'readonly_plan', side_effect=ValueError('planner unavailable')):
            self.call(turn_id='next')
        self.assertEqual(self.invocation()['status'], 'failed')
        self.assertEqual(path.read_bytes(), previous)


if __name__ == '__main__':
    unittest.main()
