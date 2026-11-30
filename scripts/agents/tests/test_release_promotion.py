"""Simulated product acceptance only: real Git, builder/managed child processes,
and a fake REST server. No hardware, real human acceptance or network is used.
"""
import copy
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import integration as flow
import release_promotion as release
import device
from github_api import GitHubAPI
from state import WorkflowError, git
from scripts.agents.tests import test_integration as fixtures


BUILDER = '''import argparse, hashlib, json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--workspace');p.add_argument('--sdkconfig');p.add_argument('--patch-set');a=p.parse_args()
root=Path(a.workspace)/'candidate';root.mkdir(parents=True)
snapshot={'fixture':'SIMULATED PRODUCT INPUTS, NOT A PRODUCTION BUILD'}
fingerprint=hashlib.sha256(json.dumps(snapshot,sort_keys=True,separators=(',',':')).encode()).hexdigest()
snapshot['input_fingerprint']=fingerprint
files={'configuration/sdkconfig':b'prepared', 'configuration/dependencies.lock':b'locked',
 'flasher_args.json':json.dumps({'flash_files':{'0x10000':'app.bin'}}).encode(),
 'flash_args':b'0x10000 app.bin', 'project_description.json':b'{"project_name":"app"}',
 'inputs/input-snapshot.json':json.dumps(snapshot).encode(),
 'inputs/sdkconfig.original':Path(a.sdkconfig).read_bytes(), 'app.elf':b'SIMULATED ELF', 'app.bin':b'SIMULATED BIN'}
manifest={'schema_version':1,'status':'built_candidate','image_kind':'product_candidate','deployed':False,'physical_validation':False,
 'extensions':{'profile':'standalone','count':0,'redistributable':True},
 'reliability_fixture':None,'patch_set':'production','input_fingerprint':fingerprint,'flash_files':{'0x10000':'app.bin'},'artifacts':{}}
manifest['image_identity']=hashlib.sha256(json.dumps({key:manifest.get(key) for key in ('image_kind','input_fingerprint','patch_set','reliability_fixture')},sort_keys=True,separators=(',',':')).encode()).hexdigest()
for name,content in files.items():
 path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(content)
 manifest['artifacts'][name]={'bytes':len(content),'sha256':hashlib.sha256(content).hexdigest()}
(root/'manifest.json').write_text(json.dumps(manifest))
print('SIMULATED builder fixture produced archive')
'''


class Response:
    def __init__(self, value):
        self.value = value

    def read(self):
        return json.dumps(self.value).encode()


