"""Exercise the board bootstrap CLI on real pinned inputs, without the network."""
import hashlib
import fnmatch
import json
from pathlib import Path
import re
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
        self.assertEqual(len(evidence['constraints']), 80)
        # Independently read every immutable input, without the helper's merge function.
        original = {}
        for match in re.finditer(r'^  ([^ \n]+):\n(.*?)(?=^  [^ \n]+:|^\S|\Z)',
                                 before[INPUTS[0]].decode(), re.MULTILINE | re.DOTALL):
            version = re.search(r'^    version: (.+)$', match[2], re.MULTILINE)
            checksum = re.search(r'^    component_hash: (.+)$', match[2], re.MULTILINE)
            if version and checksum:
                original[match[1]] = {'version': version[1], 'component_hash': checksum[1]}
        for name in INPUTS[2:]:
            for component, identity in json.loads(before[name])['dependencies'].items():
                if component in original:
                    self.assertEqual(original[component], identity, component)
                original[component] = identity
        self.assertEqual(evidence['constraints'], original)
        self.assertEqual(original['espressif/esp-sr'], {
            'version': '2.4.4',
            'component_hash': 'e89fce9c0afe1b6782a9fbc65b5fc2ba5841ed4a39704d08414aad891ccce1a3'})
        for name, identity in original.items():
            pattern = (r'^  ' + re.escape(name) + r':(?: "' + re.escape(identity['version']) +
                       r'"$|\n    version: "' + re.escape(identity['version']) + r'"$)')
            self.assertRegex(manifest, re.compile(pattern, re.MULTILINE), name)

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

    def test_hash_only_conflicting_supplement_is_rejected_before_any_write(self):
        path = self.root / INPUTS[2]
        supplement = json.loads(path.read_text())
        supplement['dependencies']['espressif/esp_xiaozhi']['component_hash'] = '0' * 64
        path.write_text(json.dumps(supplement))
        before = {name: (self.root / name).read_bytes() for name in INPUTS}
        result = self.run_cli()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Conflicting dependency constraints', result.stderr)
        for name, content in before.items():
            self.assertEqual((self.root / name).read_bytes(), content, name)

    def test_workflow_pins_before_first_configuration_and_keeps_staging_gate(self):
        workflow = (ROOT / '.github/workflows/firmware-build.yml').read_text()
        bootstrap = workflow.index('configure_ci_board(Path.cwd()')
        # The workflow now uses the verified bootstrap Owner rather than
        # spelling its four IDF commands inline. Keep the pin-before-configure
        # contract and both defaults visible at that actual boundary.
        builder = (ROOT / 'scripts/firmware/build_patched_firmware.py').read_text()
        helper = builder.split('def configure_ci_board(', 1)[1].split('\ndef ', 1)[0]
        self.assertLess(helper.index('manifest.write_bytes(pinned)'),
                        helper.index('for command in commands:'))
        commands = ("['set-target', 'esp32s3']", "['reconfigure']",
                    "['gen-bmgr-config', '-b', str(board)]",
                    "['-D', 'SDKCONFIG_DEFAULTS=sdkconfig.defaults;components/gen_bmgr_codes/board_manager.defaults', 'reconfigure']")
        positions = [helper.index(command) for command in commands]
        self.assertEqual(positions, sorted(positions))
        self.assertNotIn('idf.py -C firmware', workflow[:bootstrap])
        self.assertIn('manifest.write_bytes(original_manifest)', helper)
        self.assertIn('lock.write_bytes(original_lock)', helper)
        restore = workflow.index('python3 scripts/firmware/prepare_host_dependencies.py')
        stage = workflow.index('python3 scripts/firmware/build_patched_firmware.py')
        self.assertLess(bootstrap, restore)
        self.assertLess(restore, stage)
        self.assertIn('permissions:\n  contents: read', workflow)
        self.assertIn('prepare_host_dependencies.py --destination "$locked_inputs"', workflow)
        self.assertIn('--managed-components "$locked_inputs"', workflow)

    def test_helper_changes_match_both_firmware_workflow_triggers(self):
        relative = SCRIPT.relative_to(ROOT).as_posix()
        workflow = (ROOT / '.github/workflows/firmware-build.yml').read_text()
        for start, end in (('  pull_request:', '  push:'),
                           ('  push:', '  workflow_dispatch:')):
            section = workflow.split(start, 1)[1].split(end, 1)[0]
            patterns = re.findall(r'- "([^"]+)"', section)
            self.assertTrue(any(fnmatch.fnmatchcase(relative, pattern) for pattern in patterns), start)
            # Exercise both actual PR heads and the existing feature/** branch contract.
            if start == '  push:':
                branch_section = section.split('paths:', 1)[0]
                branches = re.findall(r'- "([^"]+)"', branch_section)
                for branch in ('feature/039-ci-icon-resource-fix',
                               'feature/039-development-release-promotion-v4',
                               'feature/arbitrary-future-delivery', 'feature/nested/delivery'):
                    self.assertTrue(not branches or any(
                        fnmatch.fnmatchcase(branch, pattern) for pattern in branches), branch)


if __name__ == '__main__':
    unittest.main()
