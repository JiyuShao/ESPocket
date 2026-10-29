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
