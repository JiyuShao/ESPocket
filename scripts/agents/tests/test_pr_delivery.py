"""Billing startup waits use original immutable evidence and actual public CLI."""
import copy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys
import unittest

from scripts.agents.tests import test_control as fixtures
import control
import pr_delivery


class BillingWaitTest(unittest.TestCase):
    setUp = fixtures.ControlTests.setUp
    git = fixtures.ControlTests.git
    write_instruction = fixtures.ControlTests.write_instruction
    pr_fixture = fixtures.ControlTests.pr_fixture
    record_pr = fixtures.ControlTests.record_pr
    plan = fixtures.ControlTests.plan
    actions = fixtures.ControlTests.actions

    def billing_fixture(self):
        observation = self.pr_fixture()
        run = observation['check_runs'][0]
        run.update(app={'slug': 'github-actions', 'id': 15368}, check_suite={'id': 10},
                   output={'annotations_count': 1},
                   details_url='https://github.com/owner/repo/actions/runs/11/job/1')
        raw = {'read_only': True, 'head_sha': self.baseline, 'check_run': copy.deepcopy(run),
               'annotations': [{'annotation_level': 'failure', 'message': pr_delivery.BILLING_ANNOTATION}],
               'job': {'id': 1, 'run_id': 11, 'head_sha': self.baseline, 'runner_id': 0,
                       'steps': [], 'status': 'completed', 'conclusion': 'failure',
                       'check_run_url': 'https://api.github.com/repos/owner/repo/check-runs/1'}}
        self.pr_evidence.write_text(json.dumps(observation))
        self.record_pr()
        self.raw = self.root / '.agent-runtime/billing.json'
        self.raw.write_text(json.dumps(raw))
        return observation, raw

    def cli(self, *extras):
        return subprocess.run([sys.executable, '-B', str(Path(control.__file__).with_name('run.py')),
            'control', '--root', str(self.root), 'pr-external-wait', '--owner', 'main',
            '--generation', '1', '--thread-id', 'coordinator', '--publication', 'owner/repo#6',
            '--evidence', str(self.raw), '--recovery-condition',
            'Account owner restores billing; reobserve current head and run actual new CI', *extras],
            capture_output=True, text=True)

    def test_user_disabled_policy_retires_billing_obligation_but_preserves_receipt(self):
        observation, _ = self.billing_fixture()
        receipt_result = self.cli()
        self.assertEqual(receipt_result.returncode, 0, receipt_result.stderr)
        receipt = json.loads(receipt_result.stdout)
        receipt_path = Path(receipt['record_path'])
        before = receipt_path.read_bytes()
        policy_path = self.root / 'scripts/agents/pr-check-policy.json'
        policy_path.write_text(json.dumps({'required_checks': ['validate'], 'cloud_ci': 'user_disabled',
            'decision_id': 'disable-paid-pr-checks-20261029-01', 'reason': 'User disabled paid CI'}))
        result = self.plan()
        self.assertFalse(any(w.get('reason') == 'account_ci_startup_blocked' for w in result['waiting']))
        self.assertEqual([a['action'] for a in result['actions']], ['mark_pr_ready'])
        self.assertNotEqual(self.cli().returncode, 0)  # Cannot create a new billing obligation.
        observation['pull_request']['draft'] = False
        self.pr_evidence.write_text(json.dumps(observation))
        self.record_pr()
        self.assertTrue(self.plan()['can_finish'])
        wait = next(w for w in self.plan()['waiting'] if w['reason'] == 'await_user_merge')
        self.assertFalse(wait['ci_passed'])
        later = (datetime.now(timezone.utc) + timedelta(minutes=6)).isoformat()
        self.assertIn('refresh_pr_evidence', self.actions(at=later))
        self.assertEqual(receipt_path.read_bytes(), before)
        # Bad disabled policy is work even when its old receipt exists.
        policy_path.write_text(json.dumps({'cloud_ci': 'user_disabled'}))
        self.assertIn('reconcile_ci_policy', self.actions())
        self.assertEqual(receipt_path.read_bytes(), before)

    def test_real_cli_durable_external_wait_preserves_raw_failure_and_never_ready(self):
        observation, raw = self.billing_fixture()
        before = self.store.get('pr-delivery', 'owner/repo#6')
        result = self.cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        receipt = json.loads(result.stdout)
        self.assertFalse(receipt['ci_passed'])
        self.assertTrue(receipt['draft'])
        self.assertEqual(receipt['observation'], observation)
        self.assertEqual(receipt['evidence'], [raw])
        self.assertEqual(self.store.get('pr-delivery', 'owner/repo#6'), before)
        # Caller input files are no longer authority once original bytes are pinned.
        self.raw.write_text('{}')
        self.pr_evidence.write_text('{}')
        later = (datetime.now(timezone.utc) + timedelta(days=20)).isoformat()
        plan = self.plan(at=later)
        self.assertNotIn('inspect_failed_ci', [x['action'] for x in plan['actions']])
        self.assertNotIn('mark_pr_ready', [x['action'] for x in plan['actions']])
        wait = next(x for x in plan['waiting'] if x.get('receipt') == receipt['id'])
        self.assertFalse(wait['ci_passed'])
        self.assertTrue(wait['external'])
        Path(receipt['record_path']).write_text('{}')
        self.assertIn('refresh_pr_ci', self.actions(at=later))

    def test_billing_wait_rejects_missing_or_mixed_original_startup_proof(self):
        observation, original = self.billing_fixture()
        mutations = [
            lambda r: r['job'].update(runner_id=9),
            lambda r: r['job'].update(steps=[{'name': 'compile', 'conclusion': 'failure'}]),
            lambda r: r['job'].update(head_sha='f' * 40),
            lambda r: r['job'].update(run_id=12),
            lambda r: r['job'].update(check_run_url='https://api.github.com/repos/other/repo/check-runs/1'),
            lambda r: r['check_run'].update(id=2),
            lambda r: r['check_run']['output'].update(annotations_count=2),
            lambda r: r.update(annotations=[]),
            lambda r: r['annotations'][0].update(message='Compiler failed'),
            lambda r: r.update(read_only=False),
        ]
        for mutate in mutations:
            raw = copy.deepcopy(original)
            mutate(raw)
            self.raw.write_text(json.dumps(raw))
            result = self.cli()
            self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertEqual(self.store.list('pr-external-wait'), [])
        self.raw.write_text(json.dumps(original))
        self.assertNotEqual(self.cli('--generation', '2').returncode, 0)
        with self.store.transaction() as db:
            coordinator = self.store.read(db, 'control', 'coordinator')
            self.store.put(db, 'control', 'coordinator', {**coordinator, 'stopping': True})
        self.assertNotEqual(self.cli().returncode, 0)

    def test_any_new_observation_identity_invalidates_wait_and_success_restores_normal_gates(self):
        observation, _ = self.billing_fixture()
        self.assertEqual(self.cli().returncode, 0)
        for key, value in [('id', 2), ('status', 'queued'), ('conclusion', 'success')]:
            changed = copy.deepcopy(observation)
            changed['check_runs'][0][key] = value
            self.pr_evidence.write_text(json.dumps(changed))
            self.record_pr()
            self.assertFalse(any(x.get('reason') == 'account_ci_startup_blocked' for x in self.plan()['waiting']))
        changed = copy.deepcopy(observation)
        changed['pull_request']['head']['sha'] = 'e' * 40
        changed['checks_head_sha'] = 'e' * 40
        changed['check_runs'][0]['head_sha'] = 'e' * 40
        self.pr_evidence.write_text(json.dumps(changed))
        pr_delivery.record(self.store, 'main', 1, 'coordinator', 'owner/repo', 6, 'e' * 40, self.pr_evidence)
        self.assertIn('inspect_failed_ci', self.actions())
        changed = copy.deepcopy(observation)
        changed['check_runs'][0]['conclusion'] = 'success'
        self.pr_evidence.write_text(json.dumps(changed))
        self.record_pr()
        self.assertIn('mark_pr_ready', self.actions())

    def test_wait_does_not_hide_independent_dispatch_or_incomplete_ci(self):
        observation, raw = self.billing_fixture()
        observation['check_runs'].append({'id': 2, 'name': 'other', 'head_sha': self.baseline,
                                          'status': 'queued', 'conclusion': None})
        self.pr_evidence.write_text(json.dumps(observation))
        self.record_pr()
        self.assertNotEqual(self.cli().returncode, 0)
        observation['check_runs'].pop()
        self.pr_evidence.write_text(json.dumps(observation))
        self.record_pr()
        self.assertEqual(self.cli().returncode, 0)
        sibling = self.root / self.effort / 'issues/02-work.md'
        sibling.write_text('# Sibling\n**Status:** ready-for-agent\n**Blocked by:** None.\n')
        self.assertIn('dispatch', self.actions())

    def test_aggregate_workflow_requires_matching_job_and_complete_proof(self):
        observation, raw = self.billing_fixture()
        policy = {'required_checks': ['validate'], 'required_suites': [
            {'workflow': '.github/workflows/host-check.yml', 'events': ['push'], 'checks': ['validate']}]}
        (self.root / 'scripts/agents/pr-check-policy.json').write_text(json.dumps(policy))
        observation['workflow_runs'] = [{'id': 11, 'head_sha': self.baseline,
            'path': '.github/workflows/host-check.yml', 'event': 'push', 'check_suite_id': 10,
            'status': 'completed', 'conclusion': 'failure'}]
        self.pr_evidence.write_text(json.dumps(observation))
        self.record_pr()
        self.assertEqual(self.cli().returncode, 0)
        observation['workflow_runs'][0]['id'] = 12
        self.pr_evidence.write_text(json.dumps(observation))
        self.record_pr()
        self.assertNotEqual(self.cli().returncode, 0)
        observation['statuses'] = [{'id': 9, 'context': 'required-status', 'state': 'failure'}]
        self.pr_evidence.write_text(json.dumps(observation))
        self.record_pr()
        self.assertNotEqual(self.cli().returncode, 0)


