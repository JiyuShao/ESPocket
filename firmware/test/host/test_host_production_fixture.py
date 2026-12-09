"""Verify the standalone Host target and its real production fixture gate."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]


class HostProductionFixtureTests(unittest.TestCase):
    def test_real_fixture_requires_explicit_prepared_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([
                'cmake', '-S', str(ROOT / 'firmware/host'), '-B', str(Path(directory) / 'build'),
                '-DESPOCKET_HOST_ENABLE_REAL_FIXTURE=ON',
            ], text=True, capture_output=True, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('requires INPUT_ROOT and CRYPTO_ROOT', result.stderr)

    def test_real_fixture_target_is_declared_and_uses_existing_production_fixture(self):
        cmake = (ROOT / 'firmware/host/CMakeLists.txt').read_text()
        fixture = ROOT / 'firmware/test/host/fixtures/real_owner_lifecycle/CMakeLists.txt'
        self.assertIn('ESPOCKET_HOST_ENABLE_REAL_FIXTURE', cmake)
        self.assertIn('espocket_host_production_fixture', cmake)
        self.assertIn('real_owner_lifecycle', cmake)
        self.assertIn('file(GLOB_RECURSE sources', fixture.read_text())
        self.assertIn('target_link_libraries(native_proof PRIVATE system_core runtime_js)', fixture.read_text())


if __name__ == '__main__':
    unittest.main()
