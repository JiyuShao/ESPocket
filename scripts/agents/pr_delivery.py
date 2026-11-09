"""PR delivery records in the existing fenced Store; no network or scheduler."""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import copy
import hashlib

import pr_checks
import integration
from state import WorkflowError, now, new_id, canonical_json


BILLING_ANNOTATION = ("The job was not started because recent account payments have failed or your "
                      "spending limit needs to be increased. Please check the 'Billing & plans' "
                      "section in your settings")


def fingerprint(value):
    return hashlib.sha256(canonical_json(value).encode()).hexdigest()


def billing_proof(observation, result, evidence):
    """Validate complete original check/job/annotation evidence, never a waiver."""
    failed = [row for row in result.get('checks', []) if row['conclusion'] in pr_checks.FAILURES]
    if result.get('state') != 'failed' or not failed:
        raise WorkflowError('Current failed CI observation required')
    required = {row['id'] for row in failed if row['source'] == 'check_run'}
    if not required or len(evidence) != len(required):
        raise WorkflowError('Complete failed check-run proof required')
    proven, jobs = set(), {}
    for raw in evidence:
        run, job, annotations = raw.get('check_run', {}), raw.get('job', {}), raw.get('annotations')
        identifier = run.get('id')
        original = next((row for row in observation['check_runs'] if row.get('id') == identifier), None)
        if (identifier not in required or identifier in proven or not original or
                raw.get('read_only') is not True or raw.get('head_sha') != result['head_sha'] or
                any(run.get(key) != original.get(key) for key in
                    ('id', 'name', 'head_sha', 'status', 'conclusion', 'check_suite', 'app', 'output', 'details_url')) or
                run.get('head_sha') != result['head_sha'] or run.get('status') != 'completed' or
                run.get('conclusion') != 'failure' or (run.get('app') or {}).get('slug') != 'github-actions'):
            raise WorkflowError('Failed check proof identity mismatch')
        prefix = 'https://api.github.com/repos/' + observation['repository']
        details = f"https://github.com/{observation['repository']}/actions/runs/{job.get('run_id')}/job/{job.get('id')}"
        if (job.get('head_sha') != result['head_sha'] or job.get('id') != identifier or
                type(job.get('run_id')) is not int or job['run_id'] < 1 or
                job.get('check_run_url') != f'{prefix}/check-runs/{identifier}' or
                run.get('details_url') != details or job.get('status') != 'completed' or
                job.get('conclusion') != 'failure' or type(job.get('runner_id')) is not int or
                job['runner_id'] != 0 or job.get('steps') != []):
            raise WorkflowError('Original unstarted Actions job proof required')
        if (not isinstance(annotations, list) or not annotations or
                type((run.get('output') or {}).get('annotations_count')) is not int or
                (run.get('output') or {}).get('annotations_count') != len(annotations) or
                any(row.get('annotation_level') != 'failure' or row.get('message') != BILLING_ANNOTATION
                    for row in annotations)):
            raise WorkflowError('Complete explicit billing startup annotations required')
        proven.add(identifier)
        jobs[identifier] = job
    for row in failed:
        if row['source'] == 'workflow_run':
            workflow = next(w for w in observation.get('workflow_runs', []) if w['id'] == row['id'])
            if not any(job['run_id'] == workflow['id'] and
                       (next(r for r in observation['check_runs'] if r['id'] == ident).get('check_suite') or {}).get('id')
                       == workflow.get('check_suite_id') for ident, job in jobs.items()):
                raise WorkflowError('Failed workflow lacks matching unstarted job proof')
        elif row['source'] != 'check_run':
            raise WorkflowError('Commit-status or unknown failure cannot become billing wait')


