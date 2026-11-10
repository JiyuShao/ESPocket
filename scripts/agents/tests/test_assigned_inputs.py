"""Real worktree failures, fenced retirement and atomic new-claim observations."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import assigned_inputs as inputs
import control
import execution_status
import input_fixtures
import run
from state import WorkflowError, canonical_json, git
import test_coordination as fixtures


class AssignedInputsTests(unittest.TestCase):
    def setUp(self):
        self.e = fixtures.CoordinationTests(methodName='runTest')
        self.e.setUp()
        self.addCleanup(self.e.doCleanups)
        self.store = self.e.store
        self.package = self.e.package()
        self.root = Path(self.package['worktree'])

    def validate(self, package=None):
        with self.store.transaction() as db:
            return inputs.validate(self.store, db, package or self.package)

    def claim(self, package=None):
        return run.claim(self.store, 'main', 1, package or self.package)

    def commit(self, message='Fixed negative input'):
        git(self.root, 'add', '-A')
        git(self.root, 'commit', '-qm', message)
        self.package['baseline'] = git(self.root, 'rev-parse', 'HEAD')

    def manifest(self, value):
        path = Path(self.package['inputs_manifest']['path'])
        content = (canonical_json(value) + '\n').encode()
        path.write_bytes(content)
        self.package['inputs_manifest']['sha256'] = hashlib.sha256(content).hexdigest()

    def test_glossary_is_required_rule_without_legacy_context(self):
        self.assertIn('GLOSSARY.md', inputs.RULES)
        self.assertNotIn('CONTEXT.md', inputs.RULES)
        self.assertFalse((self.store.root / 'CONTEXT.md').exists())
        self.assertFalse((self.root / 'CONTEXT.md').exists())
        manifest = self.validate()
        self.assertIn('GLOSSARY.md', manifest['files'])
        self.assertNotIn('CONTEXT.md', manifest['files'])
        self.assertEqual(manifest['files']['GLOSSARY.md'],
                         hashlib.sha256((self.root / 'GLOSSARY.md').read_bytes()).hexdigest())
        self.assertEqual(self.claim()['assigned_inputs']['files'], manifest['files'])

    def test_manifest_creation_rejects_missing_or_drifted_glossary(self):
        glossary = self.root / 'GLOSSARY.md'
        original = glossary.read_bytes()
        output = self.store.runtime_dir / 'glossary-negative-manifest.json'
        for content in (None, b'# Unaccepted glossary drift\n'):
            with self.subTest(content=content):
                if content is None:
                    glossary.unlink()
                else:
                    glossary.write_bytes(content)
                with self.assertRaisesRegex(WorkflowError, 'GLOSSARY|rules'):
                    inputs.create(self.store, self.package, output)
                self.assertFalse(output.exists())
                glossary.write_bytes(original)
        self.validate()
        self.assertEqual(self.store.list('claim'), [])

    def test_default_deny_missing_policy_manifest_and_old_version(self):
        self.validate()
        for reference in (None, {}, {'path': '/missing', 'sha256': '0' * 64}):
            package = {**self.package, 'inputs_manifest': reference}
            with self.subTest(reference=reference), self.assertRaises(WorkflowError):
                self.claim(package)
        value = self.validate()
        for version in (0, True, 1.0, '1'):
            value['schema_version'] = version
            self.manifest(value)
            with self.subTest(version=version), self.assertRaisesRegex(WorkflowError, 'schema_version'):
                self.claim()
        with self.store.transaction() as db:
            db.execute("DELETE FROM objects WHERE kind='control' AND id='admission-inputs'")
        with self.assertRaisesRegex(WorkflowError, 'configured'):
            inputs.create(self.store, self.package, self.store.runtime_dir / 'uncreated.json')
        self.assertFalse((self.store.runtime_dir / 'uncreated.json').exists())
        self.assertEqual(self.store.list('claim'), [])

    def test_primary_only_missing_context_and_ticket_fail_closed(self):
        for name in (self.package['ticket'], 'GLOSSARY.md'):
            with self.subTest(name=name):
                assigned = self.root / name
                content = assigned.read_bytes()
                assigned.unlink()
                # Primary still contains the correct file; it cannot fill this gap.
                self.assertTrue((self.store.root / name).is_file())
                with self.assertRaises(WorkflowError):
                    self.claim()
                assigned.write_bytes(content)
        (self.root / 'GLOSSARY.md').write_text('# Assigned tamper\n')
        self.commit()
        with self.assertRaisesRegex(WorkflowError, 'rules'):
            self.validate()
        self.assertEqual(self.store.list('claim'), [])

    def test_primary_dirty_rules_are_not_fixed_input_source(self):
        (self.store.root / 'GLOSSARY.md').write_text('# Unaccepted dirty primary protocol\n')
        self.validate()
        claim = self.claim()
        self.assertEqual(claim['assigned_inputs']['files']['GLOSSARY.md'],
                         hashlib.sha256((self.root / 'GLOSSARY.md').read_bytes()).hexdigest())

    def test_self_consistent_forgery_cannot_replace_accepted_rules(self):
        value = self.validate()
        (self.root / 'GLOSSARY.md').write_text('# Forged but consistent\n')
        self.commit()
        value['head'] = self.package['baseline']
        value['files']['GLOSSARY.md'] = hashlib.sha256((self.root / 'GLOSSARY.md').read_bytes()).hexdigest()
        self.manifest(value)
        with self.assertRaisesRegex(WorkflowError, 'rules'):
            self.validate()
        self.assertEqual(self.store.list('execution'), [])

    def test_manifest_hash_head_root_repo_and_path_escape_negatives(self):
        manifest = Path(self.package['inputs_manifest']['path'])
        original = manifest.read_bytes()
        manifest.write_bytes(original + b' ')
        with self.assertRaisesRegex(WorkflowError, 'hash'):
            self.validate()
        manifest.write_bytes(original)
        for changes in ({'baseline': '0' * 40}, {'worktree': str(self.root / '.scratch')},
                        {'context': ['../repo/GLOSSARY.md']}, {'context': ['/etc/hosts']}):
            with self.subTest(changes=changes), self.assertRaises(WorkflowError):
                self.validate({**self.package, **changes})
        other = fixtures.CoordinationTests(methodName='runTest')
        other.setUp()
        try:
            with self.assertRaisesRegex(WorkflowError, 'another repository'):
                self.validate({**self.package, 'worktree': str(other.worktrees[0])})
        finally:
            other.doCleanups()
        alias = Path(self.e.temporary.name) / 'root-alias'
        alias.symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(WorkflowError, 'worktree root'):
            self.validate({**self.package, 'worktree': str(alias)})
        (self.root / 'new-source.txt').write_text('HEAD drift\n')
        git(self.root, 'add', 'new-source.txt')
        git(self.root, 'commit', '-qm', 'Real HEAD drift')
        with self.assertRaisesRegex(WorkflowError, 'HEAD'):
            self.validate()

    def test_symlinks_and_assume_unchanged_input_tamper_fail(self):
        context = self.root / 'GLOSSARY.md'
        content = context.read_bytes()
        context.unlink()
        context.symlink_to(self.store.root / 'GLOSSARY.md')
        with self.assertRaisesRegex(WorkflowError, 'symlink'):
            self.validate()
        context.unlink()
        context.write_bytes(content)
        git(self.root, 'update-index', '--assume-unchanged', 'GLOSSARY.md')
        context.write_text('# Hidden dirty file\n')
        self.assertEqual(git(self.root, 'status', '--porcelain'), '')
        with self.assertRaisesRegex(WorkflowError, 'rules'):
            self.claim()

    def test_policy_rejects_fake_canonical_and_stale_generation(self):
        (self.root / 'new.txt').write_text('dependent commit\n')
        self.commit()
        with self.assertRaisesRegex(WorkflowError, 'actual refs/remotes/origin/develop'):
            inputs.configure(self.store, 'main', 1, self.package['baseline'], self.package['baseline'], 'Fake canonical')
        with self.assertRaisesRegex(WorkflowError, 'stale'):
            inputs.configure(self.store, 'other', 1, self.e.baseline, self.e.baseline, 'Wrong owner')
        git(self.store.root, 'update-ref', 'refs/remotes/origin/develop', self.package['baseline'])
        with self.assertRaisesRegex(WorkflowError, 'reference drift'):
            self.validate()

    def test_claim_execution_and_files_roll_back_on_each_write_failure(self):
        real_put = self.store.put
        real_event = self.store.event
        for fail in ('task', 'claim', 'execution', 'claim-event'):
            def put(db, kind, key, payload):
                if kind == fail:
                    raise RuntimeError('Injected ' + fail)
                return real_put(db, kind, key, payload)
            def event(db, kind, payload):
                if fail == 'claim-event' and kind == 'claim':
                    raise RuntimeError('Injected final event')
                return real_event(db, kind, payload)
            before = self.store.events(1000)
            with self.subTest(fail=fail), mock.patch.object(self.store, 'put', side_effect=put), \
                    mock.patch.object(self.store, 'event', side_effect=event), self.assertRaises(RuntimeError):
                self.claim()
            for kind in ('claim', 'task', 'execution', 'operation'):
                self.assertEqual(self.store.list(kind), [])
                self.assertEqual(list((self.store.runtime_dir / 'records' / kind).glob('*.json')), [])
            self.assertEqual(self.store.events(1000), before)
        retained = self.store.runtime_dir / 'records/task/claim-preexisting.json'
        retained.write_text('Unindexed immutable historical orphan\n')
        with mock.patch.object(run, 'new_id', side_effect=['claim-preexisting', 'lease-test', 'execution-test']), \
                self.assertRaisesRegex(WorkflowError, 'already exists'):
            self.claim()
        self.assertEqual(retained.read_text(), 'Unindexed immutable historical orphan\n')
        self.assertEqual(self.store.list('claim'), [])
        claim = self.claim()
        history = execution_status.history(self.store, claim['execution_id'])
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]['id'], claim['execution_record_id'])
        self.assertEqual(history[0]['status'], 'planned')
        self.assertEqual(history[0]['admission']['id'], claim['id'])
        self.assertIsNone(history[0]['observation'])

    def test_retired_cleanup_is_fenced_and_preserves_history_unknown_and_other_ready(self):
        retired = self.store.root / inputs.RETIRED
        (retired / 'issues').mkdir(parents=True)
        (retired / 'spec.md').write_text('# Historical\n')
        ticket = inputs.RETIRED + '/issues/01-old.md'
        (self.store.root / ticket).write_text('# Old\nStatus: ready-for-agent\nBlocked by: None.\n')
        (retired / 'records').mkdir()
        (retired / 'records/old.md').write_text('# Immutable retired source\n```agent-control\ninvalid historical JSON\n```\n')
        old_claim = {**self.package, 'id': 'legacy-active', 'status': 'active', 'ticket': ticket,
                     'coordinator_generation': 1, 'generation': 1, 'resources': {'workers': 1}}
        with self.store.transaction() as db:
            current = self.store.read(db, 'control', 'coordinator')
            current['efforts'].append(inputs.RETIRED)
            self.store.put(db, 'control', 'coordinator', current)
            self.store.put(db, 'control', 'managed-efforts', {'efforts': [inputs.RETIRED, self.e.effort]})
            self.store.put(db, 'claim', 'legacy-active', old_claim)
            self.store.save_record(db, 'delivery', 'historical', {'id': 'historical', 'claim_id': 'legacy-active'})
            self.store.put(db, 'device', 'board', {'historical_execution_unknown': True, 'state': 'recovery'})
        for action in (lambda: inputs.migrate_retired(self.store, 'other', 1, 'Retired'),
                       lambda: run.authorize_efforts(self.store, 'main', 1, [inputs.RETIRED], 'Retired')):
            with self.assertRaises(WorkflowError):
                action()
        before = {kind: self.store.list(kind) for kind in ('claim', 'delivery', 'device')}
        result = inputs.migrate_retired(self.store, 'main', 1, 'Explicitly retired039')
        self.assertNotIn(inputs.RETIRED, result['changes']['coordinator']['after'])
        control.sync(self.store, 'main', 1, 'coordinator')
        self.assertNotIn(inputs.RETIRED, self.store.get('control', 'coordinator')['efforts'])
        self.assertNotIn(inputs.RETIRED, self.store.get('control', 'managed-efforts')['efforts'])
        for kind, rows in before.items():
            self.assertEqual(self.store.list(kind), rows)
        self.assertEqual(self.store.list('execution'), [])
        with self.store.transaction() as db:
            self.assertFalse(control.authorized_ticket(self.store, db, ticket))
        self.assertFalse(any(row['ticket'] == ticket for row in run.ready(self.store)))
        self.assertTrue(any(row['ticket'].startswith(self.e.effort) for row in run.ready(self.store)))

    def test_accepted_dependency_and_assigned_initial_transition(self):
        (self.root / 'dependency.txt').write_text('Accepted SOURCE dependency\n')
        self.commit()
        dependent = self.package['baseline']
        with self.assertRaisesRegex(WorkflowError, 'explicitly accepted dependency'):
            inputs.configure(self.store, 'main', 1, self.e.baseline, dependent, 'Missing acceptance')
        configured = inputs.configure(self.store, 'main', 1, self.e.baseline, dependent,
                                      'Owner accepted dependency source, not remote merge', dependent)
        self.assertEqual(configured['accepted_dependency'], dependent)
        self.assertEqual(git(self.store.root, 'rev-parse', 'refs/remotes/origin/develop'), self.e.baseline)
        self.package['inputs_manifest'] = inputs.create(self.store, self.package,
                                                        self.store.runtime_dir / 'accepted.json')
        claim = self.claim()
        primary_ticket = self.store.root / claim['ticket']
        primary_ticket.write_text(primary_ticket.read_text() + '\nUncommitted primary mirror note\n')
        ready = execution_status.transition(self.store, 'main', 1, claim['execution_id'], 'ready',
            expected=claim['execution_record_id'], claim_id=claim['id'], limitations=['Offline admission only'])
        self.assertEqual(ready['status'], 'ready')
        self.assertIsNone(ready['observation'])

    def test_uninitialized_claim_cli_has_no_runtime_initialization_side_effect(self):
        # Reuse the real repository but remove its explicit runtime setup after
        # saving the contract outside it; the rejected claim cannot bootstrap it.
        import shutil
        contract = Path(self.e.temporary.name) / 'uninitialized-contract.json'
        contract.write_text(json.dumps(self.package))
        shutil.rmtree(self.store.runtime_dir)
        result = subprocess.run([sys.executable, '-B', str(Path(run.__file__)), '--root', str(self.store.root),
                                 'claim', '--owner', 'main', '--generation', '1', '--contract', str(contract)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertFalse(self.store.runtime_dir.exists())

    def test_public_cli_create_validate_and_migration(self):
        contract = self.store.runtime_dir / 'contract.json'
        contract.write_text(json.dumps(self.package))
        output = self.store.runtime_dir / 'cli-manifest.json'
        prefix = [sys.executable, '-B', str(Path(run.__file__)), 'inputs', '--root', str(self.store.root)]
        for argv in (['create', '--contract', str(contract), '--output', str(output)],
                     ['validate', '--contract', str(contract)],
                     ['migrate-retired', '--owner', 'main', '--generation', '1', '--reason', 'Retired039']):
            result = subprocess.run(prefix + argv, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIsInstance(json.loads(result.stdout), dict)
