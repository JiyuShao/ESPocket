"""Validate App-owned artwork and the actual pre-start Core icon resource seam."""
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import struct
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location('resource_check', ROOT / 'firmware/main/check_resources.py')
CHECK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK)


class LauncherIconResources(unittest.TestCase):
    def assert_native_icon_contract(self, source):
        # C++ whitespace is insignificant around assignments and member access.
        self.assertRegex(source, r'\bicon_id\s*=\s*"launcher_icon"\s*;')
        self.assertRegex(source, r'\bicon_path\s*=\s*"images/index\.json"\s*;')
        self.assertRegex(source, r'\bresource_dir\s*=\s*[A-Za-z_]\w*\s*\.\s*id\s*\+\s*"/res"\s*;')

    def test_native_icon_contract_accepts_whitespace_and_rejects_wrong_declarations(self):
        declarations = [
            'm.icon_id="launcher_icon";',
            'm.icon_path="images/index.json";',
            'm.resource_dir=m.id+"/res";',
        ]
        for separator in ('', ' ', '\n\t'):
            source = separator.join(declarations)
            # Include whitespace within each declaration, as well as between them.
            source = source.replace('=', separator + '=' + separator)
            source = source.replace('+', separator + '+' + separator)
            source = source.replace('m.', 'm' + separator + '.' + separator)
            with self.subTest(whitespace=repr(separator)):
                self.assert_native_icon_contract(source)
        compact = ''.join(declarations)
        invalid_sources = [
            compact.replace('"launcher_icon"', '"wrong_icon"'),
            compact.replace('"images/index.json"', '"images/wrong.json"'),
            compact.replace('"images/index.json"', '"images/indexXjson"'),
            compact.replace('"/res"', '"/wrong"'),
            compact.replace('m.id+', 'm.other_id+'),
            compact.replace('m.resource_dir=', 'm.other_dir='),
            *(compact.replace(declaration, '') for declaration in declarations),
        ]
        for source in invalid_sources:
            with self.subTest(invalid_source=source):
                with self.assertRaises(AssertionError):
                    self.assert_native_icon_contract(source)

    def test_artwork_hashes_and_native_manifest_contract(self):
        manifest = json.loads((ROOT / 'scripts/firmware/icons/manifest.json').read_text())
        self.assertEqual(hashlib.sha256((ROOT / manifest['header']).read_bytes()).hexdigest(),
                         manifest['header_sha256'])
        for item in manifest['outputs']:
            for kind in ('svg', 'png'):
                self.assertEqual(hashlib.sha256((ROOT / item[kind]).read_bytes()).hexdigest(),
                                 item[kind + '_sha256'])
            if '/native_apps/' not in item['png']:
                continue
            app = ROOT / 'firmware/native_apps' / item['name']
            source = (app / 'src' / (item['name'] + '_app.cpp')).read_text()
            self.assert_native_icon_contract(source)
            CHECK.check_native_resources(app / 'resources/launcher')

    def test_runtime_launcher_icon_is_reachable_from_its_package(self):
        manifest = json.loads((ROOT / 'scripts/firmware/icons/manifest.json').read_text())
        runtime_outputs = [item for item in manifest['outputs'] if '/runtime_apps/' in item['png']]
        self.assertIn('calculator', [item['name'] for item in runtime_outputs])
        for item in runtime_outputs:
            with self.subTest(app=item['name']):
                source = ROOT / 'firmware/runtime_apps' / item['name'] / 'src'
                CHECK.check_package(source, runtime=True)
                resource = source / 'res'
                profile = json.loads((resource / 'profile.json').read_text())
                document = json.loads((resource / profile['root']).read_text())
                self.assertIn('images/index.json', document['assets'])
                images = json.loads((resource / 'images/index.json').read_text())['images']
                icon, = [image for image in images if image['id'] == profile['icon_id']]
                png = resource / 'images' / icon['src']
                self.assertEqual(png.resolve(), (ROOT / item['png']).resolve())
                self.assertEqual(png.read_bytes()[:8], b'\x89PNG\r\n\x1a\n')
                dimensions = struct.unpack('>II', png.read_bytes()[16:24])
                self.assertEqual(dimensions, (icon['width'], icon['height']))
                self.assertEqual(dimensions, (item['width'], item['height']))

    def test_staging_rejects_missing_corrupt_or_extra_resources(self):
        original = ROOT / 'firmware/native_apps/water/resources/launcher'
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / 'source'
            shutil.copytree(original, source)
            stage = root / 'stage'
            target = stage / 'espocket.app.water/res'
            shutil.copytree(source / 'res', target)
            CHECK.check_native_resources(source, stage)
            icon = target / 'images/launcher_icon.png'
            icon.write_bytes(b'corrupt')
            with self.assertRaisesRegex(ValueError, 'differ'):
                CHECK.check_native_resources(source, stage)
            icon.unlink()
            with self.assertRaisesRegex(ValueError, 'differ'):
                CHECK.check_native_resources(source, stage)
            shutil.copy2(source / 'res/images/launcher_icon.png', icon)
            (target / 'extra').write_text('stale')
            with self.assertRaisesRegex(ValueError, 'differ'):
                CHECK.check_native_resources(source, stage)
            (source / 'res/images/launcher_icon.png').write_bytes(b'bad PNG')
            with self.assertRaisesRegex(ValueError, 'differs from PNG'):
                CHECK.check_native_resources(source)


if __name__ == '__main__':
    unittest.main()
