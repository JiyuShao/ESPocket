"""Runtime redistribution requires a decision and auditable source evidence."""
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/firmware'))
from artifact_policy import assert_source_redistributable
from prepare_local_runtime_apps import prepare as pack
from prepare_runtime_release import prepare as release
from stage_local_runtime_apps import stage


class RuntimeArtifactPolicyTest(unittest.TestCase):
    def test_rights_documents_and_explicit_boolean_are_required(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            manifest = source / 'manifest.json'
            declared = {'package': {}, 'license': 'LICENSE', 'provenance': 'PROVENANCE.md'}
            (source / 'LICENSE').write_text('Synthetic fixture license')
            (source / 'PROVENANCE.md').write_text('Synthetic fixture provenance')
            for flag in (False, 'true', 1):
                manifest.write_text(json.dumps({**declared, 'redistributable': flag}))
                with self.assertRaisesRegex(ValueError, 'redistributable:true'):
                    assert_source_redistributable(source, 'bpk')
            declared['redistributable'] = True
            for field in ('license', 'provenance'):
                manifest.write_text(json.dumps({key: value for key, value in declared.items() if key != field}))
                with self.assertRaisesRegex(ValueError, field):
                    assert_source_redistributable(source, 'bpk')
            manifest.write_text(json.dumps({**declared, 'license': '../LICENSE'}))
            with self.assertRaisesRegex(ValueError, 'license'):
                assert_source_redistributable(source, 'bpk')
            manifest.write_text(json.dumps(declared))
            self.assertEqual(assert_source_redistributable(source, 'bpk'), declared)
            (source / 'PROVENANCE.md').unlink()
            with self.assertRaisesRegex(ValueError, 'provenance'):
                assert_source_redistributable(source, 'bpk')

    def test_uncleared_apps_blocked_before_tools_or_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / 'no-output'
            for name in ('ai_chatbot', 'calculator'):
                source = ROOT / 'firmware/runtime_apps' / name / 'src'
                with self.subTest(name=name):
                    with self.assertRaisesRegex(ValueError, 'blocked from bpk'):
                        pack(name, output, node='must-not-run')
                    with self.assertRaisesRegex(ValueError, 'blocked from release'):
                        release(source, root / 'missing-keys', output, 'https://example.invalid', node='must-not-run')
                    self.assertFalse(output.exists())
            with self.assertRaisesRegex(ValueError, 'blocked from staging'):
                stage(root / 'missing-backup', output)
            self.assertFalse(output.exists())

    def test_all_default_builtins_pass_rights_gate(self):
        runtime = ROOT / 'firmware/runtime_apps'
        config = (runtime / 'builtin_apps.cmake').read_text()
        names = re.search(r'set\(espocket_builtin_apps\s+([^)]*)\)', config).group(1).split()
        self.assertNotIn('ai_chatbot', names)
        self.assertNotIn('calculator', names)
        for name in names:
            assert_source_redistributable(runtime / name / 'src', 'staging')
