"""Validate App-owned artwork and the actual pre-start Core icon resource seam."""
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location('resource_check', ROOT / 'firmware/main/check_resources.py')
CHECK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK)


class LauncherIconResources(unittest.TestCase):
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
            self.assertIn('icon_id = "launcher_icon"', source)
            self.assertIn('icon_path = "images/index.json"', source)
            self.assertIn('.id + "/res"', source)
            CHECK.check_native_resources(app / 'resources/launcher')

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