def external_wait(store, owner, generation, thread_id, publication, evidence_paths, recovery_condition):
    if not isinstance(recovery_condition, str) or not recovery_condition.strip():
        raise WorkflowError('Explicit account recovery and fresh CI reobservation condition required')
    raw_evidence = []
    inputs = []
    for path in evidence_paths:
        path = Path(path)
        if not path.is_file() or path.is_symlink():
            raise WorkflowError('Original regular failure evidence files required')
        content = path.read_bytes()
        raw_evidence.append(json.loads(content))
        inputs.append({'path': str(path.resolve()), 'sha256': hashlib.sha256(content).hexdigest()})
    with store.transaction() as db:
        if store.check_coordinator(db, owner, generation).get('stopping'):
            raise WorkflowError('Coordinator stopping; external wait remains unrecorded')
        item = store.read(db, 'pr-delivery', publication)
        if not item or item.get('thread_id') != thread_id or item.get('state') != 'open':
            raise WorkflowError('Current coordinator publication required')
        observation = item['observation']
        policy = json.loads(policy_path(store).read_text())
        result = pr_checks.plan(observation, policy, expected_repository=item['repository'],
                                expected_number=item['pr'], expected_head=item['head_sha'])
        if observation['pull_request'].get('draft') is not True:
            raise WorkflowError('Billing-blocked PR must remain draft')
        billing_proof(observation, result, raw_evidence)
        # Prove billing is the sole blocker; missing/pending/unknown checks stay work.
        probe = copy.deepcopy(observation)
        for key in ('check_runs', 'workflow_runs'):
            for row in probe.get(key, []):
                if row.get('conclusion') in pr_checks.FAILURES:
                    row['conclusion'] = 'success'
        remaining = pr_checks.plan(probe, policy, expected_repository=item['repository'],
                                   expected_number=item['pr'], expected_head=item['head_sha'])
        if remaining.get('ci_passed') is not True:
            raise WorkflowError('Other pending, missing or unknown CI obligations remain')
        identifier = new_id('ci-wait')
        return store.save_record(db, 'pr-external-wait', identifier, {
            'id': identifier, 'created_at': now(), 'owner': owner, 'coordinator_generation': generation,
            'publication': publication, 'thread_id': thread_id, 'head_sha': item['head_sha'],
            'observation': observation, 'observation_sha256': fingerprint(observation),
            'evidence': raw_evidence, 'evidence_sha256': fingerprint(raw_evidence), 'inputs': inputs,
            'policy_sha256': fingerprint(policy), 'recovery_condition': recovery_condition,
            'required_recovery': 'Restore account CI capacity, collect fresh current-head evidence and rerun actual CI; normal ready gates still apply.',
            'ci_passed': False, 'draft': True,
        })


def recorded_wait(store, db, item, policy):
    if pr_checks.validate_policy(policy):
        return None  # Historical billing evidence remains immutable, but is no longer an obligation.
    for row in reversed(store.rows(db, 'pr-external-wait')):
        if row.get('publication') != item['id']:
            continue
        receipt = integration.immutable(store, db, 'pr-external-wait', row['id'])
        if (receipt['thread_id'] != item['thread_id'] or receipt['head_sha'] != item['head_sha'] or
                receipt['observation_sha256'] != fingerprint(item['observation']) or
                receipt['observation_sha256'] != fingerprint(receipt['observation']) or
                receipt['evidence_sha256'] != fingerprint(receipt['evidence']) or
                receipt['policy_sha256'] != fingerprint(policy)):
            continue
        # The durable external condition outlives ordinary observation freshness.
        # Validate the pinned raw observation at its original observation time.
        result = pr_checks.plan(receipt['observation'], policy, expected_repository=item['repository'],
            expected_number=item['pr'], expected_head=item['head_sha'], at=receipt['observation']['observed_at'])
        billing_proof(receipt['observation'], result, receipt['evidence'])
        return receipt
    return None


def policy_path(store):
    return store.root / 'scripts/agents/pr-check-policy.json'


