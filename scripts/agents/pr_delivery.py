"""PR delivery records in the existing fenced Store; no network or scheduler."""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess

import pr_checks
from state import WorkflowError, now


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
        if not isinstance(policy, dict):
            raise ValueError('CI policy must be an object')
    except (OSError, ValueError) as error:
        return [{'action': 'reconcile_ci_policy', 'reason': str(error)}], []
    actions, waiting = [], []
    # Selected project policy closes the other missing seam: an integrated batch
    # cannot disappear from finish merely because its PR was never registered.
    if policy.get('require_integrated_publication') is True:
        covered = {key for item in records for key in item.get('integration_ids', [])}
        for item in combinations:
            if item['id'] not in covered:
                actions.append({'action': 'register_pr_delivery', 'integration': item['id'],
                                'commit': item['commit'],
                                'next_step': 'Create/reuse the authorized draft PR and record fresh original CI evidence with pr-record'})
    for item in records:
        if item.get('state') == 'merged':
            continue
        context = {'publication': item['id'], 'repository': item['repository'],
                   'pr': item['pr'], 'head_sha': item['head_sha']}
        try:
            result = pr_checks.plan(item.get('observation'), policy,
                expected_repository=item['repository'], expected_number=item['pr'],
                expected_head=item['head_sha'], at=at)
        except (ValueError, TypeError, KeyError, AttributeError) as error:
            actions.append({**context, 'action': 'refresh_pr_ci', 'reason': str(error)})
            continue
        actions.extend({**context, **action} for action in result['actions'])
        waiting.extend({**context, **wait, 'external': True, 'human': True} for wait in result['waiting'])
    return actions, waiting
