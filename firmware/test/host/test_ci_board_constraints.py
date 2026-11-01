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
sys.path.insert(0, str(ROOT))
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

    def assert_workflow_trigger_policy(self, root):
        from scripts.agents.pr_checks import validate_policy

        policy = json.loads((root / 'scripts/agents/pr-check-policy.json').read_text())
        disabled = validate_policy(policy)
        workflows = {name: (root / '.github/workflows' / name).read_text()
                     for name in ('firmware-build.yml', 'host-check.yml')}
        for name, workflow in workflows.items():
            self.assertIn('permissions:\n  contents: read', workflow, name)
        if disabled:
            for name, workflow in workflows.items():
                events = re.search(r'^on:\n(.*?)(?=^[^\s#]|\Z)', workflow, re.MULTILINE | re.DOTALL)
                self.assertIsNotNone(events, name)
                lines = [line.strip() for line in events[1].splitlines()
                         if line.strip() and not line.lstrip().startswith('#')]
                self.assertEqual(lines, ['workflow_dispatch:'], name)
                jobs = re.search(r'^jobs:\n(.*)', workflow, re.MULTILINE | re.DOTALL)
                self.assertIsNotNone(jobs, name)
                sections = re.findall(r'^  [\w-]+:\n(.*?)(?=^  [\w-]+:|\Z)',
                                      jobs[1], re.MULTILINE | re.DOTALL)
                self.assertTrue(sections, name)
                # Reject unparsed job declarations rather than overlooking their guards.
                self.assertEqual(len(sections), len(re.findall(
                    r'^  [^\s#].*$', jobs[1], re.MULTILINE)), name)
                for section in sections:
                    guards = re.findall(r'^    if: (.*)$', section, re.MULTILINE)
                    self.assertEqual(guards, ['${{ false }}'], name)
            return
        relative = SCRIPT.relative_to(ROOT).as_posix()
        workflow = workflows['firmware-build.yml']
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


    def test_helper_changes_match_both_firmware_workflow_triggers(self):
        self.assert_workflow_trigger_policy(ROOT)

    def workflow_fixture(self, *, disabled):
        policy = json.loads((ROOT / 'scripts/agents/pr-check-policy.json').read_text())
        policy['cloud_ci'] = 'user_disabled' if disabled else 'required'
        destination = self.root / 'scripts/agents/pr-check-policy.json'
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(json.dumps(policy))
        for name in ('firmware-build.yml', 'host-check.yml'):
            text = (ROOT / '.github/workflows' / name).read_text()
            events = 'on:\n  workflow_dispatch:\n\n'
            if not disabled:
                events = ('on:\n  pull_request:\n    paths:\n'
                          '      - "scripts/firmware/*patched*.py"\n'
                          '  push:\n    branches:\n      - "feature/**"\n'
                          '    paths:\n      - "scripts/firmware/*patched*.py"\n'
                          '  workflow_dispatch:\n\n')
            text = re.sub(r'^on:\n.*?(?=^\S)', lambda match: events, text,
                          count=1, flags=re.MULTILINE | re.DOTALL)
            destination = self.root / '.github/workflows' / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(text)
        return self.root

    def test_workflow_trigger_contract_accepts_both_policy_modes(self):
        for disabled in (False, True):
            with self.subTest(disabled=disabled):
                self.assert_workflow_trigger_policy(self.workflow_fixture(disabled=disabled))

    def test_disabled_policy_rejects_automatic_triggers_and_nonfalse_job_guards(self):
        mutations = (
            ('automatic-pr', lambda text: text.replace('  workflow_dispatch:', '  pull_request:\n  workflow_dispatch:')),
            ('automatic-push', lambda text: text.replace('  workflow_dispatch:', '  push:\n  workflow_dispatch:')),
            ('automatic-schedule', lambda text: text.replace('  workflow_dispatch:', '  schedule:\n    - cron: "0 0 * * *"\n  workflow_dispatch:')),
            ('missing-guard', lambda text: text.replace('    if: ${{ false }}\n', '')),
            ('true-guard', lambda text: text.replace('    if: ${{ false }}', '    if: ${{ true }}')),
            ('quoted-unguarded-job', lambda text: text + '\n  \"accidental\":\n    runs-on: ubuntu-24.04\n    steps: []\n'),
            ('inline-unguarded-job', lambda text: text + '\n  accidental: {runs-on: ubuntu-24.04, steps: []}\n'),
            ('extra-unguarded-job', lambda text: text + '\n  accidental:\n    runs-on: ubuntu-24.04\n    steps: []\n'),
        )
        for name in ('firmware-build.yml', 'host-check.yml'):
            for case, mutate in mutations:
                with self.subTest(workflow=name, case=case):
                    root = self.workflow_fixture(disabled=True)
                    path = root / '.github/workflows' / name
                    path.write_text(mutate(path.read_text()))
                    with self.assertRaises(AssertionError):
                        self.assert_workflow_trigger_policy(root)

    def test_workflow_trigger_contract_rejects_missing_or_malformed_policy(self):
        for case in ('missing', 'invalid-json', 'invalid-mode', 'missing-decision', 'invalid-required-checks'):
            with self.subTest(case=case):
                root = self.workflow_fixture(disabled=True)
                path = root / 'scripts/agents/pr-check-policy.json'
                policy = json.loads(path.read_text())
                if case == 'missing':
                    path.unlink()
                elif case == 'invalid-json':
                    path.write_text('{')
                else:
                    if case == 'invalid-mode':
                        policy['cloud_ci'] = 'sometimes'
                    elif case == 'missing-decision':
                        del policy['decision_id']
                    else:
                        policy['required_checks'] = 'validate'
                    path.write_text(json.dumps(policy))
                with self.assertRaises((OSError, ValueError)):
                    self.assert_workflow_trigger_policy(root)

    def test_normal_policy_retains_helper_paths_and_all_feature_branches(self):
        for event in ('pull_request', 'push'):
            with self.subTest(missing_helper_path=event):
                root = self.workflow_fixture(disabled=False)
                path = root / '.github/workflows/firmware-build.yml'
                text = path.read_text()
                start = text.index('  ' + event + ':')
                end = text.index('  push:' if event == 'pull_request' else '  workflow_dispatch:', start)
                section = text[start:end].replace('scripts/firmware/*patched*.py', 'unrelated/**')
                path.write_text(text[:start] + section + text[end:])
                with self.assertRaises(AssertionError):
                    self.assert_workflow_trigger_policy(root)
        for branch in ('feature/039-ci-icon-resource-fix',
                       'feature/039-development-release-promotion-v4',
                       'feature/arbitrary-future-delivery', 'feature/nested/delivery'):
            with self.subTest(excluded_branch=branch):
                root = self.workflow_fixture(disabled=False)
                path = root / '.github/workflows/firmware-build.yml'
                # Retain coverage for every other branch, excluding this one only.
                branches = ('feature/039-ci-icon-resource-fix',
                            'feature/039-development-release-promotion-v4',
                            'feature/arbitrary-future-delivery', 'feature/nested/delivery')
                allowed = '\n'.join('      - "' + item + '"' for item in branches if item != branch)
                path.write_text(path.read_text().replace('      - "feature/**"', allowed))
                with self.assertRaisesRegex(AssertionError, re.escape(branch)):
                    self.assert_workflow_trigger_policy(root)


    def test_disabled_event_mapping_allows_column_zero_comments(self):
        for name in ('firmware-build.yml', 'host-check.yml'):
            with self.subTest(workflow=name):
                root = self.workflow_fixture(disabled=True)
                path = root / '.github/workflows' / name
                path.write_text(path.read_text().replace(
                    '  workflow_dispatch:\n',
                    '# before the first event\n  workflow_dispatch:\n# after the last event\n'))
                self.assert_workflow_trigger_policy(root)

    def test_disabled_event_mapping_rejects_automatic_events_after_comments(self):
        for name in ('firmware-build.yml', 'host-check.yml'):
            for event in ('pull_request', 'push', 'schedule'):
                with self.subTest(workflow=name, event=event):
                    root = self.workflow_fixture(disabled=True)
                    path = root / '.github/workflows' / name
                    automatic = '  ' + event + ':\n'
                    if event == 'schedule':
                        automatic += '    - cron: "0 0 * * *"\n'
                    path.write_text(path.read_text().replace(
                        '  workflow_dispatch:\n',
                        '  workflow_dispatch:\n# event policy comment\n' + automatic))
                    with self.assertRaises(AssertionError):
                        self.assert_workflow_trigger_policy(root)

    def test_normal_event_mapping_retains_helper_paths_across_comments(self):
        root = self.workflow_fixture(disabled=False)
        for name in ('firmware-build.yml', 'host-check.yml'):
            path = root / '.github/workflows' / name
            text = path.read_text()
            for event in ('pull_request', 'push'):
                text = text.replace('  ' + event + ':\n',
                                    '# event policy comment\n  ' + event + ':\n')
            path.write_text(text)
        self.assert_workflow_trigger_policy(root)
        path = root / '.github/workflows/firmware-build.yml'
        original = path.read_text()
        for event in ('pull_request', 'push'):
            with self.subTest(missing_helper_path=event):
                start = original.index('  ' + event + ':')
                end = original.index('  push:' if event == 'pull_request' else '  workflow_dispatch:', start)
                section = original[start:end].replace('scripts/firmware/*patched*.py', 'unrelated/**')
                path.write_text(original[:start] + section + original[end:])
                with self.assertRaises(AssertionError):
                    self.assert_workflow_trigger_policy(root)


if __name__ == '__main__':
    unittest.main()
