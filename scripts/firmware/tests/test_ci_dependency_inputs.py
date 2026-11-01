"""Exercise CI bootstrap lifetime with production pins and Component Manager semantics."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml
from idf_component_tools.manifest import Manifest
from idf_component_tools.semver import SimpleSpec, Version

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_patched_firmware as builder

ROOT = Path(__file__).resolve().parents[3]


class CiDependencyInputsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'checkout'
        firmware = self.root / 'firmware'
        (firmware / 'main').mkdir(parents=True)
        for name in ('dependencies.lock', 'main/idf_component.yml', 'store-app-dependencies.json'):
            shutil.copyfile(ROOT / 'firmware' / name, firmware / name)
        # Reuse real supplemental inputs without copying managed sources or builds.
        (firmware / 'patches').symlink_to(ROOT / 'firmware/patches', target_is_directory=True)
        (firmware / 'components/espocket_settings').mkdir(parents=True)
        self.diag = Path(self.temp.name) / 'diagnostics'
        self.manifest = firmware / 'main/idf_component.yml'
        self.lock = firmware / 'dependencies.lock'
        self.original_manifest = self.manifest.read_bytes()
        self.original_lock = self.lock.read_bytes()
        self.calls = []

    def run_idf(self, argv, *, check):
        self.assertTrue(check)
        self.calls.append(argv)
        parsed = Manifest.fromdict(yaml.safe_load(self.manifest.read_text()))
        requirements = {item.name: item for item in parsed.requirements}
        constraints = builder.merge_locked_dependencies(
            builder.registry_lock(ROOT / 'firmware/dependencies.lock'), builder.audio_dependencies(ROOT))
        for name, identity in constraints.items():
            self.assertEqual(requirements[name].version_spec, identity['version'])
        for name, old, newer in (
            ('espressif/esp_xiaozhi', '0.1.2', '0.1.3~1'),
            ('espressif/mcp-c-sdk', '2.0.1', '2.0.1~1'),
            ('espressif/zlib', '1.3.2~1', '1.3.2~2'),
        ):
            spec = SimpleSpec(requirements[name].version_spec)
            self.assertTrue(spec.match(Version(old)))
            self.assertFalse(spec.match(Version(newer)))
        self.assertIs(requirements['espressif/esp_xiaozhi'].require, False)
        self.assertIsNot(requirements['espressif/brookesia_hal_adaptor'].require, False)
        # Model harmless lock metadata regeneration, retaining every registry identity.
        self.lock.write_bytes(self.original_lock + b'\n# bootstrap metadata\n')

    def test_pins_before_every_idf_command_and_restores_exact_source_bytes(self):
        identities = builder.registry_lock(self.lock)
        self.assertEqual(identities['espressif/esp_xiaozhi'], {
            'version': '0.1.2', 'component_hash': '8e2e8a32abee72b29fd1833990a033f07bc6e468867ece1176513da467292e3f'})
        self.assertEqual(identities['espressif/mcp-c-sdk'], {
            'version': '2.0.1', 'component_hash': '58252f2ca194794f11aff0ff559b6c16cc57c0838d99558011c2f95eeae87e00'})
        for _ in range(2):
            builder.configure_ci_board(self.root, self.diag, run=self.run_idf)
            self.assertEqual(self.manifest.read_bytes(), self.original_manifest)
            self.assertEqual(self.lock.read_bytes(), self.original_lock)
        self.assertEqual(len(self.calls), 8)
        self.assertEqual(self.calls[0][-2:], ['set-target', 'esp32s3'])
        self.assertIn('SDKCONFIG_DEFAULTS=sdkconfig.defaults;components/gen_bmgr_codes/board_manager.defaults', self.calls[3])
        self.assertEqual((self.diag / 'dependencies.original.lock').read_bytes(), self.original_lock)
        self.assertNotEqual((self.diag / 'dependencies.bootstrap.lock').read_bytes(), self.original_lock)

    def test_drifted_version_or_hash_fails_and_preserves_evidence(self):
        for field, original, replacement in (
            ('version', b'version: 0.1.2', b'version: 0.1.3~1'),
            ('hash', b'8e2e8a32abee72b29fd1833990a033f07bc6e468867ece1176513da467292e3f', b'0' * 64),
        ):
            with self.subTest(field=field):
                self.manifest.write_bytes(self.original_manifest)
                self.lock.write_bytes(self.original_lock)
                def drift(argv, *, check):
                    self.run_idf(argv, check=check)
                    self.lock.write_bytes(self.lock.read_bytes().replace(original, replacement))
                with self.assertRaisesRegex(ValueError, 'registry dependency drift'):
                    builder.configure_ci_board(self.root, self.diag, run=drift)
                self.assertIn(replacement, (self.diag / 'dependencies.bootstrap.lock').read_bytes())
                self.assertNotEqual(self.manifest.read_bytes(), self.original_manifest)

    def test_existing_conflict_fails_before_any_manifest_write(self):
        self.lock.write_bytes(self.original_lock.replace(b'version: 0.1.2', b'version: 0.1.3~1'))
        with self.assertRaisesRegex(ValueError, 'Conflicting dependency constraints'):
            builder.configure_ci_board(self.root, self.diag, run=self.run_idf)
        self.assertEqual(self.manifest.read_bytes(), self.original_manifest)
        self.assertEqual(self.calls, [])

    def test_failed_idf_or_external_manifest_change_cannot_reach_staging(self):
        def failed(argv, *, check):
            raise subprocess.CalledProcessError(1, argv)
        with self.assertRaises(subprocess.CalledProcessError):
            builder.configure_ci_board(self.root, self.diag, run=failed)
        self.assertNotEqual(self.manifest.read_bytes(), self.original_manifest)
        self.manifest.write_bytes(self.original_manifest)
        def changed(argv, *, check):
            self.run_idf(argv, check=check)
            if len(self.calls) == 4:
                self.manifest.write_text(self.manifest.read_text() + '# unexpected writer\n')
        with self.assertRaisesRegex(ValueError, 'manifest changed'):
            builder.configure_ci_board(self.root, self.diag, run=changed)
        self.assertTrue(self.manifest.read_text().endswith('# unexpected writer\n'))

    def test_missing_or_unknown_registry_identity_is_rejected(self):
        for mutation in ('missing', 'unknown'):
            with self.subTest(mutation=mutation):
                self.manifest.write_bytes(self.original_manifest)
                self.lock.write_bytes(self.original_lock)
                def changed(argv, *, check):
                    self.run_idf(argv, check=check)
                    text = self.lock.read_text()
                    if mutation == 'missing':
                        # Drop every entry: a vacuous identity comparison must fail.
                        self.lock.write_text('dependencies: {}\n')
                    else:
                        self.lock.write_text(text.replace('  espressif/esp_xiaozhi:', '  unexpected/component:'))
                with self.assertRaisesRegex(ValueError, 'registry dependency drift'):
                    builder.configure_ci_board(self.root, self.diag, run=changed)

    def test_workflow_runs_bootstrap_before_prepare_and_staging(self):
        workflow = yaml.safe_load((ROOT / '.github/workflows/firmware-build.yml').read_text())
        runs = '\n'.join(step.get('run', '') for job in workflow['jobs'].values() for step in job['steps'])
        bootstrap = runs.index('configure_ci_board(Path.cwd()')
        prepare = runs.index('python3 scripts/firmware/prepare_host_dependencies.py')
        staging = runs.index('python3 scripts/firmware/build_patched_firmware.py --workspace')
        self.assertLess(bootstrap, prepare)
        self.assertLess(prepare, staging)
        self.assertNotIn('idf.py -C firmware', runs[:bootstrap])


if __name__ == '__main__':
    unittest.main()
