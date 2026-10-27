"""Pinned preparation inputs and real Component Manager integrity checks, offline."""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
TEST_MODULE = '.'.join(Path(__file__).resolve().relative_to(ROOT).with_suffix('').parts)
sys.path.insert(0, str(ROOT / 'scripts/firmware'))
HAS_COMPONENT_MANAGER = importlib.util.find_spec('idf_component_tools') is not None
if HAS_COMPONENT_MANAGER:
    import prepare_host_dependencies as PREPARER
    import build_patched_firmware as BUILDER
    from idf_component_tools.hash_tools.calculate import hash_dir
    from idf_component_tools.hash_tools.errors import HashNotEqualError
    from idf_component_tools.hash_tools.validate import validate_hashfile_eq_hashdir
    from idf_component_tools.manifest.models import SolvedComponent


class HostDependenciesTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    @contextlib.contextmanager
    def preparation(self):
        solution = PREPARER.LockManager(ROOT / 'firmware/dependencies.lock').load()
        fixtures = (*BUILDER.patches_for(ROOT, 'production'),
                    ('espressif__brookesia_app_settings', '0.8.3'))
        manifests = {component: json.loads(BUILDER.patch_manifest(
            ROOT, component, version, 'production').read_text()) for component, version in fixtures}
        identities = {item.name: {'version': str(item.version), 'component_hash': item.component_hash}
                      for item in solution.dependencies if item.source.type == 'service'}
        audio = BUILDER.audio_dependencies(ROOT)
        expected = BUILDER.merge_locked_dependencies(identities, audio)
        for component, manifest in manifests.items():
            expected = BUILDER.merge_locked_dependencies(expected, {component.replace('__', '/', 1): {
                'version': manifest['upstream_version'], 'component_hash': manifest['registry_component_hash']}})
        downloads = {}

        def fetch(component, destination):
            downloads[component.name] = {'version': str(component.version), 'component_hash': component.component_hash}
            path = destination / component.name.replace('/', '__')
            return type('Fetcher', (), {'download': lambda _: path.mkdir(parents=True) or True})()

        def inventory(path):
            return manifests[path.name]['source_files']

        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(PREPARER, 'ROOT', self.root))
            stack.enter_context(patch.object(PREPARER.LockManager, 'load', return_value=solution))
            stack.enter_context(patch.object(PREPARER, 'audio_dependencies', return_value=audio, create=True))
            stack.enter_context(patch.object(PREPARER, 'patches_for', return_value=fixtures[:-1], create=True))
            stack.enter_context(patch.object(PREPARER, 'patch_manifest', side_effect=lambda _, *args:
                BUILDER.patch_manifest(ROOT, *args), create=True))
            stack.enter_context(patch.object(PREPARER, 'inventory', side_effect=inventory, create=True))
            verify = stack.enter_context(patch.object(PREPARER, 'verify_component', create=True))
            stack.enter_context(patch.object(PREPARER, 'ComponentFetcher', side_effect=fetch))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            yield solution, expected, downloads, verify

    def test_missing_product_settings_lock_uses_pinned_legacy_fixture_and_all_inputs(self):
        lock = ROOT / 'firmware/dependencies.lock'
        original = lock.read_bytes()
        with self.preparation() as (solution, expected, downloads, verify):
            self.assertNotIn('espressif/brookesia_app_settings', [item.name for item in solution.dependencies])
            PREPARER.main()
            self.assertEqual(downloads, expected)
            self.assertEqual(verify.call_count, len(expected))
            self.assertEqual(downloads['espressif/brookesia_app_settings'], {
                'version': '0.8.3',
                'component_hash': '46dd5de734a74672203240420fd52967b3f61f9882b600813d24b1fccd3204a5'})
            self.assertTrue(set(BUILDER.audio_dependencies(ROOT)) <= downloads.keys())
            self.assertTrue({name.replace('__', '/', 1) for name, _ in BUILDER.patches_for(ROOT, 'production')}
                            <= downloads.keys())
        self.assertEqual(lock.read_bytes(), original)

    def test_conflicting_audio_lock_hash_fails_before_materialization(self):
        solution = PREPARER.LockManager(ROOT / 'firmware/dependencies.lock').load()
        component = next(item for item in solution.dependencies if item.source.type == 'service')
        extra = {component.name: {'version': str(component.version), 'component_hash': 'f' * 64}}
        # The production resolver, not this fixture's expected-map calculation, must reject the conflict.
        with patch.object(PREPARER, 'ROOT', self.root), \
                patch.object(PREPARER.LockManager, 'load', return_value=solution), \
                patch.object(PREPARER, 'audio_dependencies', return_value=extra, create=True), \
                patch.object(PREPARER, 'ComponentFetcher') as fetch:
            with self.assertRaisesRegex(ValueError, 'Conflicting dependency constraints'):
                PREPARER.main()
            fetch.assert_not_called()

    def test_conflicting_patch_manifest_hash_fails_before_materialization(self):
        solution = PREPARER.LockManager(ROOT / 'firmware/dependencies.lock').load()
        component, version = ('espressif__brookesia_system_core', '0.8.4')
        manifest = json.loads(BUILDER.patch_manifest(ROOT, component, version, 'production').read_text())
        manifest['registry_component_hash'] = 'f' * 64
        path = self.root / 'manifest.json'
        path.write_text(json.dumps(manifest))
        with patch.object(PREPARER.LockManager, 'load', return_value=solution), \
                patch.object(PREPARER, 'audio_dependencies', return_value={}), \
                patch.object(PREPARER, 'patches_for', return_value=[(component, version)]), \
                patch.object(PREPARER, 'patch_manifest', return_value=path), \
                patch.object(PREPARER, 'ComponentFetcher') as fetch:
            with self.assertRaisesRegex(ValueError, 'Conflicting dependency constraints'):
                PREPARER.main()
            fetch.assert_not_called()

    def test_tampered_existing_fixture_is_not_overwritten_or_verified(self):
        existing = self.root / 'firmware/managed_components/espressif__brookesia_app_settings'
        existing.mkdir(parents=True)
        source = existing / 'source.c'
        source.write_text('original')
        manifest = {'component': 'espressif__brookesia_app_settings', 'upstream_version': '0.8.3',
                    'registry_component_hash': 'a' * 64, 'source_files': PREPARER.inventory(existing)}
        path = self.root / 'manifest.json'
        path.write_text(json.dumps(manifest))
        source.write_text('tampered')
        with patch.object(PREPARER, 'ROOT', self.root), \
                patch.object(PREPARER.LockManager, 'load', return_value=SimpleNamespace(dependencies=[])), \
                patch.object(PREPARER, 'audio_dependencies', return_value={}), \
                patch.object(PREPARER, 'patches_for', return_value=[]), \
                patch.object(PREPARER, 'patch_manifest', return_value=path), \
                patch.object(PREPARER, 'ComponentFetcher') as fetch, \
                patch.object(PREPARER, 'verify_component') as verify:
            with self.assertRaisesRegex(ValueError, 'Locked source inventory/hash mismatch'):
                PREPARER.main()
            fetch.assert_not_called()
            verify.assert_not_called()
        self.assertEqual(source.read_text(), 'tampered')

    def component(self, name='espressif/offline', *, modern=False):
        path = self.root / name.replace('/', '__')
        path.mkdir()
        (path / 'idf_component.yml').write_text('version: "1.0.0"\n')
        (path / 'source.c').write_text('const int original = 1;\n')
        digest = 'a' * 64 if modern else hash_dir(path, exclude={
            '**/.component_hash', '**/CHECKSUMS.json'}, exclude_default=False)
        (path / '.component_hash').write_text(digest)
        if modern:
            self.checksums(path)
        component = SolvedComponent.fromdict({name: {'version': '1.0.0', 'component_hash': digest,
            'source': {'type': 'service', 'registry_url': 'https://components.espressif.com'}}})
        return path, component

    def checksums(self, path):
        files = [{'path': item.relative_to(path).as_posix(), 'size': item.stat().st_size,
                  'hash': hashlib.sha256(item.read_bytes()).hexdigest()}
                 for item in sorted(path.rglob('*')) if item.is_file() and item.name != 'CHECKSUMS.json']
        (path / 'CHECKSUMS.json').write_text(json.dumps({'version': '1.0', 'algorithm': 'sha256',
            'created_at': '2026-10-26T00:00:00+00:00', 'files': files}))

    @contextlib.contextmanager
    def official_reference(self, original, *, download_ok=True, wrong_hash=False):
        snapshots = {p.relative_to(original): p.read_bytes() for p in original.rglob('*') if p.is_file()}
        requests = []

        def fetch(component, destination):
            requests.append(component)
            reference = destination / component.name.replace('/', '__')

            def download():
                if not download_ok:
                    return False
                reference.mkdir()
                for relative, data in snapshots.items():
                    (reference / relative).write_bytes(data)
                if wrong_hash:
                    (reference / '.component_hash').write_text('b' * 64)
                return True
            return type('Fetcher', (), {'download': lambda _: download()})()

        with patch.object(PREPARER, 'ComponentFetcher', side_effect=fetch):
            yield requests

    def test_legacy_hash_passes_without_reference_download(self):
        path, component = self.component()
        with patch.object(PREPARER, 'ComponentFetcher') as fetch:
            PREPARER.verify_component(path, component)
            fetch.assert_not_called()

    def test_conflicting_recorded_hash_is_rejected_without_download(self):
        path, component = self.component(modern=True)
        (path / '.component_hash').write_text('b' * 64)
        with patch.object(PREPARER, 'ComponentFetcher') as fetch:
            with self.assertRaises(HashNotEqualError):
                PREPARER.verify_component(path, component)
            fetch.assert_not_called()

    def test_tampered_legacy_content_is_rejected_without_overwrite(self):
        path, component = self.component()
        (path / 'source.c').write_text('tampered')
        with patch.object(PREPARER, 'ComponentFetcher') as fetch:
            with self.assertRaises(HashNotEqualError):
                PREPARER.verify_component(path, component)
            fetch.assert_not_called()
        self.assertEqual((path / 'source.c').read_text(), 'tampered')

    def test_modern_checksums_use_separate_registry_reference(self):
        path, component = self.component(modern=True)
        with self.official_reference(path) as requests:
            PREPARER.verify_component(path, component)
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0].component_hash, component.component_hash)
        self.assertEqual(requests[0].source.registry_url, component.source.registry_url)
        self.assertNotEqual(requests[0].source.system_cache_path, component.source.system_cache_path)
        self.assertFalse(Path(requests[0].source.system_cache_path).exists())

    def test_tampered_modern_content_fails_real_checksum_validation(self):
        path, component = self.component(modern=True)
        with self.official_reference(path):
            (path / 'source.c').write_text('tampered')
            with self.assertRaisesRegex(HashNotEqualError, 'source.c'):
                PREPARER.verify_component(path, component)
        self.assertEqual((path / 'source.c').read_text(), 'tampered')

    def test_self_consistent_local_forgery_fails_official_inventory_comparison(self):
        path, component = self.component(modern=True)
        with self.official_reference(path):
            (path / 'source.c').write_text('forged but locally consistent')
            self.checksums(path)
            validate_hashfile_eq_hashdir(str(path))  # Local CHECKSUMS alone accepts this forgery.
            with self.assertRaisesRegex(ValueError, 'Locked registry reference mismatch'):
                PREPARER.verify_component(path, component)

    def test_unlisted_extra_file_fails_reference_comparison(self):
        path, component = self.component(modern=True)
        with self.official_reference(path):
            (path / 'injected.c').write_text('extra source')
            validate_hashfile_eq_hashdir(str(path))  # The upstream checksum list ignores extras.
            with self.assertRaisesRegex(ValueError, 'Locked registry reference mismatch'):
                PREPARER.verify_component(path, component)

    def test_failed_reference_download_is_not_accepted(self):
        path, component = self.component(modern=True)
        with self.official_reference(path, download_ok=False):
            with self.assertRaisesRegex(RuntimeError, 'reference was not materialized'):
                PREPARER.verify_component(path, component)

    def test_wrong_official_reference_hash_is_rejected(self):
        path, component = self.component(modern=True)
        with self.official_reference(path, wrong_hash=True):
            with self.assertRaises(HashNotEqualError):
                PREPARER.verify_component(path, component)

    def test_missing_sdk_package_or_configuration_fails_without_recursive_launch(self):
        for environment, message in (({}, 'Install idf-component-manager'),
                ({'ESPOCKET_HOST_DEPENDENCY_TEST_CHILD': '1'}, 'Configured SDK Python lacks')):
            with self.subTest(environment=environment), \
                    patch.dict(os.environ, environment, clear=True), \
                    patch.dict(globals(), HAS_COMPONENT_MANAGER=False), \
                    patch.object(subprocess, 'run') as launch:
                result = unittest.TextTestRunner(stream=io.StringIO()).run(
                    load_tests(unittest.TestLoader(), None, None))
                self.assertEqual(len(result.failures), 1)
                self.assertIn(message, result.failures[0][1])
                launch.assert_not_called()

    def test_forwarded_sdk_entry_is_importable_for_direct_and_discovery_names(self):
        real_run = subprocess.run
        expected = 'firmware.test.host.test_host_dependencies'
        count = sum(name.startswith('test_') for name in dir(HostDependenciesTest))
        environment = {**os.environ, 'IDF_PYTHON_ENV_PATH': str(Path(sys.executable).parent.parent)}
        environment.pop('ESPOCKET_HOST_DEPENDENCY_TEST_CHILD', None)
        for entry_name in (expected, 'test_host_dependencies'):
            forwarded = []

            def resolve_suite(argv, **kwargs):
                forwarded.append(argv[-1])
                # Import and discover the forwarded module in a real fresh SDK
                # process from ROOT, without recursively executing this test.
                probe = ('import importlib,sys,unittest; '
                         'module=importlib.import_module(sys.argv[1]); '
                         'print(unittest.defaultTestLoader.loadTestsFromModule(module).countTestCases())')
                return real_run([argv[0], '-B', '-c', probe, argv[-1]], **kwargs)

            output, errors = io.StringIO(), io.StringIO()
            with self.subTest(entry_name=entry_name), \
                    patch.dict(os.environ, environment, clear=True), \
                    patch.dict(globals(), HAS_COMPONENT_MANAGER=False, __name__=entry_name), \
                    patch.object(subprocess, 'run', side_effect=resolve_suite), \
                    contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
                result = unittest.TextTestRunner(stream=errors).run(
                    load_tests(unittest.TestLoader(), None, None))
                self.assertTrue(result.wasSuccessful(), errors.getvalue())
                self.assertEqual(forwarded, [expected])
                self.assertEqual(output.getvalue().strip(), str(count))


