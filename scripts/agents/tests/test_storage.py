"""Storage regressions use real Git snapshots and isolated runtime databases."""
from pathlib import Path
import shutil
import hashlib
import os
import signal
import time
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import integration as flow
from state import Store, WorkflowError, git


class StorageTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'repo'
        self.root.mkdir()
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)
        git(self.root, 'config', 'user.name', 'Test')
        git(self.root, 'config', 'user.email', 'test@example.invalid')
        (self.root / '.gitignore').write_text('.agent-runtime/\ncache/\nfirmware/managed_components/\nfirmware/components/gen_bmgr_codes/\n')
        (self.root / 'scripts').mkdir()
        (self.root / 'scripts/check.py').write_text("print('evidence retained')\n")
        git(self.root, 'add', '.')
        git(self.root, 'commit', '-qm', 'fixture')
        self.commit = git(self.root, 'rev-parse', 'HEAD')
        self.store = Store(self.root)
        with self.store.transaction() as db:
            self.store.put(db, 'control', 'coordinator', {'owner': 'main', 'generation': 1})
            self.store.put(db, 'control', 'budget', {'workers': 3, 'runtime_limit': 4,
                'cpu': 3, 'memory_mb': 4096, 'disk_mb': 100000, 'builds': 1, 'integration': 1})

    def check(self, extra=None, **kwargs):
        commands = ([extra] if extra else []) + [[sys.executable, 'scripts/check.py']]
        return flow.check(self.store, 'main', 1, 'checker', commands, ['host only'],
                          worktree=self.root, commit=self.commit, **kwargs)

    def test_terminal_clean_snapshot_reclaimed_with_evidence_and_source_retained(self):
        attempt = self.check()
        self.assertEqual(attempt['status'], 'passed')
        self.assertFalse(Path(attempt['snapshot_worktree']).exists())
        self.assertTrue(self.root.joinpath('scripts/check.py').is_file())
        self.assertTrue(Path(attempt['record_path']).is_file())
        self.assertIn('evidence retained', Path(attempt['results'][0]['log_path']).read_text())
        operation = self.store.list('operation')[0]
        self.assertEqual(operation['storage_cleanup']['status'], 'removed')
        self.assertGreater(operation['storage_cleanup']['removed_allocated_bytes'], 0)

    def test_released_snapshot_with_final_output_still_occupies_disk(self):
        attempt = self.check([sys.executable, '-c',
            "from pathlib import Path; Path('cache').mkdir(); Path('cache/final.bin').write_bytes(b'x'*8192)"])
        snapshot = Path(attempt['snapshot_worktree'])
        self.assertTrue(snapshot.joinpath('cache/final.bin').exists())
        operation = self.store.list('operation')[0]
        self.assertEqual(operation['status'], 'released')
        self.assertEqual(operation['storage_cleanup']['status'], 'retained')
        self.assertGreaterEqual(operation['storage_cleanup']['retained_bytes'], 8192)
        # Released resource slots do not manufacture free filesystem space.
        with mock.patch('shutil.disk_usage', return_value=shutil._ntuple_diskusage(100, 99, 1)):
            with self.assertRaisesRegex(WorkflowError, 'filesystem'):
                self.check()
        self.assertEqual(len(self.store.list('operation')), 1)
        self.assertTrue(snapshot.joinpath('cache/final.bin').exists())

    def test_low_space_rejected_before_snapshot_or_child_launch(self):
        with mock.patch('shutil.disk_usage', return_value=shutil._ntuple_diskusage(100, 99, 1)), \
                mock.patch.object(flow, 'execute') as execute:
            with self.assertRaisesRegex(WorkflowError, 'filesystem'):
                self.check()
            execute.assert_not_called()
        self.assertFalse((self.store.runtime_dir / 'snapshots').exists())
        self.assertEqual(self.store.list('operation'), [])

    def test_active_peak_reservation_subtracted_from_filesystem_free(self):
        with self.store.transaction() as db:
            self.store.reserve_operation(db, 'main', 1, {'disk_mb': 1024}, 'active')
        free = 1536 * 1024 * 1024
        with mock.patch('shutil.disk_usage', return_value=shutil._ntuple_diskusage(free, 0, free)):
            with self.assertRaisesRegex(WorkflowError, 'filesystem'):
                self.check()

    def test_active_unknown_and_unregistered_snapshots_never_removed(self):
        import storage
        path = self.store.runtime_dir / 'snapshots' / 'check-owned'
        path.parent.mkdir()
        git(self.root, 'worktree', 'add', '--quiet', '--detach', str(path), self.commit)
        operation = {'rebuildable_snapshot': {'path': str(path), 'commit': self.commit,
                     'check_id': path.name}}
        for status in ('active', 'unknown'):
            self.assertIsNone(storage.cleanup_snapshot(self.store, {**operation, 'status': status}))
            self.assertTrue(path.exists())
        self.assertIsNone(storage.cleanup_snapshot(self.store, {'status': 'released'}))
        self.assertTrue(path.exists())

    def test_retained_bytes_reported_without_double_subtracting_free_space(self):
        self.check([sys.executable, '-c',
            "from pathlib import Path; Path('cache').mkdir(); Path('cache/output.bin').write_bytes(b'x'*8192)"])
        free = 1024 * 1024 * 1024
        with mock.patch('shutil.disk_usage', return_value=shutil._ntuple_diskusage(free, 0, free)):
            attempt = self.check()
        operation = self.store.get('operation', attempt['operation_id'])
        self.assertGreaterEqual(operation['storage_admission']['registered_terminal_retained_bytes'], 8192)
        self.assertEqual(operation['storage_admission']['required_free_bytes'], free)

    def test_explicit_peak_and_extra_headroom_reach_real_admission(self):
        free = 12 * 1024 * 1024 * 1024
        with mock.patch('shutil.disk_usage', return_value=shutil._ntuple_diskusage(free, 0, free)):
            attempt = self.check(disk_mb=9216, extra_disk_mb=3072)
        operation = self.store.get('operation', attempt['operation_id'])
        self.assertEqual(operation['resources']['disk_mb'], 9216)
        self.assertEqual(operation['storage_admission']['required_free_bytes'], free)
        with mock.patch('shutil.disk_usage', return_value=shutil._ntuple_diskusage(free, 1, free - 1)):
            with self.assertRaisesRegex(WorkflowError, 'filesystem'):
                self.check(disk_mb=9216, extra_disk_mb=3072)
        for arguments in ({'disk_mb': 0}, {'disk_mb': True}, {'extra_disk_mb': -1}):
            with self.assertRaises(WorkflowError):
                self.check(**arguments)

    def dependency_copy(self, source, snapshot):
        relative = 'firmware/managed_components'
        target = Path(snapshot) / relative
        target.mkdir(parents=True)
        (target / 'input.c').write_text('original dependency source')
        manifest = hashlib.sha256()
        manifest.update(b'input.c\0')
        manifest.update(flow.digest(target / 'input.c').encode())
        manifest.update(b'\0')
        return [{'path': relative, 'files': 1, 'bytes': (target / 'input.c').stat().st_size,
                 'manifest_sha256': manifest.hexdigest()}]

    def test_verified_rebuildable_dependency_copy_reclaimed(self):
        with mock.patch.object(flow, 'materialize_ignored_dependencies', side_effect=self.dependency_copy):
            attempt = self.check(environment={'ESPocket_PREPARE_IGNORED': 'true'})
        self.assertEqual(attempt['status'], 'passed')
        self.assertFalse(Path(attempt['snapshot_worktree']).exists())

    def test_fullcheck_shape_keeps_final_output_and_removes_registered_copy(self):
        with mock.patch.object(flow, 'materialize_ignored_dependencies', side_effect=self.dependency_copy):
            attempt = self.check([sys.executable, '-c',
                "from pathlib import Path; Path('cache').mkdir(); Path('cache/final.bin').write_bytes(b'output')"],
                environment={'ESPocket_PREPARE_IGNORED': 'true'})
        snapshot = Path(attempt['snapshot_worktree'])
        self.assertTrue(snapshot.joinpath('cache/final.bin').is_file())
        self.assertTrue(snapshot.joinpath('scripts/check.py').is_file())
        self.assertFalse(snapshot.joinpath('firmware/managed_components').exists())
        operation = self.store.get('operation', attempt['operation_id'])
        self.assertEqual(operation['storage_cleanup']['status'], 'retained')
        self.assertEqual(operation['storage_cleanup']['removed_copies'], ['firmware/managed_components'])

    def test_changed_copy_does_not_block_independent_verified_copy_reclaim(self):
        def copies(source, snapshot):
            registered = self.dependency_copy(source, snapshot)
            other = 'firmware/components/gen_bmgr_codes'
            shutil.copytree(Path(snapshot) / registered[0]['path'], Path(snapshot) / other)
            return registered + [{**registered[0], 'path': other}]
        with mock.patch.object(flow, 'materialize_ignored_dependencies', side_effect=copies):
            attempt = self.check([sys.executable, '-c',
                "from pathlib import Path; Path('firmware/managed_components/final.bin').write_bytes(b'output')"],
                environment={'ESPocket_PREPARE_IGNORED': 'true'})
        snapshot = Path(attempt['snapshot_worktree'])
        self.assertTrue(snapshot.joinpath('firmware/managed_components/final.bin').is_file())
        self.assertFalse(snapshot.joinpath('firmware/components/gen_bmgr_codes').exists())
        cleanup = self.store.get('operation', attempt['operation_id'])['storage_cleanup']
        self.assertEqual(cleanup['removed_copies'], ['firmware/components/gen_bmgr_codes'])
        self.assertEqual(cleanup['retained_copies'][0]['path'], 'firmware/managed_components')

    def test_final_output_inside_dependency_copy_protects_whole_snapshot(self):
        with mock.patch.object(flow, 'materialize_ignored_dependencies', side_effect=self.dependency_copy):
            attempt = self.check([sys.executable, '-c',
                "from pathlib import Path; Path('firmware/managed_components/final.bin').write_bytes(b'output')"],
                environment={'ESPocket_PREPARE_IGNORED': 'true'})
        self.assertTrue(Path(attempt['snapshot_worktree']).joinpath('firmware/managed_components/final.bin').is_file())
        operation = self.store.get('operation', attempt['operation_id'])
        self.assertEqual(operation['storage_cleanup']['status'], 'retained')

    def test_background_child_on_success_protects_snapshot(self):
        attempt = self.check([sys.executable, '-c',
            "import subprocess,sys,os; from pathlib import Path; "
            "p=subprocess.Popen([sys.executable,'-c','import time; time.sleep(30)'], "
            "start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); "
            "Path(os.environ['AGENT_ATTEMPT_DIR'],'child.pid').write_text(str(p.pid))"])
        pid = int(Path(attempt['results'][0]['log_path']).with_name('child.pid').read_text())
        try:
            self.assertEqual(attempt['status'], 'passed')
            self.assertTrue(Path(attempt['snapshot_worktree']).exists())
            operation = self.store.get('operation', attempt['operation_id'])
            self.assertEqual(operation['storage_cleanup']['status'], 'retained')
        finally:
            os.kill(pid, signal.SIGTERM)
            for _ in range(100):
                stopped = subprocess.run(['ps', '-p', str(pid), '-o', 'stat='],
                                         capture_output=True, text=True)
                if not stopped.stdout.strip() or stopped.stdout.strip().startswith('Z'):
                    break
                time.sleep(0.02)
            else:
                os.kill(pid, signal.SIGKILL)
                self.fail('Controlled child did not stop after SIGTERM')

    def test_failed_process_inspection_retains_clean_snapshot(self):
        import storage
        original = storage.subprocess.run
        def unavailable(argv, *args, **kwargs):
            if argv[0] == 'ps':
                raise PermissionError('inspection denied')
            return original(argv, *args, **kwargs)
        with mock.patch.object(storage.subprocess, 'run', side_effect=unavailable):
            attempt = self.check()
        self.assertTrue(Path(attempt['snapshot_worktree']).exists())
        operation = self.store.get('operation', attempt['operation_id'])
        self.assertEqual(operation['storage_cleanup']['status'], 'retained')

    def test_other_unknown_owner_blocks_cleanup_at_real_finish_entry(self):
        original = flow.execute
        def claimed(*args, **kwargs):
            result = original(*args, **kwargs)
            with self.store.transaction() as db:
                self.store.put(db, 'claim', 'unknown-owner', {'id': 'unknown-owner',
                    'status': 'unknown', 'resources': {}, 'worktree': str(args[1])})
            return result
        with mock.patch.object(flow, 'execute', side_effect=claimed):
            attempt = self.check()
        self.assertTrue(Path(attempt['snapshot_worktree']).exists())
        operation = self.store.get('operation', attempt['operation_id'])
        self.assertIn('unknown owner', operation['storage_cleanup']['reason'])

    def test_unknown_descendants_retain_snapshot_and_reservation(self):
        original = flow.execute
        def unknown(*args, **kwargs):
            return {**original(*args, **kwargs), 'cleanup_unknown': True}
        with mock.patch.object(flow, 'execute', side_effect=unknown):
            attempt = self.check()
        self.assertTrue(Path(attempt['snapshot_worktree']).exists())
        self.assertEqual(self.store.list('operation')[0]['status'], 'unknown')


if __name__ == '__main__':
    unittest.main()