class PRMergeabilityGateTest(unittest.TestCase):
    """Actual observe CLI -> pr-record CLI -> backend/Engine, offline only."""
    setUp = fixtures.ControlTests.setUp
    git = fixtures.ControlTests.git
    write_instruction = fixtures.ControlTests.write_instruction
    pr_fixture = fixtures.ControlTests.pr_fixture
    plan = fixtures.ControlTests.plan
    actions = fixtures.ControlTests.actions

    def prepare(self):
        import pr_checks
        self.raw = self.pr_fixture(draft=True, conclusion='success')
        self.policy = {'required_checks': ['validate'], 'cloud_ci': 'user_disabled',
                       'decision_id': 'offline-fixture-user-decision', 'reason': 'User disabled paid CI'}
        self.policy_path = self.root / 'scripts/agents/pr-check-policy.json'
        self.policy_path.write_text(json.dumps(self.policy))
        config = self.root / '.codex/config.toml'
        config.parent.mkdir(parents=True, exist_ok=True)
        config.write_text('[workflow_engine]\nenabled = true\n')
        return pr_checks

    def ingest(self, pr=None, error=None):
        import contextlib
        import io
        from unittest.mock import patch
        import pr_checks
        from scripts.agents.tests.test_pr_checks import API
        api = API([pr, pr])
        output = io.StringIO()
        args = ['observe', '--owner', 'owner', '--repo', 'repo', '--pr', '6',
                '--policy', str(self.policy_path)]
        with patch.object(pr_checks, 'GitHubAPI', return_value=api), contextlib.redirect_stdout(output):
            if error:
                with patch.object(api, '_request', side_effect=error):
                    code = pr_checks.main(args)
                self.assertEqual(code, 2)
            else:
                self.assertEqual(pr_checks.main(args), 0)
                self.assertEqual(api.calls, [('GET', 'repos/owner/repo/pulls/6')] * 2)
        self.pr_evidence.write_text(output.getvalue())
        self.record_cli()
        return json.loads(output.getvalue())

    def record_cli(self, *extra):
        result = subprocess.run([sys.executable, '-B', control.__file__, '--root', str(self.root),
            'pr-record', '--owner', 'main', '--generation', '1', '--thread-id', 'coordinator',
            '--repository', 'owner/repo', '--pr', '6', '--head', self.baseline,
            '--observation', str(self.pr_evidence), *extra], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def engine(self):
        import workflow_engine
        return workflow_engine.WorkflowEngine(self.store, 'main', 1, 'coordinator', enabled=True).reconcile()

    def test_clean_dirty_unknown_and_draft_conversion_reach_original_engine(self):
        self.prepare()
        pr = self.raw['pull_request']
        for mergeable, state, expected in ((True, 'clean', 'mark_pr_ready'),
                (False, 'dirty', 'resolve_pr_conflicts'), (None, 'unknown', 'refresh_pr_mergeability'),
                (True, 'blocked', 'mark_pr_ready')):
            with self.subTest(state=state):
                pr.update(mergeable=mergeable, mergeable_state=state)
                self.ingest(pr)
                result = self.engine()
                self.assertFalse(result['can_finish'])
                self.assertIn(expected, [a['action'] for a in result['actions']])
                self.assertFalse(any(a.get('ci_passed') for a in result['actions']))
        pr['draft'] = False
        self.ingest(pr)
        result = self.engine()
        self.assertTrue(result['can_finish'])
        self.assertFalse(next(w for w in result['waiting'] if w['reason'] == 'await_user_merge')['ci_passed'])

    def test_actual_engine_cli_uses_explicit_coordinator_thread_for_pr_gate(self):
        self.prepare()
        pr = self.raw['pull_request']
        pr.update(mergeable=False, mergeable_state='dirty')
        self.ingest(pr)
        import workflow_engine
        args = [sys.executable, '-B', workflow_engine.__file__, '--root', str(self.root),
                '--owner', 'main', '--generation', '1', 'reconcile', '--thread-id', 'coordinator']
        result = subprocess.run(args, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        plan = json.loads(result.stdout)
        self.assertFalse(plan['can_finish'])
        self.assertIn('resolve_pr_conflicts', [a['action'] for a in plan['actions']])
        missing = subprocess.run(args[:-2], capture_output=True, text=True)
        self.assertEqual(missing.returncode, 2)

    def test_failed_api_invalidates_green_and_unknown_retry_is_bounded_idempotent(self):
        from github_api import GitHubAPIError
        self.prepare()
        pr = self.raw['pull_request']
        pr['draft'] = False
        self.ingest(pr)
        self.assertTrue(self.engine()['can_finish'])
        self.ingest(error=GitHubAPIError('timeout', 'offline fixture'))
        result = self.engine()
        self.assertFalse(result['can_finish'])
        action = next(a for a in result['actions'] if a['action'] == 'refresh_pr_mergeability')
        self.assertTrue(action['deferred'])
        before = self.store.get('pr-delivery', 'owner/repo#6')
        with self.store.transaction() as db:
            events_before = db.execute('SELECT count(*) FROM events').fetchone()[0]
        self.record_cli()
        self.assertEqual(before, self.store.get('pr-delivery', 'owner/repo#6'))
        with self.store.transaction() as db:
            self.assertEqual(events_before, db.execute('SELECT count(*) FROM events').fetchone()[0])
        for _ in range(2):
            self.ingest(error=GitHubAPIError('timeout', 'offline fixture'))
        self.assertIn('reconcile_pr_mergeability', [a['action'] for a in self.engine()['actions']])
        later = (datetime.now(timezone.utc) + timedelta(minutes=6)).isoformat()
        self.assertIn('reconcile_pr_mergeability', self.actions(at=later))
        self.ingest(pr)
        self.assertTrue(self.engine()['can_finish'])

    def test_remote_base_updates_expiration_and_closed_or_merged_lifecycle(self):
        pr_checks = self.prepare()
        pr = self.raw['pull_request']
        self.ingest(pr)
        previous = self.store.get('pr-delivery', 'owner/repo#6')
        pr['base']['sha'] = 'c' * 40
        pr.update(mergeable=None, mergeable_state='unknown')
        observation = self.ingest(pr)
        result = pr_checks.plan(observation, self.policy, expected_repository='owner/repo',
            expected_number=6, expected_head=self.baseline, expected_base=previous['base_sha'])
        self.assertEqual(result['actions'][0]['action'], 'refresh_pr_evidence')
        self.assertIn('refresh_pr_mergeability', self.actions())
        pr.update(mergeable=True, mergeable_state='clean', draft=False)
        self.ingest(pr)
        self.assertTrue(self.engine()['can_finish'])
        later = (datetime.now(timezone.utc) + timedelta(minutes=6)).isoformat()
        self.assertIn('refresh_pr_evidence', self.actions(at=later))
        pr.update(state='closed', merged=False)
        self.ingest(pr)
        self.assertIn('reconcile_pr_state', [a['action'] for a in self.engine()['actions']])
        pr['merged'] = True
        self.ingest(pr)
        self.assertTrue(self.engine()['can_finish'])
        self.assertEqual(self.store.get('pr-delivery', 'owner/repo#6')['state'], 'merged')

    def test_normal_ci_api_failure_and_late_old_green_cannot_restore_readiness(self):
        from github_api import GitHubAPIError
        self.prepare()
        self.policy = {'required_checks': ['validate'],
                       'conditional_checks': [{'name': 'build', 'paths': ['firmware/*']}]}
        self.policy_path.write_text(json.dumps(self.policy))
        self.raw['pull_request']['draft'] = False
        old = copy.deepcopy(self.raw)
        self.pr_evidence.write_text(json.dumps(self.raw))
        self.record_cli()
        self.assertTrue(self.engine()['can_finish'])
        self.ingest(error=GitHubAPIError('permission', 'offline failure'))
        self.assertFalse(self.engine()['can_finish'])
        self.pr_evidence.write_text(json.dumps(old))
        before = self.store.get('pr-delivery', 'owner/repo#6')
        with self.assertRaisesRegex(control.WorkflowError, 'Older PR observation'):
            pr_delivery.record(self.store, 'main', 1, 'coordinator', 'owner/repo', 6,
                               self.baseline, self.pr_evidence)
        self.assertEqual(before, self.store.get('pr-delivery', 'owner/repo#6'))

    def test_backoff_deadline_is_consumed_by_real_planner_without_new_observation(self):
        self.prepare()
        pr = self.raw['pull_request']
        pr.update(mergeable=None, mergeable_state='unknown')
        self.ingest(pr)
        result = self.plan()
        action = next(a for a in result['actions'] if a['action'] == 'refresh_pr_mergeability')
        self.assertTrue(action['deferred'])
        later = (datetime.fromisoformat(action['not_before']) + timedelta(seconds=1)).isoformat()
        action = next(a for a in self.plan(at=later)['actions'] if a['action'] == 'refresh_pr_mergeability')
        self.assertFalse(action.get('deferred', False))
        self.assertFalse(self.plan(at=later)['can_finish'])

    def test_observed_remote_head_drift_invalidates_previously_ready_candidate(self):
        self.prepare()
        pr = self.raw['pull_request']
        pr['draft'] = False
        self.ingest(pr)
        self.assertTrue(self.engine()['can_finish'])
        pr['head']['sha'] = 'd' * 40
        self.ingest(pr)
        self.assertFalse(self.engine()['can_finish'])
        self.assertIn('refresh_pr_evidence', [a['action'] for a in self.engine()['actions']])
        pr.update(state='closed', merged=True)
        self.ingest(pr)
        self.assertFalse(self.engine()['can_finish'])
        self.assertEqual(self.store.get('pr-delivery', 'owner/repo#6')['state'], 'open')

    def test_same_sha_ref_retarget_cannot_ready_or_close_original_delivery(self):
        self.prepare()
        pr = self.raw['pull_request']
        pr['draft'] = False
        self.ingest(pr)
        self.assertTrue(self.engine()['can_finish'])
        expected = {side: pr[side]['ref'] for side in ('base', 'head')}
        for side, wrong in (('base', 'main'), ('head', 'other-branch')):
            for state, draft, merged in (('open', False, False), ('open', True, False),
                                          ('closed', False, True)):
                with self.subTest(side=side, state=state, draft=draft):
                    pr[side]['ref'] = wrong
                    pr.update(state=state, draft=draft, merged=merged)
                    snapshot = self.ingest(pr)
                    current = self.store.get('pr-delivery', 'owner/repo#6')
                    self.assertEqual(current['expected_base_ref'], expected['base'])
                    self.assertEqual(current['expected_head_ref'], expected['head'])
                    self.assertEqual(current[side + '_ref'], wrong)
                    self.assertEqual(current['observation'], snapshot)
                    self.assertEqual(current['state'], 'open')
                    result = self.engine()
                    self.assertFalse(result['can_finish'])
                    self.assertIn('reconcile_pr_identity', [a['action'] for a in result['actions']])
                    self.assertNotIn('mark_pr_ready', [a['action'] for a in result['actions']])
                    self.assertFalse(any(w.get('reason') == 'await_user_merge' for w in result['waiting']))
                    # Restoring the genuine remote refs recovers the same delivery.
                    pr[side]['ref'] = expected[side]
                    pr.update(state='open', draft=False, merged=False)
                    self.ingest(pr)
                    self.assertTrue(self.engine()['can_finish'])
        pr.update(state='closed', merged=True)
        self.ingest(pr)
        self.assertEqual(self.store.get('pr-delivery', 'owner/repo#6')['state'], 'merged')
        self.assertTrue(self.engine()['can_finish'])

    def test_legacy_refs_require_explicit_registration_including_merged_record(self):
        self.prepare()
        pr = self.raw['pull_request']
        pr.update(state='closed', merged=True, draft=False)
        self.ingest(pr)
        with self.store.transaction() as db:
            item = self.store.read(db, 'pr-delivery', 'owner/repo#6')
            item.pop('expected_base_ref')
            item.pop('expected_head_ref')
            self.store.put(db, 'pr-delivery', item['id'], item)
        self.assertFalse(self.engine()['can_finish'])
        self.assertIn('reconcile_pr_identity', [a['action'] for a in self.engine()['actions']])
        self.ingest(pr)  # A fresh same-ref read cannot silently bless a legacy record.
        self.assertFalse(self.engine()['can_finish'])
        from github_api import GitHubAPIError
        self.ingest(error=GitHubAPIError('timeout', 'offline legacy fixture'))
        self.ingest(pr)  # A failed read must not erase the explicit-registration obligation.
        self.assertFalse(self.engine()['can_finish'])
        self.record_cli('--expected-base-ref', 'develop', '--expected-head-ref', 'feature/test')
        self.assertTrue(self.engine()['can_finish'])

    def test_explicit_ref_reregistration_is_paired_and_matches_fresh_evidence(self):
        from state import WorkflowError
        self.prepare()
        pr = self.raw['pull_request']
        pr['draft'] = False
        self.ingest(pr)
        pr['base']['ref'] = 'authorized-other-base'
        self.ingest(pr)
        self.assertFalse(self.engine()['can_finish'])
        for fields in ({'expected_base_ref': 'authorized-other-base'},
                       {'expected_base_ref': 'main', 'expected_head_ref': 'feature/test'}):
            before = self.store.get('pr-delivery', 'owner/repo#6')
            with self.assertRaises(WorkflowError):
                pr_delivery.record(self.store, 'main', 1, 'coordinator', 'owner/repo', 6,
                                   self.baseline, self.pr_evidence, **fields)
            self.assertEqual(before, self.store.get('pr-delivery', 'owner/repo#6'))
        self.record_cli('--expected-base-ref', 'authorized-other-base',
                        '--expected-head-ref', 'feature/test')
        self.assertTrue(self.engine()['can_finish'])
        registered = self.store.get('pr-delivery', 'owner/repo#6')
        self.assertEqual(registered['expected_base_ref'], 'authorized-other-base')
