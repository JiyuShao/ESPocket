"""Compile the real Settings version function with production CMake definitions."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[3]
SETTINGS = ROOT / 'firmware/native_apps/settings'
PRODUCT_FIXTURE = ROOT / 'firmware/test/host/fixtures/real_product_assembly_failure'


class SettingsNativeVersionBuildTest(unittest.TestCase):
    def compile_version(self, definitions):
        source = (SETTINGS / 'src/settings_app.cpp').read_text()
        start = source.index('std::string make_app_version()')
        body = source.index('{', start)
        depth, end = 1, body + 1
        while depth:
            depth += (source[end] == '{') - (source[end] == '}')
            end += 1
        # Preserve the complete production function, including every macro use.
        harness = '#include <string>\n#include <iostream>\n' + source[start:end]
        harness += '\nint main() { std::cout << make_app_version(); }\n'
        version = re.search(r'^version:\s*["\']?(\d+\.\d+\.\d+)',
                            (SETTINGS / 'idf_component.yml').read_text(), re.MULTILINE)
        self.assertIsNotNone(version)
        with tempfile.TemporaryDirectory(prefix='espocket-settings-native-version-') as directory:
            project = Path(directory)
            (project / 'version.cpp').write_text(harness)
            # Execute the production version definitions over the unchanged function.
            cmake = ('cmake_minimum_required(VERSION 3.20)\n'
                     'project(settings_version_probe LANGUAGES CXX)\n'
                     'add_executable(version_probe version.cpp)\n'
                     + definitions)
            (project / 'CMakeLists.txt').write_text(cmake)
            env = dict(os.environ, CMAKE_BUILD_PARALLEL_LEVEL='1')
            subprocess.run(['cmake', '-S', str(project), '-B', str(project / 'build')],
                           check=True, env=env, timeout=30, capture_output=True, text=True)
            built = subprocess.run(['cmake', '--build', str(project / 'build'), '--parallel', '1'],
                                   env=env, timeout=30, capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            result = subprocess.run([str(project / 'build/version_probe')], check=True,
                                    capture_output=True, text=True, timeout=5)
            self.assertEqual(result.stdout, version.group(1))

    def test_native_directory_and_manifest_definitions_compile_real_function(self):
        component = (SETTINGS / 'CMakeLists.txt').read_text()
        self.assertIn('include("${COMPONENT_DIR}/cmake/product_version.cmake")', component)
        self.compile_version(
            'set(COMPONENT_DIR "' + SETTINGS.as_posix() + '")\n'
            'set(COMPONENT_LIB version_probe)\n'
            'include("${COMPONENT_DIR}/cmake/product_version.cmake")\n')

    def test_product_host_fixture_supplies_native_version_definitions(self):
        fixture = (PRODUCT_FIXTURE / 'CMakeLists.txt').read_text()
        definitions = re.findall(r'target_compile_definitions\(actual_product PRIVATE ([^)]*)\)',
                                 fixture)
        self.assertTrue(definitions)
        # Execute the fixture's actual definitions over the same real function.
        self.compile_version('target_compile_definitions(version_probe PRIVATE\n'
                             + '\n'.join(definitions) + ')\n')


if __name__ == '__main__':
    unittest.main()
