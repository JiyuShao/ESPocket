"""Fixed product release evidence, using the existing integration journal.

Reports remain attributed producer declarations. This gate neither performs
physical acceptance nor turns a managed command into an authenticated human.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

import integration as flow
import pr_checks
from state import WorkflowError, canonical_json, git, new_id, now


def fingerprint(value):
    return hashlib.sha256(canonical_json(value).encode()).hexdigest()


def snapshot_input(item):
    """A release uses the frozen copy, independently of later develop edits."""
    path = Path(item['snapshot_path'])
    if path.is_symlink() or not path.is_file() or path.stat().st_size != item['bytes'] or flow.digest(path) != item['sha256']:
        raise WorkflowError('Frozen release input changed: ' + str(path))
    return path


def criteria(store, batch):
    result = []
    for ticket in sorted({v['ticket'] for v in batch['ticket_map'].values()}):
        path = store.root / flow.path_name(ticket)
        if path.is_symlink() or not path.resolve().is_relative_to(store.root):
            raise WorkflowError('Unsafe original acceptance ticket')
        text = path.read_text()
        section = re.search(r'^## Acceptance Criteria\s*\n(.*?)(?=^## |\Z)', text, re.M | re.S)
        body = section.group(1) if section else re.split(r'^## (?:Comments|Resolution)\b', text, flags=re.M)[0]
        rows = re.findall(r'^- \[[ xX]\] (.+)$', body, re.M)
        if not rows or len(set(rows)) != len(rows):
            raise WorkflowError('Original ticket requires unique explicit Acceptance Criteria: ' + ticket)
        for row in rows:
            result.append({'ticket': ticket, 'ticket_sha256': flow.digest(path), 'text': row,
                           'criterion': hashlib.sha256(row.encode()).hexdigest()})
    return result


def validated_inputs(store, db, batch_id, build_id):
    batch = flow.immutable(store, db, 'batch', batch_id)
    build = flow.immutable(store, db, 'build', build_id)
    if (batch['status'] != 'frozen' or build['status'] != 'built_candidate' or build['batch_id'] != batch_id
            or build['commit'] != batch['commit'] or build.get('cleanup_unknown') or build.get('error')
            or build.get('patch_set') != 'production'):
        raise WorkflowError('An exact successful production build of this frozen batch is required')
    if not build.get('results') or any(r['exit_code'] != 0 or any(r.get(k) for k in
            ('timed_out', 'interrupted', 'error', 'cleanup_error', 'cleanup_unknown')) for r in build['results']):
        raise WorkflowError('Production build execution or cleanup failed')
    flow.verify_logs(build)
    check = flow.verified_check(store, db, batch['check_id'], commit=batch['commit'])
    if check['target_kind'] != 'integration' or not any(flow.is_unified_check(a) for a in check['commands']):
        raise WorkflowError('Release requires the exact combined host check')
    for identifier in batch['delivery_ids']:
        flow.accepted_delivery(store, db, identifier)
    for category in ('configuration', 'profiles'):
        for item in batch[category]:
            snapshot_input(item)
    candidate = flow.candidate_manifest(build['candidate']['directory'])
    if candidate != build['candidate']:
        raise WorkflowError('Candidate differs from its immutable build record')
    if candidate['artifacts']['inputs/sdkconfig.original']['sha256'] not in {x['sha256'] for x in batch['configuration']}:
        raise WorkflowError('Candidate configuration differs from frozen configuration')
    return batch, build, candidate


def freeze(store, owner, generation, batch_id, build_id, worktree, branch, repository, main_base,
           profile, *, predecessor=None):
    """Bind a pre-existing release branch; never select mutable develop at publish."""
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository):
        raise WorkflowError('Repository must be owner/repo')
    if not branch.startswith('release/') or branch == 'release/':
        raise WorkflowError('A dedicated release/<batch> branch is required')
    with flow.integration_writer(store), store.transaction() as db:
        current = store.check_coordinator(db, owner, generation)
        if current.get('stopping'):
            raise WorkflowError('Coordinator stopping')
        batch, build, candidate = validated_inputs(store, db, batch_id, build_id)
        source, commit = flow.clean_worktree(store, worktree, batch['commit'], branch)
        flow.commit_id(source, main_base)
        flow.ancestor(source, main_base, commit)
        if git(source, 'rev-parse', commit + '^{tree}') != batch['tree']:
            raise WorkflowError('Release tree differs from frozen batch')
        inputs = [x for x in batch['profiles'] if x['path'] == str(Path(profile).resolve())]
        if len(inputs) != 1:
            raise WorkflowError('Acceptance mapping must be an exact frozen profile')
        expected = criteria(store, batch)
        mapping = json.loads(snapshot_input(inputs[0]).read_text()).get('release_acceptance')
        if not isinstance(mapping, list) or len(mapping) != len(expected):
            raise WorkflowError('Frozen profile must map every original acceptance criterion')
        identities = {(x['ticket'], x['criterion']) for x in expected}
        if {(x.get('ticket'), x.get('criterion')) for x in mapping} != identities:
            raise WorkflowError('Acceptance mapping differs from original ticket criteria')
        if any(x.get('kind') not in ('check', 'test', 'manual', 'restore') for x in mapping):
            raise WorkflowError('Unsupported acceptance evidence kind')
        if not {'manual', 'restore'} <= {x['kind'] for x in mapping}:
            raise WorkflowError('Product release requires explicit manual and final restoration evidence')
        if predecessor:
            old = flow.immutable(store, db, 'release', predecessor)
            if old['repository'] != repository:
                raise WorkflowError('Repair predecessor belongs to another repository')
            flow.ancestor(source, old['commit'], commit)
            if commit == old['commit']:
                raise WorkflowError('Repair requires a new fixed release commit')
        pr_checks.validate_policy(json.loads((store.root / 'scripts/agents/pr-check-policy.json').read_text()))
        payload = {'id': new_id('release'), 'created_at': now(), 'repository': repository,
                   'batch_id': batch_id, 'build_id': build_id, 'worktree': str(source), 'branch': branch,
                   'commit': commit, 'tree': batch['tree'], 'main_base': main_base,
                   'batch_sha256': batch['record_sha256'], 'build_sha256': build['record_sha256'],
                   'candidate': candidate, 'criteria': expected, 'mapping': mapping,
                   'policy_sha256': flow.digest(store.root / 'scripts/agents/pr-check-policy.json'),
                   'predecessor': predecessor, 'status': 'frozen', 'physical_validation': False}
        payload['binding'] = fingerprint(payload)
        operation = store.reserve_operation(db, owner, generation, {'integration': 1}, 'Freeze product release ' + commit)
        record = store.save_record(db, 'release', payload['id'], payload)
        store.finish_operation(db, operation['id'], {'release_id': record['id']})
        return record


def evidence_for(store, db, release, references):
    if not isinstance(references, list) or len(references) != len(release['mapping']):
        raise WorkflowError('Evidence must cover every original criterion exactly once')
    expected = {(x['ticket'], x['criterion']): x['kind'] for x in release['mapping']}
    seen, records = set(), []
    device_identity = None
    for ref in references:
        key = (ref.get('ticket'), ref.get('criterion'))
        if key not in expected or key in seen:
            raise WorkflowError('Unexpected or duplicate criterion evidence')
        seen.add(key)
        kind = expected[key]
        if kind == 'check':
            check = flow.verified_check(store, db, ref['attempt'], commit=release['commit'])
            if check['target_kind'] != 'integration':
                raise WorkflowError('Criterion requires a combined check')
            records.append({'criterion': list(key), 'kind': kind, 'record_sha256': check['record_sha256']})
            continue
        attempt = flow.immutable(store, db, 'device_attempt', ref['attempt'])
        if (attempt.get('status') != 'RECORDED' or attempt.get('returncode') != 0
                or attempt.get('cleanup_ok') is not True or attempt.get('stage') != kind
                or attempt.get('purpose') != 'acceptance' or attempt.get('recovery') is not False
                or attempt.get('acceptance_eligible') is not True or attempt.get('batch') != release['batch_id']):
            raise WorkflowError('Criterion requires an eligible cleaned-up managed ' + kind + ' attempt')
        if attempt.get('data_conditions') != flow.immutable(store, db, 'batch', release['batch_id'])['data']:
            raise WorkflowError('Managed evidence data conditions differ from frozen release')
        candidate = attempt.get('candidate', {})
        images = {name: item['sha256'] for name, item in release['candidate']['artifacts'].items()
                  if name in release['candidate']['flash_files'].values()}
        if not any(candidate.get('sha256') == value and Path(candidate.get('path', '')).resolve() ==
                   (Path(release['candidate']['directory']) / name).resolve() for name, value in images.items()):
            raise WorkflowError('Managed evidence belongs to another candidate image')
        report_path = Path(attempt['report_path'])
        if report_path.is_symlink() or flow.digest(report_path) != attempt.get('report_sha256'):
            raise WorkflowError('Managed report is missing or changed')
        report = json.loads(report_path.read_text())
        if report != attempt.get('report'):
            raise WorkflowError('Managed report differs from immutable attempt')
        declaration = report.get('release_acceptance', {})
        if (report.get('status') not in ('PASS', 'pass') or declaration.get('binding') != release['binding']
                or key not in {(x.get('ticket'), x.get('criterion')) for x in declaration.get('criteria', [])}
                or declaration.get('candidate_manifest_sha256') != release['candidate']['manifest_sha256']
                or not isinstance(declaration.get('observation'), str) or not declaration['observation'].strip()):
            raise WorkflowError('Managed evidence lacks the exact release/criterion observation')
        if kind == 'manual' and (report.get('physical_verified') is not True or 'native_report' in report
                or not isinstance(declaration.get('observer'), str) or not declaration['observer'].strip()):
            raise WorkflowError('Manual acceptance requires an attributed observer declaration')
        project = json.loads((Path(release['candidate']['directory']) / 'project_description.json').read_text())['project_name']
        expected_image = release['candidate']['artifacts'][project + '.elf']['sha256'][:9]
        if (report.get('hello_image') != expected_image or attempt.get('expected_image') != expected_image
                or not report.get('device_identity')):
            raise WorkflowError('Managed evidence lacks candidate hello/device identity')
        identity = (attempt['device_id'], attempt['lease_generation'], attempt['coordinator_generation'],
                    canonical_json(report['device_identity']))
        if device_identity is not None and identity != device_identity:
            raise WorkflowError('Acceptance evidence mixes device reservations')
        device_identity = identity
        from device import closure_id
        closure = flow.immutable(store, db, 'device-closure', closure_id(attempt['device_id'], attempt['lease_generation']))
        lease = closure['lease']
        current = store.read(db, 'device', attempt['device_id'])
        operation = store.read(db, 'operation', (current or {}).get('operation_id'))
        # Historical acceptance remains fixed when the board is reserved again.
        # A currently unresolved reservation still blocks promotion independently.
        if (not current or current.get('state') != 'released' or current.get('command')
                or current.get('historical_execution_unknown') or current.get('restore_ok') is not True
                or current.get('identity') != report['device_identity']
                or current.get('generation', 0) < attempt['lease_generation']
                or not operation or operation.get('status') != 'released'):
            raise WorkflowError('Current device reservation restoration/release is unproven or UNKNOWN')
        if (attempt['id'] not in lease.get('attempts', []) or lease.get('state') != 'released'
                or lease.get('generation') != attempt['lease_generation'] or lease.get('restore_ok') is not True
                or lease.get('coordinator_generation') != attempt['coordinator_generation']
                or lease.get('batch') != release['batch_id'] or lease.get('build_id') != release['build_id']
                or lease.get('identity') != report['device_identity'] or lease.get('expected_image') != expected_image
                or lease.get('candidate') != candidate
                or closure.get('attempts', {}).get(attempt['id']) != attempt['record_sha256']
                or closure.get('operation', {}).get('id') != lease.get('operation_id')
                or closure.get('operation', {}).get('status') != 'released'
                or lease.get('historical_execution_unknown') or lease.get('command')):
            raise WorkflowError('Device reservation restoration/release is unproven or UNKNOWN')
        if kind == 'restore':
            from device import FINAL_CHECKS
            operation = closure['operation']
            if (any(report.get(k) is not True for k in FINAL_CHECKS) or lease.get('final_state') != report
                    or lease.get('attempts', [None])[-1] != attempt['id']
                    or closure.get('restore_attempt') != attempt['id']
                    or not operation or operation.get('status') != 'released'):
                raise WorkflowError('Final restoration evidence is incomplete')
        if not any(p['sha256'] == attempt.get('profile', {}).get('sha256') for p in
                   flow.immutable(store, db, 'batch', release['batch_id'])['profiles']):
            raise WorkflowError('Managed evidence profile differs from frozen profile')
        records.append({'criterion': list(key), 'kind': kind, 'record_sha256': attempt['record_sha256'],
                        'closure_sha256': closure['record_sha256']})
    return records


def remote_gate(release, observation):
    stamp = datetime.fromisoformat(observation['observed_at'])
    age = (datetime.now(timezone.utc) - stamp).total_seconds()
    if stamp.tzinfo is None or age < -5 or age > 300:
        raise WorkflowError('Remote protection observation is stale')
    if (observation['repository'] != release['repository'] or observation['main'] != release['main_base']
            or observation['head'] != release['commit']):
        raise WorkflowError('Remote main/base or release head drift')
    protection = observation['protection']
    reviews = protection.get('required_pull_request_reviews')
    if not isinstance(reviews, dict) or protection.get('enforce_admins', {}).get('enabled') is not True:
        raise WorkflowError('Effective protection must require PRs without administrator bypass')
    # Eligibility, code-owner and conversation obligations cannot be inferred
    # from a count of caller-provided approval booleans. Retain the candidate.
    if (type(reviews.get('required_approving_review_count')) is not int or reviews['required_approving_review_count'] != 0
            or reviews.get('require_code_owner_reviews') or protection.get('required_conversation_resolution', {}).get('enabled')):
        raise WorkflowError('Required approval/conversation eligibility is not supported by this REST gate')
    supported = {'pull_request', 'required_status_checks', 'non_fast_forward', 'deletion'}
    rules = observation['rules']
    if not isinstance(rules, list) or any(x.get('type') not in supported for x in rules):
        raise WorkflowError('Unsupported effective repository rules')
    if any(protection.get(k, {}).get('enabled') for k in
           ('required_signatures', 'required_linear_history', 'allow_force_pushes', 'allow_deletions')):
        raise WorkflowError('Unsupported signature/history or unsafe push/deletion protection')
    status_rules = protection.get('required_status_checks') or {}
    required_checks = list(status_rules.get('checks', []))
    if set(status_rules.get('contexts', [])) - {c.get('context') for c in required_checks}:
        raise WorkflowError('Legacy required check context lacks integration identity proof')
    for rule in rules:
        params = rule.get('parameters', {})
        if rule['type'] == 'pull_request' and (params.get('required_approving_review_count') != 0
                or params.get('require_code_owner_review') or params.get('required_review_thread_resolution')):
            raise WorkflowError('Unsupported effective approval rule')
        if rule['type'] == 'required_status_checks':
            required_checks.extend({'context': c['context'], 'app_id': c.get('integration_id')} for c in params['required_status_checks'])
    if observation['checks'].get('total_count') != len(observation['checks'].get('check_runs', [])):
        raise WorkflowError('Incomplete remote check listing')
    for required in required_checks:
        matches = [c for c in observation['checks']['check_runs'] if c.get('name') == required.get('context')
                   and c.get('head_sha') == release['commit'] and
                   (required.get('app_id') in (None, -1) or c.get('app', {}).get('id') == required['app_id'])]
        if not matches or any(type(c.get('id')) is not int for c in matches):
            raise WorkflowError('Required remote check is missing, failed or ambiguous: ' + str(required.get('context')))
        latest_id = max(c['id'] for c in matches)
        latest = [c for c in matches if c['id'] == latest_id]
        if len(latest) != 1 or latest[0].get('status') != 'completed' or latest[0].get('conclusion') != 'success':
            raise WorkflowError('Latest required remote check failed or is incomplete: ' + str(required.get('context')))



def plan(store, owner, generation, release_id, references, api):
    """Read-only decision. No absence, build, report or physical result is minted."""
    result = {'release_id': release_id, 'status': 'blocked', 'blockers': [], 'physical_validation': False,
              'ci_passed': False, 'merge': 'user_only'}
    try:
        with store.transaction() as db:
            current = store.check_coordinator(db, owner, generation)
            if current.get('stopping'):
                raise WorkflowError('Coordinator stopping')
            release = flow.immutable(store, db, 'release', release_id)
            batch, build, candidate = validated_inputs(store, db, release['batch_id'], release['build_id'])
            if (batch['record_sha256'] != release['batch_sha256'] or build['record_sha256'] != release['build_sha256']
                    or candidate != release['candidate'] or criteria(store, batch) != release['criteria']):
                raise WorkflowError('Frozen release source, candidate or original acceptance drift')
            source, _ = flow.clean_worktree(store, release['worktree'], release['commit'], release['branch'])
            if git(source, 'rev-parse', release['commit'] + '^{tree}') != release['tree']:
                raise WorkflowError('Release tree drift')
            receipts = evidence_for(store, db, release, references)
        if f'{api.owner}/{api.repo}' != release['repository']:
            raise WorkflowError('Remote client repository differs from release')
        observation = api.release_observation(release['branch'])
        remote_gate(release, observation)
        # Requiring main to be an ancestor makes the actual --no-ff merge tree
        # exactly the candidate tree; a divergent base needs a new combination.
        flow.ancestor(source, observation['main'], release['commit'])
        if release.get('predecessor'):
            flow.ancestor(source, release['commit'], observation['develop'])
        policy_path = store.root / 'scripts/agents/pr-check-policy.json'
        if flow.digest(policy_path) != release['policy_sha256']:
            raise WorkflowError('Original PR policy changed since release freeze')
        policy = json.loads(policy_path.read_text())
        disabled = pr_checks.validate_policy(policy)
        if not disabled:
            raise WorkflowError('This gate requires explicit user_disabled CI policy; ordinary CI needs its full PR policy adapter')
        result.update(status='ready', binding=release['binding'], commit=release['commit'], tree=release['tree'],
                      main_base=release['main_base'], evidence=receipts, observation=observation,
                      limitations=['Managed manual observations are attributed declarations, not host-authenticated human identity.',
                                   'Approval/code-owner/conversation rules outside the supported subset retain the candidate.',
                                   'Cloud CI is user disabled, not passed; actual merge remains the user responsibility.'])
    except (WorkflowError, OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
        result['blockers'].append(str(error))
    return result


def publish(store, owner, generation, release_id, references, api, title, body):
    """Only the gate can reach the private main PR transport; never merge."""
    with flow.integration_writer(store):
        decision = plan(store, owner, generation, release_id, references, api)
        if decision['status'] != 'ready':
            return decision
        with store.transaction() as db:
            current = store.check_coordinator(db, owner, generation)
            if current.get('stopping'):
                raise WorkflowError('Coordinator stopping')
            release = flow.immutable(store, db, 'release', release_id)
            operation = store.reserve_operation(db, owner, generation, {'integration': 1}, 'Publish product release ' + release_id)
        pr, error = None, None
        try:
            pr = api._protected_pr(base='main', head=release['branch'], base_sha=release['main_base'],
                                   head_sha=release['commit'], batch=release_id, title=title, body=body, write=True)
            if (not isinstance(pr, dict) or not pr.get('html_url') or pr.get('base', {}).get('sha') != release['main_base']
                    or pr.get('head', {}).get('sha') != release['commit']):
                raise WorkflowError('Published PR identity was not confirmed; reconcile the retained remote result')
        except (WorkflowError, OSError, ValueError, KeyError, TypeError, RuntimeError) as failure:
            error = str(failure)
        with store.transaction() as db:
            store.check_coordinator(db, owner, generation)
            record = store.save_record(db, 'release-publication', new_id('release-publication'), {
                'release_id': release_id, 'created_at': now(), 'status': 'failed' if error else 'published',
                'error': error, 'decision': decision, 'pull_request': pr, 'merge_sha': None,
                'physical_validation': False, 'ci_passed': False})
            store.finish_operation(db, operation['id'], {'publication': record['record_path'], 'status': record['status']})
            return record


def observe_merge(store, owner, generation, publication_id, api):
    """Record a user merge only after its real Git parents/tree are available."""
    with flow.integration_writer(store):
        with store.transaction() as db:
            current = store.check_coordinator(db, owner, generation)
            if current.get('stopping'):
                raise WorkflowError('Coordinator stopping')
            publication = flow.immutable(store, db, 'release-publication', publication_id)
            if publication['status'] != 'published':
                raise WorkflowError('A confirmed gate publication is required')
            fixed = flow.immutable(store, db, 'release', publication['release_id'])
            validated_inputs(store, db, fixed['batch_id'], fixed['build_id'])
        if f'{api.owner}/{api.repo}' != fixed['repository']:
            raise WorkflowError('Remote repository differs from publication')
        pr = api.pull_request(publication['pull_request']['number'])
        if (pr.get('state') != 'closed' or pr.get('merged') is not True
                or pr.get('html_url') != publication['pull_request']['html_url']
                or pr.get('head', {}).get('sha') != fixed['commit']
                or pr.get('head', {}).get('ref') != fixed['branch']
                or pr.get('base', {}).get('ref') != 'main'
                or any(pr.get(side, {}).get('repo', {}).get('full_name') != fixed['repository'] for side in ('head', 'base'))):
            raise WorkflowError('PR has not recorded the exact user merge')
        commit = flow.commit_id(store.root, pr.get('merge_commit_sha'))
        parents = git(store.root, 'show', '-s', '--format=%P', commit).split()
        tree = git(store.root, 'rev-parse', commit + '^{tree}')
        if parents != [fixed['main_base'], fixed['commit']] or tree != fixed['tree']:
            raise WorkflowError('Actual user merge parents or content differ; original release evidence cannot be reused')
        flow.ancestor(store.root, commit, api.ref('main').sha)
        with store.transaction() as db:
            current = store.check_coordinator(db, owner, generation)
            if current.get('stopping'):
                raise WorkflowError('Coordinator stopping')
            return store.save_record(db, 'release-merge', new_id('release-merge'), {
                'release_id': fixed['id'], 'publication_id': publication_id,
                'publication_sha256': publication['record_sha256'], 'observed_at': now(),
                'status': 'merged', 'merge_sha': commit, 'parents': parents, 'tree': tree,
                'candidate_manifest_sha256': fixed['candidate']['manifest_sha256'],
                'pull_request': pr, 'physical_validation': False, 'ci_passed': False})