def record(store, owner, generation, thread_id, repository, number, head, evidence_path, integrations=()):
    if not isinstance(repository, str) or not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository):
        raise WorkflowError('repository must be owner/repo')
    if type(number) is not int or number < 1:
        raise WorkflowError('positive PR number required')
    head = pr_checks.full_sha(head)
    observation = json.loads(Path(evidence_path).read_text())
    policy = json.loads(policy_path(store).read_text())
    # Validate the original raw evidence, including freshness. Never accept a
    # caller-authored boolean or an old green result as the CI verdict.
    result = pr_checks.plan(observation, policy, expected_repository=repository,
                            expected_number=number, expected_head=head)
    if result['head_sha'] != head:
        raise WorkflowError('remote PR head differs; reconcile the fixed candidate first')
    key = f'{repository}#{number}'
    with store.transaction() as db:
        current = store.check_coordinator(db, owner, generation)
        if current.get('stopping'):
            raise WorkflowError('Coordinator stopping; PR evidence remains unrecorded')
        previous = store.read(db, 'pr-delivery', key) or {}
        if previous.get('thread_id', thread_id) != thread_id:
            raise WorkflowError('PR delivery belongs to another bound coordinator thread')
        identifiers = sorted(set(integrations) | set(previous.get('integration_ids', [])))
        for identifier in identifiers:
            item = store.read(db, 'integration', identifier)
            if not item or item.get('status') != 'integrated':
                raise WorkflowError('PR must reference an existing successful integration')
            query = subprocess.run(['git', '-C', str(store.root), 'merge-base', '--is-ancestor',
                                    item['commit'], head], capture_output=True)
            if query.returncode != 0:
                raise WorkflowError('PR head must contain the fixed integration; reconcile unknown ancestry')
        pr = observation['pull_request']
        value = {'id': key, 'repository': repository, 'pr': number, 'head_sha': head,
                 'thread_id': thread_id, 'owner': owner, 'coordinator_generation': generation,
                 'integration_ids': identifiers, 'observation': observation, 'recorded_at': now(),
                 'state': 'merged' if pr['state'] == 'closed' and pr.get('merged') is True else 'open'}
        store.put(db, 'pr-delivery', key, value)
        store.event(db, 'pr-delivery-recorded', value)
    return value


def obligations(store, db, thread_id, combinations=(), at=None):
    records = [item for item in store.rows(db, 'pr-delivery') if item.get('thread_id') == thread_id]
    path = policy_path(store)
    if not records and not path.exists():
        return [], []
    try:
        policy = json.loads(path.read_text())
        disabled = pr_checks.validate_policy(policy)
    except (OSError, ValueError) as error:
        return [{'action': 'reconcile_ci_policy', 'reason': str(error)}], []
    actions, waiting = [], []
    def refresh_action(context, disabled, error):
        # Refreshing a remote PR identity/check is an external observation.
        # Mark it explicitly so repeated DNS/transport failures enter the
        # planner's bounded external-wait circuit instead of re-dispatching
        # the same request forever.
        return {**context, 'action': 'refresh_pr_evidence' if disabled else 'refresh_pr_ci',
                'reason': str(error), 'external': True,
                'failure_class': 'remote-evidence', 'raw_failure': str(error)}
    # Selected project policy closes the other missing seam: an integrated batch
    # cannot disappear from finish merely because its PR was never registered.
    if policy.get('require_integrated_publication') is True:
        covered = {key for item in records for key in item.get('integration_ids', [])}
        for item in combinations:
            if item['id'] not in covered:
                actions.append({'action': 'register_pr_delivery', 'integration': item['id'],
                                'commit': item['commit'],
                                'next_step': 'Create/reuse the authorized draft PR and record fresh original PR identity evidence with pr-record'})
    for item in records:
        if item.get('state') == 'merged':
            continue
        context = {'publication': item['id'], 'repository': item['repository'],
                   'pr': item['pr'], 'head_sha': item['head_sha']}
        try:
            receipt = recorded_wait(store, db, item, policy)
        except (WorkflowError, OSError, ValueError, TypeError, KeyError, AttributeError) as error:
            actions.append(refresh_action(context, disabled, error))
            continue
        if receipt:
            waiting.append({**context, 'reason': 'account_ci_startup_blocked', 'external': True,
                'human': True, 'receipt': receipt['id'], 'ci_passed': False,
                'recovery_condition': receipt['recovery_condition'], 'next_step': receipt['required_recovery']})
            continue
        try:
            result = pr_checks.plan(item.get('observation'), policy,
                expected_repository=item['repository'], expected_number=item['pr'],
                expected_head=item['head_sha'], at=at)
        except (ValueError, TypeError, KeyError, AttributeError) as error:
            actions.append(refresh_action(context, disabled, error))
            continue
        actions.extend({**context, **action} for action in result['actions'])
        waiting.extend({**context, **wait, 'external': True, 'human': True} for wait in result['waiting'])
    return actions, waiting
