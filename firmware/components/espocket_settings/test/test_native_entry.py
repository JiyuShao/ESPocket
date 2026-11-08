"""Configure the actual Native Settings CMake and stage with the locked Core helper."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1]
ROOT = APP.parents[2]
sys.path.insert(0, str(ROOT/'scripts/firmware'))
from build_patched_firmware import patches_for


class NativeEntryTest(unittest.TestCase):
    def test_native_is_the_only_product_selection(self):
        self.assertEqual(APP, ROOT/'firmware/components/espocket_settings')
        self.assertFalse((ROOT/'firmware/native_apps/settings').exists())
        self.assertTrue(APP.is_dir())
        for profile in ('production','audio-candidate','display-candidate','gui-candidate'):
            self.assertNotIn('espressif__brookesia_app_settings', [p[0] for p in patches_for(ROOT,profile)])
        main=(ROOT/'firmware/main/CMakeLists.txt').read_text()
        system=(ROOT/'firmware/components/espocket_system/CMakeLists.txt').read_text()
        self.assertIn('espocket_settings_dir espocket_settings COMPONENT_DIR', main)
        self.assertIn('espocket_settings_component_dir espocket_settings COMPONENT_DIR',system)
        self.assertIn('        espocket_settings brookesia_app_store', system)
        provenance=json.loads((APP/'upstream.json').read_text())
        self.assertEqual(provenance['product_app_id'],'brookesia.general.settings')
        self.assertEqual(provenance['product_component'],'espocket_settings')
        self.assertIn('Apache License',(APP/provenance['license']).read_text())
        self.assertIn('brookesia.general.settings',(APP/'src/private/settings_app_internal.hpp').read_text())

    def test_actual_component_configures_and_stages_exact_package(self):
        core=os.environ.get('ESPOCKET_SETTINGS_CORE_CMAKE')
        if not core:
            self.skipTest('set ESPOCKET_SETTINGS_CORE_CMAKE to the verified read-only Core input')
        core=Path(core)
        self.assertTrue((core/'cmake/runtime_app_stage.cmake').is_file())
        with tempfile.TemporaryDirectory(prefix='settings-native-cmake-') as directory:
            d=Path(directory)
            (d/'package_manager.cmake').write_text('function(cu_pkg_define_version directory)\nendfunction()\n')
            (d/'CMakeLists.txt').write_text(r'''
cmake_minimum_required(VERSION 3.16)
project(settings_entry LANGUAGES C CXX)
set(ESP_PLATFORM TRUE)
set(PROJECT_DIR "${CMAKE_CURRENT_SOURCE_DIR}")
set(BROOKESIA_SYSTEM_CORE_ESP_RESOURCE_STAGE_ROOT "${CMAKE_BINARY_DIR}/littlefs-root" CACHE PATH "isolated test staging root")
list(APPEND CMAKE_MODULE_PATH "${CMAKE_CURRENT_SOURCE_DIR}")
set(BROOKESIA_SYSTEM_CORE_COMPONENT_DIR "'''+str(core)+r'''")
function(idf_component_register)
 cmake_parse_arguments(ARG "" "" "SRCS;INCLUDE_DIRS;PRIV_INCLUDE_DIRS;REQUIRES" ${ARGN})
 add_library(settings_native STATIC ${ARG_SRCS})
 target_include_directories(settings_native PRIVATE ${ARG_INCLUDE_DIRS} ${ARG_PRIV_INCLUDE_DIRS})
 set(COMPONENT_LIB settings_native PARENT_SCOPE)
 set(SETTINGS_SOURCES "${ARG_SRCS}" CACHE INTERNAL "actual Settings CMake sources")
endfunction()
add_subdirectory("'''+str(APP)+r'''" settings)
get_property(stage_targets GLOBAL PROPERTY BROOKESIA_RUNTIME_APP_STAGE_TARGETS)
file(WRITE "${CMAKE_BINARY_DIR}/stage-target.txt" "${stage_targets}")
''')
            build=d/'build'
            configured=subprocess.run(['cmake','-S',str(d),'-B',str(build)],capture_output=True,text=True)
            self.assertEqual(configured.returncode,0,configured.stdout+configured.stderr)
            target=(build/'stage-target.txt').read_text()
            self.assertTrue(target.startswith('brookesia_stage_runtime_app_brookesia_general_settings_'))
            staged_result=subprocess.run(['cmake','--build',str(build),'--target',target,'--parallel','1'],capture_output=True,text=True)
            self.assertEqual(staged_result.returncode,0,staged_result.stdout+staged_result.stderr)
            staged=list(build.glob('littlefs-root/apps/brookesia.general.settings'))
            self.assertEqual(len(staged),1)
            module=importlib.util.spec_from_file_location('settings_resource_checker',ROOT/'firmware/main/check_resources.py')
            checker=importlib.util.module_from_spec(module);module.loader.exec_module(checker)
            checker.check_package(APP/'package',staged[0])
            cache=(build/'CMakeCache.txt').read_text()
            sources=cache.split('SETTINGS_SOURCES:INTERNAL=',1)[1].splitlines()[0].split(';')
            self.assertEqual(len(sources),8)
            self.assertTrue(all(Path(p).is_relative_to(APP/'src') for p in sources))


if __name__=='__main__':
    unittest.main()
