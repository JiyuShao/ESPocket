"""Exercise the board bootstrap CLI on real pinned inputs, without the network."""
import hashlib
import fnmatch
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / 'scripts/firmware/prepare_patched_board_constraints.py'
INPUTS = ('firmware/dependencies.lock', 'firmware/main/idf_component.yml',
          'firmware/store-app-dependencies.json',
          'firmware/patches/espressif__brookesia_hal_adaptor/0.8.4/audio-candidate-dependencies.json')


class CIBoardConstraintsTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for name in INPUTS:
            destination = self.root / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, destination)

    def run_cli(self):
        return subprocess.run([sys.executable, '-B', str(SCRIPT), '--root', str(self.root)],
                              capture_output=True, text=True, timeout=30)

    def test_cli_pins_original_versions_and_preserves_every_lock_byte(self):
        before = {name: (self.root / name).read_bytes() for name in INPUTS}
        result = self.run_cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        evidence = json.loads(result.stdout)
        manifest = (self.root / INPUTS[1]).read_text()
        for name, version in (('espressif/esp_xiaozhi', '0.1.2'),
                              ('espressif/mcp-c-sdk', '2.0.1')):
            self.assertIn(f'  {name}:\n    version: "{version}"\n    require: no\n', manifest)
            self.assertEqual(evidence['constraints'][name]['version'], version)
        self.assertIn('  espressif/brookesia_agent_xiaozhi: "0.8.2"\n', manifest)
        for name in INPUTS:
            if name != INPUTS[1]:
                self.assertEqual((self.root / name).read_bytes(), before[name], name)
        self.assertEqual(evidence['registry_lock_sha256'],
                         hashlib.sha256(before[INPUTS[0]]).hexdigest())
        self.assertEqual(evidence['manifest_before_sha256'],
                         hashlib.sha256(before[INPUTS[1]]).hexdigest())
        self.assertEqual(evidence['manifest_after_sha256'],
                         hashlib.sha256(manifest.encode()).hexdigest())
        self.assertGreater(len(evidence['constraints']), 2)

    def test_second_invocation_is_idempotent(self):
        first = self.run_cli()
        self.assertEqual(first.returncode, 0, first.stderr)
        before = (self.root / INPUTS[1]).read_bytes()
        second = self.run_cli()
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual((self.root / INPUTS[1]).read_bytes(), before)
        evidence = json.loads(second.stdout)
        self.assertEqual(evidence['manifest_before_sha256'], evidence['manifest_after_sha256'])

    def test_conflicting_supplement_is_rejected_before_manifest_write(self):
        path = self.root / INPUTS[2]
        supplement = json.loads(path.read_text())
        supplement['dependencies']['espressif/esp_xiaozhi']['version'] = '0.1.3~1'
        path.write_text(json.dumps(supplement))
        before = {name: (self.root / name).read_bytes() for name in INPUTS}
        result = self.run_cli()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Conflicting dependency constraints', result.stderr)
        for name, content in before.items():
            self.assertEqual((self.root / name).read_bytes(), content, name)

    def test_workflow_pins_before_first_configuration_and_keeps_staging_gate(self):
        workflow = (ROOT / '.github/workflows/firmware-build.yml').read_text()
        bootstrap = workflow.index('python3 scripts/firmware/prepare_patched_board_constraints.py')
        self.assertLess(bootstrap, workflow.index('idf.py -C firmware set-target esp32s3'))
        self.assertLess(bootstrap, workflow.index('idf.py -C firmware reconfigure'))
        restore = workflow.index('python3 scripts/firmware/prepare_host_dependencies.py')
        stage = workflow.index('python3 scripts/firmware/build_patched_firmware.py')
        self.assertLess(bootstrap, restore)
        self.assertLess(restore, stage)
        self.assertIn('permissions:\n  contents: read', workflow)

    def test_helper_changes_require_firmware_ci_in_existing_policy(self):
        policy = json.loads((ROOT / 'scripts/agents/pr-check-policy.json').read_text())
        relative = SCRIPT.relative_to(ROOT).as_posix()
        conditional = next(item for item in policy['conditional_checks'] if item['name'] == 'build')
        suite = next(item for item in policy['required_suites'] if 'build' in item['checks'])
        for patterns in (conditional['paths'], suite['paths']):
            self.assertTrue(any(fnmatch.fnmatchcase(relative, pattern) for pattern in patterns))
        workflow = (ROOT / '.github/workflows/firmware-build.yml').read_text()
        self.assertEqual(workflow.count('"scripts/firmware/*patched*.py"'), 2)


if __name__ == '__main__':
    unittest.main()
