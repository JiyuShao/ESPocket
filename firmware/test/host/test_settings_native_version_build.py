"""Compile the real Settings version function with Native and Host definitions.

The small CMake project models the Native directory/manifest naming convention;
it does not replace an ESP-IDF build or integrate the upstream package helper.
"""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[3]
SETTINGS = ROOT / 'firmware/components/espocket_settings'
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
            # Native Settings calls cu_pkg_define_version(COMPONENT_DIR). Its
            # directory name determines the public compile-definition prefix.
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
        platform = (SETTINGS / 'cmake/esp_platform.cmake').read_text()
        self.assertIn('cu_pkg_define_version(${COMPONENT_DIR})', platform)
        self.compile_version(
            'get_filename_component(component_name "' + SETTINGS.as_posix() + '" NAME)\n'
            'string(TOUPPER "${component_name}" component_prefix)\n'
            'file(READ "' + (SETTINGS / 'idf_component.yml').as_posix() + '" manifest)\n'
            'string(REGEX MATCH "(^|\\n)version: \\\"?([0-9]+)\\.([0-9]+)\\.([0-9]+)" _ "${manifest}")\n'
            'target_compile_definitions(version_probe PRIVATE\n'
            ' "${component_prefix}_VER_MAJOR=${CMAKE_MATCH_2}"\n'
            ' "${component_prefix}_VER_MINOR=${CMAKE_MATCH_3}"\n'
            ' "${component_prefix}_VER_PATCH=${CMAKE_MATCH_4}")\n')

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