def load_tests(loader, tests, pattern):
    if HAS_COMPONENT_MANAGER:
        return loader.loadTestsFromTestCase(HostDependenciesTest)

    def run_in_sdk():
        # Keep ordinary python3's required command executable without silently
        # skipping the real SDK validators. CI installs Component Manager directly.
        if os.environ.get('ESPOCKET_HOST_DEPENDENCY_TEST_CHILD') == '1':
            raise AssertionError('Configured SDK Python lacks idf-component-manager==3.0.3')
        environment = os.environ.get('IDF_PYTHON_ENV_PATH')
        if not environment:
            raise AssertionError('Install idf-component-manager==3.0.3 or set IDF_PYTHON_ENV_PATH for real integrity tests')
        executable = Path(environment) / 'bin/python'
        child_environment = {**os.environ, 'ESPOCKET_HOST_DEPENDENCY_TEST_CHILD': '1'}
        result = subprocess.run([str(executable), '-B', '-m', 'unittest', '-v', TEST_MODULE],
            cwd=ROOT, env=child_environment, capture_output=True, text=True)
        sys.stdout.write(result.stdout)
        sys.stderr.write(result.stderr)
        if result.returncode:
            raise AssertionError(f'SDK host dependency suite failed with exit {result.returncode}')

    return unittest.TestSuite([unittest.FunctionTestCase(run_in_sdk,
        description='Execute all host dependency integrity tests in configured SDK Python')])
