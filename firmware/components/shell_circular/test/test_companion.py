"""Execute the production companion state and production immutable asset timelines."""
import os
import importlib.util
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

OWNER = Path(__file__).resolve().parents[1]
ROOT = OWNER.parents[2]


class CompanionTest(unittest.TestCase):
    def test_electronic_source_cannot_claim_to_be_a_character_voice(self):
        spec = importlib.util.spec_from_file_location('verify_companions', OWNER / 'tools/verify_companions.py')
        verifier = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(verifier)
        with tempfile.TemporaryDirectory(prefix='companion-voice-policy-') as directory:
            owner = Path(directory) / 'firmware/components/shell_circular'
            inputs = owner / 'resources/companions'
            generated = owner / 'src/companions_generated'
            inputs.mkdir(parents=True)
            generated.mkdir(parents=True)
            manifest = json.loads((OWNER / 'resources/companions/inputs.json').read_text())
            manifest['faces'][0]['cry_source'] = 'https://cdn.jsdelivr.net/gh/PokeAPI/cries@old/cries/pokemon/latest/1.ogg'
            self.assertEqual(manifest['faces'][0]['cry_kind'], 'character_voice')
            data = (json.dumps(manifest) + '\n').encode()
            (inputs / 'inputs.json').write_bytes(data)
            report = json.loads((OWNER / 'src/companions_generated/manifest.json').read_text())
            report['input_sha256'] = hashlib.sha256(data).hexdigest()
            for name in report['artifacts']:
                (generated / name).symlink_to(OWNER / 'src/companions_generated' / name)
            (generated / 'manifest.json').write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, 'electronic voice source'):
                verifier.verify(owner)

    def test_checked_in_resources_and_english_copy(self):
        spec = importlib.util.spec_from_file_location('verify_companions', OWNER / 'tools/verify_companions.py')
        verifier = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(verifier)
        verifier.verify(OWNER)
        document = json.loads((OWNER / 'resources/gui.json').read_text())
        template = next(node for node in document['assets'] if node.get('id') == 'watch_pokemon')
        def inspect(node):
            for props, key in (('labelProps', 'text'),):
                text = node.get(props, {}).get(key, '')
                self.assertFalse(any('\u4e00' <= char <= '\u9fff' for char in text))
            for child in node.get('children', []):
                inspect(child)
        inspect(template['node'])

    def test_complete_resource_catalog_has_bounded_startup_stack(self):
        with tempfile.TemporaryDirectory(prefix='companion-catalog-stack-') as directory:
            subprocess.run([
                os.environ.get('CXX', 'clang++'), '-std=c++23', '-O2', '-c', '-DLV_CONF_SKIP',
                '-Wframe-larger-than=4096', '-Werror=frame-larger-than',
                '-I', str(ROOT / 'firmware/managed_components/lvgl__lvgl'),
                '-I', str(OWNER / 'test/support/overlay'), '-I', str(OWNER / 'include'),
                '-I', str(OWNER / 'src'), str(OWNER / 'src/companions_generated/companion_assets.cpp'),
                '-o', str(Path(directory) / 'catalog.o'),
            ], check=True)

    def test_rotation_interruption_persistence_and_layout(self):
        with tempfile.TemporaryDirectory(prefix='espocket-companion-') as directory:
            binary = Path(directory) / 'test'
            subprocess.run([
                os.environ.get('CXX', 'clang++'), '-std=c++23', '-DLV_CONF_SKIP',
                '-I', str(ROOT / 'firmware/managed_components/lvgl__lvgl'),
                '-I', str(OWNER / 'test/support/overlay'), '-I', str(OWNER / 'include'), '-I', str(OWNER / 'src'),
                str(OWNER / 'src/companion.cpp'), str(OWNER / 'src/watch_face.cpp'), str(OWNER / 'src/companions_generated/companion_assets.cpp'),
                str(OWNER / 'test/support/watchface/companion_scenarios.cpp'), '-o', str(binary),
            ], check=True)
            subprocess.run([str(binary)], check=True, timeout=15)
