"""Shared Product case staging includes the real System startup resource."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[3]
PREPARE = ROOT / 'firmware/test/host/fixtures/real_product_assembly_failure/prepare_case.py'


class ProductResourceStagingTest(unittest.TestCase):
    def test_shared_case_stages_byte_exact_system_resources_and_inventory(self):
        store = Path(os.environ.get(
            'ESPOCKET_RESOURCE_STAGING_STORE_PACKAGE',
            ROOT / 'firmware/managed_components/espressif__brookesia_app_store/package',
        ))
        self.assertTrue(store.is_dir(), 'Real Store package required; prepare host dependencies')
        with tempfile.TemporaryDirectory(prefix='espocket-product-resource-stage-') as directory:
            root = Path(directory)
            inputs = root / 'inputs'
            (inputs / 'brookesia_app_store').mkdir(parents=True)
            # The entry only reads this real dependency package; no SDK copy.
            (inputs / 'brookesia_app_store/package').symlink_to(store.resolve(), target_is_directory=True)
            case = root / 'case'
            subprocess.run([sys.executable, '-B', str(PREPARE), str(ROOT), str(inputs), str(case)],
                           check=True, timeout=30)
            member = 'system/circular/startup.json'
            document = case / member
            self.assertTrue(document.is_file(), 'Product initialization requires ' + member)
            source = ROOT / 'firmware/components/shell_circular/resources/startup.json'
            self.assertEqual(document.read_bytes(), source.read_bytes())
            inventory = json.loads((case / 'staged-inputs.json').read_text())
            self.assertEqual(inventory[member], hashlib.sha256(source.read_bytes()).hexdigest())
            # Every staged package and System file must be accounted for.
            staged = {path.relative_to(case).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                      for tree in (case / 'apps', case / 'system')
                      for path in tree.rglob('*') if path.is_file()}
            self.assertEqual(inventory, staged)
            self.assertTrue(any(name.startswith('apps/') for name in inventory))


if __name__ == '__main__':
    unittest.main()
