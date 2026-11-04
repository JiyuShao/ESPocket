"""Exercise retry through the real Git/Store seam, including destructive guards."""
import importlib.util
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from state import Store, WorkflowError, git, now
import integration

MODULE = Path(__file__).resolve().parents[1] / 'workspace_lifecycle.py'


class WorkspaceLifecycleTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'repo'
        self.root.mkdir()
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)
        git(self.root, 'config', 'user.name', 'Lifecycle Test')
        git(self.root, 'config', 'user.email', 'test@example.invalid')
        (self.root / '.gitignore').write_text('.agent-runtime/\ncache/\nfirmware/managed_components/\n')
        (self.root / 'scripts').mkdir()
        (self.root / 'scripts/check.py').write_text("from pathlib import Path\nPath('cache').mkdir()\nPath('cache/final.bin').write_bytes(b'preserve')\n")
        git(self.root, 'add', '.')
        git(self.root, 'commit', '-qm', 'fixture')
        self.store = Store(self.root)
        with self.store.transaction() as db:
            self.store.put(db, 'control', 'coordinator', {'owner': 'owner', 'generation': 2})
            self.store.put(db, 'control', 'budget', {'workers': 3, 'runtime_limit': 4, 'cpu': 3,
                'memory_mb': 4096, 'disk_mb': 100000, 'builds': 1, 'integration': 1})
        self.attempt = integration.check(self.store, 'owner', 2, 'checker',
            [[sys.executable, 'scripts/check.py']], ['host only'], worktree=self.root,
            commit=git(self.root, 'rev-parse', 'HEAD'))
        self.operation = self.store.list('operation')[0]
        self.snapshot = Path(self.attempt['snapshot_worktree'])
        self.assertTrue(self.snapshot.exists())
        spec = importlib.util.spec_from_file_location('lifecycle_under_test', MODULE)
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)
        self.protection = {'schema_version': 1, 'owner': 'owner', 'generation': 2,
            'observed_at': now(), 'reason': 'Reconciled native processes and successor inputs',
            'protected_paths': []}

    def retry(self, **kwargs):
        return self.module.reclaim(self.store, 'owner', 2, [self.operation['id']],
            self.protection, **kwargs)

    def make_rebuildable(self):
        # Successor has durably collected the final output, leaving clean source.
        dest = self.store.runtime_dir / 'artifacts' / 'final.bin'
        dest.parent.mkdir(exist_ok=True)
        self.snapshot.joinpath('cache/final.bin').rename(dest)
        self.snapshot.joinpath('cache').rmdir()
        return dest

    def test_terminal_retry_after_collection_reclaims_and_preserves_evidence(self):
        final = self.make_rebuildable()
        result = self.retry()
        self.assertEqual(result['results'][0]['status'], 'removed', result)
        self.assertFalse(self.snapshot.exists())
        self.assertEqual(final.read_bytes(), b'preserve')
        self.assertTrue(Path(self.attempt['record_path']).exists())
        self.assertTrue(Path(self.attempt['results'][0]['log_path']).exists())
        self.assertTrue(Path(result['record_path']).exists())
        self.assertEqual(self.store.get('operation', self.operation['id'])['storage_cleanup']['status'], 'removed')
        self.assertEqual(self.retry()['results'][0]['status'], 'absent')

    def test_unknown_final_output_never_reclaimed(self):
        self.assertEqual(self.retry()['results'][0]['status'], 'retained')
        self.assertEqual(self.snapshot.joinpath('cache/final.bin').read_bytes(), b'preserve')

    def test_successor_pin_preserves_even_clean_snapshot(self):
        self.make_rebuildable()
        self.protection['protected_paths'] = [{'path': str(self.snapshot), 'reason': 'pending independent equivalence review'}]
        self.assertEqual(self.retry()['results'][0]['status'], 'protected')
        self.assertTrue(self.snapshot.exists())

    def test_active_or_unknown_owner_kept(self):
        self.make_rebuildable()
        with self.store.transaction() as db:
            self.store.put(db, 'claim', 'escaped', {'id': 'escaped', 'status': 'unknown',
                'worktree': str(self.snapshot), 'resources': {}})
        self.assertEqual(self.retry()['results'][0]['status'], 'protected')
        self.assertTrue(self.snapshot.exists())

    def test_released_successor_final_artifact_reference_is_protected(self):
        self.make_rebuildable()
        with self.store.transaction() as db:
            self.store.put(db, 'candidate', 'candidate', {'id': 'candidate', 'status': 'frozen',
                'firmware_path': str(self.snapshot / 'firmware.bin')})
        self.assertEqual(self.retry()['results'][0]['status'], 'protected')

    def test_owner_and_freshness_refuse_before_delete(self):
        self.make_rebuildable()
        with self.assertRaises(WorkflowError):
            self.module.reclaim(self.store, 'owner', 1, [self.operation['id']], self.protection)
        self.protection['observed_at'] = '2020-01-01T00:00:00+00:00'
        with self.assertRaises(WorkflowError):
            self.retry()
        self.assertTrue(self.snapshot.exists())

    def test_batch_prevalidated_before_any_delete(self):
        self.make_rebuildable()
        with self.assertRaises(WorkflowError):
            self.module.reclaim(self.store, 'owner', 2, [self.operation['id'], 'missing'], self.protection)
        self.assertTrue(self.snapshot.exists())

    def test_inspection_uncertainty_retains_snapshot(self):
        self.make_rebuildable()
        original_run = subprocess.run
        def inspected(argv, **kwargs):
            if argv[0] == 'ps':
                raise OSError('inspection denied')
            return original_run(argv, **kwargs)
        with mock.patch('storage.subprocess.run', side_effect=inspected):
            self.assertEqual(self.retry()['results'][0]['status'], 'retained')
        self.assertTrue(self.snapshot.exists())

    def test_inventory_is_sqlite_read_only_and_reports_unregistered(self):
        legacy = self.store.runtime_dir / 'snapshots' / 'legacy'
        legacy.mkdir()
        before = self.store.db_path.read_bytes()
        result = self.module.inventory(self.root)
        self.assertEqual(self.store.db_path.read_bytes(), before)
        self.assertIn(str(legacy), result['unregistered_snapshot_paths'])
        self.assertEqual(result['registered_snapshot_count'], 1)
        self.assertEqual(result['terminal_retry_count'], 1)

    def prepare_locked_dependency(self, *, mismatch=False):
        # Frozen source lock predates the check, as in recovered legacy attempts.
        import hashlib
        data = b'locked SDK source'
        digest = hashlib.sha256(data).hexdigest()
        manifest = hashlib.sha256(b'sdk.c\0' + digest.encode() + b'\0').hexdigest()
        lock = {'firmware/managed_components': {'files': [['sdk.c', digest, len(data)]],
                'manifest_sha256': manifest}}
        # Amend fixture baseline and bind a new real terminal snapshot to that version.
        (self.root / 'scripts/agents').mkdir(parents=True)
        (self.root / 'scripts/agents/ignored-dependencies.lock.json').write_text(json.dumps(lock))
        git(self.root, 'add', '.')
        git(self.root, 'commit', '-qm', 'locked input')
        self.attempt = integration.check(self.store, 'owner', 2, 'checker',
            [[sys.executable, 'scripts/check.py']], ['host only'], worktree=self.root,
            commit=git(self.root, 'rev-parse', 'HEAD'))
        self.operation = next(x for x in self.store.list('operation')
                              if x['rebuildable_snapshot']['check_id'] == self.attempt['id'])
        self.snapshot = Path(self.attempt['snapshot_worktree'])
        sdk = self.snapshot / 'firmware/managed_components'
        sdk.mkdir(parents=True)
        sdk.joinpath('sdk.c').write_bytes(b'changed final output' if mismatch else data)
        return sdk

    def test_legacy_locked_dependency_recovery_preserves_final_output(self):
        sdk = self.prepare_locked_dependency()
        result = self.retry(adopt_locked_dependencies=True)
        self.assertFalse(sdk.exists(), result)
        self.assertEqual(self.snapshot.joinpath('cache/final.bin').read_bytes(), b'preserve')
        self.assertTrue(self.snapshot.exists())
        self.assertTrue(result['results'][0]['adopted_locked_dependencies'])

    def test_changed_legacy_dependency_preserved(self):
        sdk = self.prepare_locked_dependency(mismatch=True)
        with self.assertRaises(WorkflowError):
            self.retry(adopt_locked_dependencies=True)
        self.assertEqual(sdk.joinpath('sdk.c').read_bytes(), b'changed final output')

    def test_legacy_clean_copy_recovered_without_rewriting_old_operation(self):
        self.make_rebuildable()
        with self.store.transaction() as db:
            old = self.store.read(db, 'operation', self.operation['id'])
            del old['rebuildable_snapshot']
            self.store.put(db, 'operation', old['id'], old)
        result = self.module.reclaim(self.store, 'owner', 2, [], self.protection,
                                    legacy_check_ids=[self.attempt['id']])
        self.assertEqual(result['results'][0]['status'], 'removed', result)
        self.assertEqual(self.store.get('operation', old['id']), old)
        self.assertTrue(Path(self.attempt['record_path']).exists())

    def test_legacy_modified_evidence_rejected_before_delete(self):
        self.make_rebuildable()
        with self.store.transaction() as db:
            old = self.store.read(db, 'operation', self.operation['id'])
            del old['rebuildable_snapshot']
            self.store.put(db, 'operation', old['id'], old)
        Path(self.attempt['record_path']).write_text('{}')
        with self.assertRaises(WorkflowError):
            self.module.reclaim(self.store, 'owner', 2, [], self.protection,
                                legacy_check_ids=[self.attempt['id']])
        self.assertTrue(self.snapshot.exists())

    def test_symlink_and_dirty_source_are_retained(self):
        self.make_rebuildable()
        self.snapshot.joinpath('scripts/check.py').write_text('changed')
        self.assertEqual(self.retry()['results'][0]['status'], 'retained')
        self.assertTrue(self.snapshot.exists())


if __name__ == '__main__':
    unittest.main()