class ReleaseTest(unittest.TestCase):
    # Reuse setup/helpers without inheriting or duplicating its existing tests.
    delivery = fixtures.IntegrationTest.delivery
    checked = fixtures.IntegrationTest.checked
    accepted = fixtures.IntegrationTest.accepted

    def setUp(self):
        fixtures.IntegrationTest.setUp(self)
        self.ticket = self.root / self.claim['ticket']
        self.ticket.parent.mkdir(parents=True)
        self.ticket.write_text('# Fixture\n\n## Acceptance Criteria\n\n- [ ] Physical interaction observed\n- [ ] Final state restored\n')
        self.rows = ['Physical interaction observed', 'Final state restored']
        mapping = [{'ticket': self.claim['ticket'], 'criterion': hashlib.sha256(text.encode()).hexdigest(), 'kind': kind}
                   for text, kind in zip(self.rows, ['manual', 'restore'])]
        (self.root / 'profile.json').write_text(json.dumps({'fixture': 'simulated', 'release_acceptance': mapping}))
        builder = self.root / 'scripts/firmware/build_patched_firmware.py'
        builder.parent.mkdir(parents=True)
        builder.write_text(BUILDER)
        policy = self.root / 'scripts/agents/pr-check-policy.json'
        policy.parent.mkdir(parents=True)
        policy.write_text(json.dumps({'cloud_ci': 'user_disabled', 'decision_id': 'SIMULATED-USER-DECISION',
                                      'reason': 'Offline fixture only', 'required_checks': ['host-check']}))
        git(self.root, 'add', '.')
        git(self.root, 'commit', '-qm', 'Explicit simulated release acceptance fixture')
        self.batch_metadata['data'] = {'mode': 'preserve', 'backup': 'fixture-backup', 'rollback': 'fixture-rollback'}
        self.batch, self.delivered, _ = fixtures.IntegrationTest.batch(self)
        git(self.root, 'branch', '-m', 'develop')
        git(self.root, 'branch', 'main', self.baseline)
        self.release_tree = self.directory / 'release-A'
        git(self.root, 'worktree', 'add', '-qb', 'release/A', str(self.release_tree), self.batch['commit'])
        self.build_number = 0
        self.build = self.build_batch(self.batch, self.root)
        self.fixed = release.freeze(self.store, 'main', 1, self.batch['id'], self.build['id'], self.release_tree,
                                    'release/A', 'o/r', self.baseline, self.root / 'profile.json')
        self.refs = self.managed_evidence(self.fixed)
        self.requests, self.writes = [], []
        self.protection = {'enforce_admins': {'enabled': True},
                           'required_pull_request_reviews': {'required_approving_review_count': 0}}
        self.rules, self.check_runs = [], []
        self.pr = None
        self.api = GitHubAPI('o', 'r', token='FAKE', opener=self.rest)

    def build_batch(self, batch, source):
        self.build_number += 1
        result = flow.build(self.store, 'main', 1, batch['id'], self.directory / ('build-' + str(self.build_number)),
                            source / 'config.txt')
        self.assertEqual(result['status'], 'built_candidate', result)
        return result

    def managed_evidence(self, fixed):
        candidate = fixed['candidate']
        image = Path(candidate['directory']) / 'app.bin'
        profile = next(x for x in self.store.get('batch', fixed['batch_id'])['profiles'])
        manager = device.DeviceManager(self.store, 'main', 1)
        expected_image = candidate['artifacts']['app.elf']['sha256'][:9]
        request = {'purpose': 'acceptance', 'device_id': 'fixture-board', 'identity': {'serial': 'SIMULATED'},
                   'port': '/dev/never-opened-release-fixture', 'holder': 'offline-fixture', 'batch': fixed['batch_id'],
                   'build_id': fixed['build_id'], 'expected_image': expected_image,
                   'candidate': {'path': str(image), 'sha256': flow.digest(image)},
                   'profile': {'path': profile['snapshot_path'], 'sha256': profile['sha256']},
                   'data_conditions': self.store.get('batch', fixed['batch_id'])['data'],
                   'recovery_conditions': {'final_image': expected_image}}
        lease = manager.acquire(request)
        def run(stage):
            report = {'status': 'PASS', 'device_identity': request['identity'], 'hello_image': expected_image,
                      'identity_kind': 'product-candidate',
                      'candidate_manifest_sha256': candidate['manifest_sha256'],
                      'artifact_sha256': request['candidate']['sha256'],
                      'physical_verified': stage == 'manual',
                      'release_acceptance': {'binding': fixed['binding'], 'candidate_manifest_sha256': candidate['manifest_sha256'],
                        'criteria': fixed['mapping'], 'observer': 'SIMULATED OBSERVER, NOT A HUMAN ACCEPTANCE',
                        'observation': 'Simulated test data generated in an actual managed child process'}}
            if stage == 'preflight':
                report.update(data_conditions_checked=True, backup_ready=True, rollback_ready=True, external_port_free=True,
                              partition_table_sha256='fixture-partition', deployed_artifact_sha256=request['candidate']['sha256'])
            if stage == 'restore':
                report.update({k: True for k in device.FINAL_CHECKS})
            path = self.directory / (fixed['id'] + '-' + str(lease['generation']) + '-' + stage + '.json')
            command = [sys.executable, '-c', "import os;open(os.environ['ESPOCKET_DEVICE_REPORT'],'x').write(" + repr(json.dumps(report)) + ")"]
            result = manager.run('fixture-board', lease['token'], lease['generation'], command,
                                 stage=stage, report_path=path, port_check=lambda _: None, timeout=10)
            self.assertEqual(result['status'], 'RECORDED', result)
            return result
        run('preflight')
        manual, restore = run('manual'), run('restore')
        manager.release('fixture-board', lease['token'], lease['generation'])
        return [{'ticket': item['ticket'], 'criterion': item['criterion'],
                 'attempt': (manual if item['kind'] == 'manual' else restore)['id']} for item in fixed['mapping']]

    def rest(self, request, timeout):
        self.requests.append((request.method, request.full_url))
        url = request.full_url
        if '/git/ref/heads/' in url:
            ref = url.split('/git/ref/heads/', 1)[1]
            return Response({'object': {'sha': git(self.root, 'rev-parse', ref)}})
        if '/branches/main/protection' in url:
            return Response(copy.deepcopy(self.protection))
        if '/rules/branches/main?' in url:
            return Response(copy.deepcopy(self.rules))
        if '/check-runs?' in url:
            return Response({'total_count': len(self.check_runs), 'check_runs': self.check_runs})
        if request.method == 'GET' and '/pulls/1' in url:
            return Response(self.pr)
        if request.method == 'GET' and '/pulls?' in url:
            return Response([] if self.pr is None else [self.pr])
        if request.method in ('POST', 'PATCH') and '/pulls' in url:
            payload = json.loads(request.data)
            self.writes.append((request.method, payload))
            self.pr = {'number': 1, 'state': 'open', 'merged': False, 'draft': False, 'html_url': 'https://example.invalid/SIMULATED/1',
                       'body': payload['body'], 'base': {'ref': 'main', 'sha': self.baseline, 'repo': {'full_name': 'o/r'}},
                       'head': {'ref': payload.get('head', self.fixed['branch']), 'sha': git(self.root, 'rev-parse', payload.get('head', self.fixed['branch'])),
                                'repo': {'full_name': 'o/r'}}}
            return Response(self.pr)
        raise AssertionError((request.method, url))

    def decision(self, fixed=None, refs=None):
        return release.plan(self.store, 'main', 1, (fixed or self.fixed)['id'], self.refs if refs is None else refs, self.api)

    def advance(self):
        for name in ('B', 'C'):
            (self.root / (name + '.txt')).write_text(name)
            git(self.root, 'add', '.')
            git(self.root, 'commit', '-qm', 'develop ' + name)

    def test_invalid_disabled_policy_cannot_freeze_or_publish(self):
        policy = self.root / 'scripts/agents/pr-check-policy.json'
        valid = json.loads(policy.read_text())
        invalid = [{'cloud_ci': 'user_disabled'}]
        for key in ('decision_id', 'reason'):
            invalid.extend([{k: v for k, v in valid.items() if k != key}, {**valid, key: '  '}])
        invalid.extend({**valid, **update} for update in (
            {'required_checks': []}, {'required_checks': 'host-check'},
            {'conditional_checks': [{'name': 'bad', 'paths': []}]},
            {'required_suites': {}}, {'required_suites': [{'workflow': 'host', 'events': ['invalid'], 'checks': ['host']}]},
            {'accepted_conclusions': {'host': ['failure']}}, {'require_integrated_publication': 'yes'}))
        for value in invalid:
            with self.subTest(policy=value):
                policy.write_text(json.dumps(value))
                with self.assertRaises(ValueError):
                    release.freeze(self.store, 'main', 1, self.batch['id'], self.build['id'], self.release_tree,
                                   'release/A', 'o/r', self.baseline, self.root / 'profile.json')
                self.assertEqual(self.writes, [])
        policy.write_text(json.dumps(valid))

    def test_legacy_invalid_frozen_policy_blocks_real_plan_and_publish(self):
        # Model a legacy immutable freeze made before full policy validation.
        # Its observations still come from real managed children, not PASS flags.
        policy = self.root / 'scripts/agents/pr-check-policy.json'
        valid = json.loads(policy.read_text())
        for index, value in enumerate(({'cloud_ci': 'user_disabled'}, {**valid, 'reason': ' '},
                                       {**valid, 'required_suites': [{'workflow': 'host'}]})):
            with self.subTest(policy=value):
                policy.write_text(json.dumps(value))
                legacy = {k: v for k, v in self.fixed.items() if k not in ('record_path', 'record_sha256', 'binding')}
                legacy.update(id='release-legacy-invalid-' + str(index), policy_sha256=flow.digest(policy))
                legacy['binding'] = release.fingerprint(legacy)
                with self.store.transaction() as db:
                    fixed = self.store.save_record(db, 'release', legacy['id'], legacy)
                refs = self.managed_evidence(fixed)
                decision = release.publish(self.store, 'main', 1, fixed['id'], refs, self.api, 'Fixture', 'Fixture')
                self.assertEqual(decision['status'], 'blocked', decision)
                self.assertFalse(decision['ci_passed'])
                self.assertEqual(self.writes, [])
        policy.write_text(json.dumps(valid))

    def test_missing_or_tampered_old_closure_blocks_publication(self):
        attempt = self.store.get('device_attempt', self.refs[0]['attempt'])
        key = device.closure_id(attempt['device_id'], attempt['lease_generation'])
        closure = self.store.get('device-closure', key)
        path = Path(closure['record_path']); original = path.read_bytes()
        for content in (None, b'{"status":"PASS"}'):
            with self.subTest(content=content):
                if content is None:
                    path.unlink()
                else:
                    path.write_bytes(content)
                decision = release.publish(self.store, 'main', 1, self.fixed['id'], self.refs, self.api, 'Fixture', 'Fixture')
                self.assertEqual(decision['status'], 'blocked', decision)
                self.assertEqual(self.writes, [])
                path.write_bytes(original)
        with self.store.transaction() as db:
            db.execute('DELETE FROM objects WHERE kind=? AND id=?', ('device-closure', key))
        self.assertEqual(self.decision()['status'], 'blocked')
        self.assertEqual(self.writes, [])

    def test_A_acceptance_survives_later_B_acceptance_and_release(self):
        self.assertEqual(self.decision()['status'], 'ready')
        self.advance()
        commit = git(self.root, 'rev-parse', 'HEAD')
        check = flow.check(self.store, 'main', 1, 'integration-checker', [self.argv], ['Simulated B'],
                           worktree=self.root, commit=commit)
        batch = flow.freeze(self.store, 'main', 1, self.root, commit, [self.delivered['id']], check['id'], self.batch_metadata)
        build = self.build_batch(batch, self.root)
        source = self.directory / 'release-B'
        git(self.root, 'worktree', 'add', '-qb', 'release/B', str(source), commit)
        fixed = release.freeze(self.store, 'main', 1, batch['id'], build['id'], source,
                               'release/B', 'o/r', self.baseline, self.root / 'profile.json')
        self.managed_evidence(fixed)
        self.assertNotEqual(self.store.get('device', 'fixture-board')['batch'], self.fixed['batch_id'])
        decision = self.decision()
        self.assertEqual(decision['status'], 'ready', decision)
        self.assertFalse(decision['ci_passed'])
        self.assertEqual(self.writes, [])
        # A later diagnostic reservation must also retain its closure when
        # finalized through the existing managed recovery-restore consumer.
        current = self.store.get('device', 'fixture-board')
        keys = ('device_id', 'identity', 'port', 'holder', 'expected_image', 'candidate',
                'profile', 'data_conditions', 'recovery_conditions')
        request = {key: current[key] for key in keys}
        request.update(purpose='diagnostic', diagnostic_reason='SIMULATED later recovery fixture', batch='diagnostic-C')
        manager = device.DeviceManager(self.store, 'main', 1)
        lease = manager.acquire(request)
        self.assertEqual(self.decision()['status'], 'blocked')
        manager.run('fixture-board', lease['token'], lease['generation'], [sys.executable, '-c', 'raise SystemExit(7)'],
                    stage='preflight', report_path=self.directory / 'C-failed.json', port_check=lambda _: None, timeout=10)
        self.assertEqual(self.decision()['status'], 'blocked')
        report = self.directory / 'C-restored.json'
        command = [sys.executable, '-c', "import os;open(os.environ['ESPOCKET_DEVICE_REPORT'],'x').write(" +
                   repr(json.dumps(current['final_state'])) + ")"]
        restored = manager.run('fixture-board', lease['token'], lease['generation'], command,
                    stage='restore', recovery=True, confirmed_stopped=True, report_path=report,
                    port_check=lambda _: None, timeout=10)
        self.assertEqual(restored['status'], 'RECORDED', restored)
        manager.recover('fixture-board', attempt_id=restored['id'])
        self.assertEqual(self.decision()['status'], 'ready')
        self.assertFalse(restored['acceptance_eligible'])
        self.assertEqual(self.writes, [])

    def test_freeze_A_develop_B_C_promotes_only_A_and_reuses_same_PR(self):
        self.advance()
        before = (git(self.root, 'rev-parse', 'main'), git(self.root, 'rev-parse', 'develop'))
        decision = self.decision()
        self.assertEqual(decision['status'], 'ready', decision)
        for _ in range(2):
            publication = release.publish(self.store, 'main', 1, self.fixed['id'], self.refs, self.api, 'SIMULATED', 'Fixture')
            self.assertEqual(publication['status'], 'published', publication)
            self.assertFalse(publication['ci_passed'])
            self.assertIsNone(publication['merge_sha'])
            self.assertEqual(publication['pull_request']['head']['sha'], self.batch['commit'])
        self.assertEqual([x[0] for x in self.writes], ['POST', 'PATCH'])
        self.assertEqual(before, (git(self.root, 'rev-parse', 'main'), git(self.root, 'rev-parse', 'develop')))
        self.assertNotEqual(before[1], self.fixed['commit'])

    def test_missing_checkbox_or_caller_PASS_cannot_publish(self):
        for refs in ([], [{'status': 'PASS', 'physical_verified': True}], self.refs[:1], self.refs + self.refs):
            with self.subTest(refs=refs):
                self.assertEqual(self.decision(refs=refs)['status'], 'blocked')
        self.assertEqual(self.writes, [])

    def test_managed_report_file_tampering_and_unregistered_records_are_rejected(self):
        attempt = self.store.get('device_attempt', self.refs[0]['attempt'])
        path = Path(attempt['report_path'])
        original = path.read_bytes()
        path.write_text('{"status":"PASS"}')
        self.assertIn('changed', str(self.decision()['blockers']))
        path.write_bytes(original)
        refs = copy.deepcopy(self.refs)
        refs[0]['attempt'] = 'handwritten-PASS'
        self.assertEqual(self.decision(refs=refs)['status'], 'blocked')

    def test_wrapped_nonphysical_and_wrong_stage_or_reservation_fail_closed(self):
        original = self.store.get('device_attempt', self.refs[0]['attempt'])
        for update in ({'stage': 'test'}, {'batch': 'other'}, {'lease_generation': 9}, {'candidate': {'path': '/other', 'sha256': 'x'}},
                       {'purpose': 'diagnostic'}, {'recovery': True}, {'acceptance_eligible': False}, {'cleanup_ok': False}):
            with self.subTest(update=update):
                value = {**original, **update, 'id': 'device-attempt-altered-' + str(len(self.store.list('device_attempt')))}
                for key in ('record_path', 'record_sha256'):
                    value.pop(key, None)
                with self.store.transaction() as db:
                    saved = self.store.save_record(db, 'device_attempt', value['id'], value)
                refs = copy.deepcopy(self.refs); refs[0]['attempt'] = saved['id']
                self.assertEqual(self.decision(refs=refs)['status'], 'blocked')
        # A genuinely managed wrapper with physical_verified=false cannot gain
        # physical acceptance merely by selecting the manual mapping.
        report = copy.deepcopy(original['report']); report['physical_verified'] = False
        report['native_report'] = {'status': 'PASS'}
        path = self.directory / 'wrapped.json'; path.write_text(json.dumps(report))
        value = {**original, 'id': 'device-attempt-wrapped', 'report': report, 'report_path': str(path), 'report_sha256': flow.digest(path)}
        for key in ('record_path', 'record_sha256'):
            value.pop(key, None)
        with self.store.transaction() as db:
            self.store.save_record(db, 'device_attempt', value['id'], value)
        refs = copy.deepcopy(self.refs); refs[0]['attempt'] = value['id']
        self.assertIn('Manual acceptance', str(self.decision(refs=refs)['blockers']))

    def test_UNKNOWN_unrestored_or_retained_command_blocks_without_mutation(self):
        original = self.store.get('device', 'fixture-board')
        for update in ({'historical_execution_unknown': True}, {'restore_ok': False}, {'command': {'pgid': 1}}, {'state': 'recovery'}):
            with self.subTest(update=update):
                with self.store.transaction() as db:
                    self.store.put(db, 'device', 'fixture-board', {**original, **update})
                self.assertIn('unproven or UNKNOWN', str(self.decision()['blockers']))
        with self.store.transaction() as db:
            self.store.put(db, 'device', 'fixture-board', original)

    def test_original_ticket_profile_candidate_and_source_drift_reject_old_evidence(self):
        self.ticket.write_text(self.ticket.read_text() + '\nChanged original conditions\n')
        self.assertIn('acceptance drift', str(self.decision()['blockers']))
        # Restore only fixture bytes, not any real ticket.
        self.ticket.write_text('# Fixture\n\n## Acceptance Criteria\n\n- [ ] Physical interaction observed\n- [ ] Final state restored\n')
        candidate = Path(self.fixed['candidate']['directory']) / 'app.bin'
        candidate.write_bytes(b'tampered')
        self.assertIn('identity', str(self.decision()['blockers']))

    def test_frozen_profile_snapshot_drift_is_rejected(self):
        profile = self.batch['profiles'][0]
        Path(profile['snapshot_path']).write_text('{}')
        self.assertIn('Frozen release input changed', str(self.decision()['blockers']))

    def test_remote_base_head_and_merge_content_drift_reject_old_evidence(self):
        git(self.root, 'update-ref', 'refs/heads/main', self.fixed['commit'])
        self.assertIn('drift', str(self.decision()['blockers']))
        git(self.root, 'update-ref', 'refs/heads/main', self.baseline)
        git(self.release_tree, 'commit', '--allow-empty', '-qm', 'changed release head')
        self.assertIn('commit drift', str(self.decision()['blockers']))

    def test_rules_checks_approval_and_transport_errors_retain_candidate(self):
        for update in ({'required_pull_request_reviews': None}, {'enforce_admins': {'enabled': False}},
                       {'required_pull_request_reviews': {'required_approving_review_count': 1}}):
            with self.subTest(update=update):
                original = copy.deepcopy(self.protection); self.protection.update(update)
                self.assertEqual(self.decision()['status'], 'blocked'); self.protection = original
        self.rules = [{'type': 'unknown_future_rule'}]
        self.assertIn('Unsupported', str(self.decision()['blockers'])); self.rules = []
        self.protection['required_status_checks'] = {'checks': [{'context': 'validate', 'app_id': 1}]}
        self.assertIn('missing, failed', str(self.decision()['blockers']))
        self.check_runs = [{'id': 1, 'name': 'validate', 'head_sha': self.fixed['commit'], 'status': 'completed', 'conclusion': 'success', 'app': {'id': 1}}]
        self.assertEqual(self.decision()['status'], 'ready')
        self.check_runs[0]['conclusion'] = 'failure'
        self.assertEqual(self.decision()['status'], 'blocked')
        with mock.patch.object(self.api, 'release_observation', side_effect=OSError('protection unavailable')):
            self.assertIn('unavailable', str(self.decision()['blockers']))
        self.assertEqual(self.writes, [])

    def test_acceptance_fix_requires_develop_return_and_new_binding(self):
        self.advance()
        git(self.release_tree, 'checkout', '-qb', 'release/A-fix')
        (self.release_tree / 'code/value.txt').write_text('other\n')
        git(self.release_tree, 'commit', '-qam', 'acceptance fix')
        fixed_commit = git(self.release_tree, 'rev-parse', 'HEAD')
        check = flow.check(self.store, 'main', 1, 'integration-checker', [self.argv], ['Simulated release fixture'],
                           worktree=self.release_tree, commit=fixed_commit)
        batch = flow.freeze(self.store, 'main', 1, self.release_tree, fixed_commit, [self.delivered['id']], check['id'], self.batch_metadata)
        build = self.build_batch(batch, self.release_tree)
        fixed = release.freeze(self.store, 'main', 1, batch['id'], build['id'], self.release_tree,
                                'release/A-fix', 'o/r', self.baseline, self.release_tree / 'profile.json', predecessor=self.fixed['id'])
        self.assertNotEqual(fixed['binding'], self.fixed['binding'])
        self.assertEqual(self.decision(fixed=fixed, refs=self.refs)['status'], 'blocked')
        refs = self.managed_evidence(fixed)
        self.assertIn('ancestry', str(self.decision(fixed=fixed, refs=refs)['blockers']))
        git(self.root, 'merge', '--no-ff', '--no-edit', fixed_commit)
        self.assertEqual(self.decision(fixed=fixed, refs=refs)['status'], 'ready')
        self.assertNotEqual(fixed['commit'], git(self.root, 'rev-parse', 'develop'))

    def test_supported_public_CLI_is_readonly_plan_and_blocked_without_evidence(self):
        evidence = self.directory / 'empty-evidence.json'; evidence.write_text('[]')
        args = ['--root', str(self.root), '--owner', 'main', '--generation', '1', 'release-plan',
                '--release', self.fixed['id'], '--evidence', str(evidence)]
        with mock.patch('github_api.GitHubAPI', return_value=self.api), mock.patch('sys.stdout', new_callable=io.StringIO) as output:
            self.assertEqual(flow.main(args), 1)
        self.assertEqual(json.loads(output.getvalue())['status'], 'blocked')
        self.assertEqual(self.requests, [])


    def test_later_failed_check_cannot_reuse_old_green_and_stale_rules_block(self):
        self.protection['required_status_checks'] = {'checks': [{'context': 'validate', 'app_id': 1}]}
        self.check_runs = [{'id': 1, 'name': 'validate', 'head_sha': self.fixed['commit'],
                           'status': 'completed', 'conclusion': 'success', 'app': {'id': 1}},
                          {'id': 2, 'name': 'validate', 'head_sha': self.fixed['commit'],
                           'status': 'completed', 'conclusion': 'failure', 'app': {'id': 1}}]
        self.assertIn('Latest required', str(self.decision()['blockers']))
        observation = self.api.release_observation(self.fixed['branch'])
        observation['observed_at'] = '2000-01-01T00:00:00+00:00'
        with mock.patch.object(self.api, 'release_observation', return_value=observation):
            self.assertIn('stale', str(self.decision()['blockers']))

    def test_main_public_CLI_rejects_and_publish_failure_is_immutable(self):
        import github_api
        body = self.directory / 'body.md'; body.write_text('Fixture')
        args = ['--owner', 'o', '--repo', 'r', 'pr', '--base', 'main', '--head', 'release/A',
                '--base-sha', self.baseline, '--head-sha', self.fixed['commit'], '--batch', 'A',
                '--title', 'Fixture', '--body-file', str(body), '--write']
        with mock.patch('github_api.GitHubAPI', return_value=self.api), mock.patch('sys.stderr', new_callable=io.StringIO) as error:
            self.assertEqual(github_api.main(args), 2)
        self.assertIn('release_gate', error.getvalue())
        self.assertEqual(self.requests, [])
        with mock.patch.object(self.api, '_protected_pr', side_effect=OSError('network outcome unknown')):
            failed = release.publish(self.store, 'main', 1, self.fixed['id'], self.refs, self.api, 'Fixture', 'Fixture')
        self.assertEqual(failed['status'], 'failed')
        self.assertIn('outcome unknown', failed['error'])
        with self.store.transaction() as db:
            retained = flow.immutable(self.store, db, 'release-publication', Path(failed['record_path']).stem)
        self.assertEqual(retained, failed)
        self.assertFalse(any(x['status'] != 'released' for x in self.store.list('operation')))

    def test_policy_drift_and_original_criterion_omission_cannot_be_frozen(self):
        policy = self.root / 'scripts/agents/pr-check-policy.json'
        policy.write_text('{"cloud_ci":"user_disabled","changed":true}')
        self.assertIn('policy changed', str(self.decision()['blockers']))
        self.ticket.write_text(self.ticket.read_text() + '- [ ] New required original condition\n')
        # Source cleanliness is separately enforced; use the already frozen
        # original profile to show omission cannot be papered over by metadata.
        with self.assertRaisesRegex(WorkflowError, 'every original'):
            release.freeze(self.store, 'main', 1, self.batch['id'], self.build['id'], self.release_tree,
                           'release/A', 'o/r', self.baseline, self.root / 'profile.json')

    def test_actual_user_merge_is_recorded_only_for_exact_parents_and_tree(self):
        publication = release.publish(self.store, 'main', 1, self.fixed['id'], self.refs, self.api, 'Fixture', 'Fixture')
        pid = Path(publication['record_path']).stem
        with self.assertRaisesRegex(WorkflowError, 'exact user merge'):
            release.observe_merge(self.store, 'main', 1, pid, self.api)
        main = self.directory / 'user-main'
        git(self.root, 'worktree', 'add', str(main), 'main')
        git(main, 'merge', '--no-ff', '--no-edit', self.fixed['commit'])
        merge = git(main, 'rev-parse', 'HEAD')
        self.pr.update(state='closed', merged=True, merge_commit_sha=self.fixed['commit'])
        with self.assertRaisesRegex(WorkflowError, 'parents or content'):
            release.observe_merge(self.store, 'main', 1, pid, self.api)
        self.pr['merge_commit_sha'] = merge
        observed = release.observe_merge(self.store, 'main', 1, pid, self.api)
        self.assertEqual(observed['merge_sha'], merge)
        self.assertEqual(observed['candidate_manifest_sha256'], self.fixed['candidate']['manifest_sha256'])
        self.assertIsNone(self.store.get('release-publication', pid)['merge_sha'])
        self.assertEqual(len(self.writes), 1)  # Observation never merges or writes REST.

    def test_legacy_original_checklist_without_heading_is_bound(self):
        self.ticket.write_text('# Legacy ticket\n\n**Status:** ready-for-agent\n\n- [ ] Physical interaction observed\n- [ ] Final state restored\n\n## Comments\n\n- [ ] Historical unrelated note\n')
        self.assertEqual([x['text'] for x in release.criteria(self.store, self.batch)], self.rows)

if __name__ == '__main__':
    unittest.main()
