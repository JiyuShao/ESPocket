"""Run current real Settings preparation with hash-verified read-only dependencies.

The descriptor supplies verified dependency bytes. Product, maintained patches,
resources and every native object are rebuilt from this checkout. Ordinary host
discovery keeps the test available without allocating that fixture; targeted runs set
``ESPOCKET_SETTINGS_PREPARING_DESCRIPTOR`` to the verified ``reuse.json`` path.
"""
import os
import hashlib
import importlib.util
from contextlib import nullcontext
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
FIXTURE = ROOT / "firmware/test/host/fixtures/settings_startup_preparing"
PREPARE_CASE = ROOT / "firmware/test/host/fixtures/real_product_assembly_failure/prepare_case.py"
sys.path.insert(0, str(FIXTURE))
from build import Build
from inputs import prepare_inputs


class PreparingBuildGuardsTest(unittest.TestCase):
    def test_corrupt_readonly_input_is_rejected_before_any_compiler(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            dependency = root / 'input.hpp'
            dependency.write_text('original')
            descriptor = root / 'reuse.json'
            (root / 'CMakeCache.txt').write_text('CMAKE_MAKE_PROGRAM:FILEPATH=' + sys.executable + '\n')
            descriptor.write_text(json.dumps(dict(build=str(root), verified_references=[dict(
                path=str(dependency), sha256=hashlib.sha256(dependency.read_bytes()).hexdigest())])))
            dependency.write_text('corrupt')
            builder = Build(root / 'fresh', descriptor)
            with self.assertRaisesRegex(RuntimeError, 'Readonly dependency drift'):
                builder.build()
            self.assertEqual(builder.commands, [])
            with self.assertRaisesRegex(ValueError, 'Fresh empty build output required'):
                Build(root / 'fresh', descriptor)

    def test_current_patch_order_and_locked_version_are_enforced(self):
        module_spec = importlib.util.spec_from_file_location('exact_patch_guard', ROOT / 'scripts/firmware/prepare_patched_component.py')
        patcher = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(patcher)
        def digest(text):
            return hashlib.sha256(text.encode()).hexdigest()
        def patch(before, after):
            return '--- a/source.cpp\n+++ b/source.cpp\n@@ -1 +1 @@\n-' + before + '\n+' + after + '\n'
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            frozen = root / 'frozen'
            source = frozen / 'inputs/brookesia_app_store'
            old = frozen / 'patches/brookesia_app_store'
            current = root / 'caller/firmware/patches/espressif__brookesia_app_store/1'
            for path in (source, old, current):
                path.mkdir(parents=True)
            (source / 'source.cpp').write_text('old-patched\n')
            (source / '.component_hash').write_text('abc123')
            (source / 'package/res').mkdir(parents=True)
            package_json = json.dumps({'assets': []})
            (source / 'package/res/root.json').write_text(package_json)
            (root / 'caller/firmware/dependencies.lock').write_text('components:\n  espressif/brookesia_app_store:\n    component_hash: abc123\n')
            (old / 'old.patch').write_text(patch('locked', 'old-patched'))
            (old / 'manifest.json').write_text(json.dumps(dict(patches=[dict(file='old.patch', sha256=digest((old / 'old.patch').read_text()))])))
            for name, before, after in (('one.patch', 'locked', 'first'), ('two.patch', 'first', 'current')):
                (current / name).write_text(patch(before, after))
            manifest = dict(registry_component_hash='abc123', source_files={'source.cpp': digest('locked\n'), '.component_hash': digest('abc123'), 'package/res/root.json': digest(package_json)},
                            patched_files={'source.cpp': digest('current\n'), '.component_hash': digest('abc123'), 'package/res/root.json': digest(package_json)},
                            patches=[dict(file=name, sha256=digest((current / name).read_text())) for name in ('one.patch', 'two.patch')])
            (current / 'manifest.json').write_text(json.dumps(manifest))
            descriptor = dict(base=str(frozen), components=[dict(name='brookesia_app_store', path=str(source))],
                              verified_references=[dict(path=str(p), sha256=hashlib.sha256(p.read_bytes()).hexdigest())
                                                   for p in source.rglob('*') if p.is_file()])
            receipt = prepare_inputs(root / 'caller', descriptor, root / 'prepared', patcher.apply_exact_patch)
            self.assertEqual((root / 'prepared/brookesia_app_store/source.cpp').read_text(), 'current\n')
            self.assertEqual((source / 'source.cpp').read_text(), 'old-patched\n')
            checker_spec = importlib.util.spec_from_file_location('actual_package_checker', ROOT / 'firmware/main/check_resources.py')
            checker = importlib.util.module_from_spec(checker_spec)
            checker_spec.loader.exec_module(checker)
            package = root / 'prepared/brookesia_app_store/package'
            self.assertFalse((package / 'res/root.json').is_symlink())
            checker.check_package(package)
            self.assertEqual([Path(p['path']).name for p in receipt['components'][0]['patches']], ['one.patch', 'two.patch'])
            manifest['source_files']['source.cpp'] = digest('different-upstream-version\n')
            (current / 'manifest.json').write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, 'Current locked source inventory mismatch'):
                prepare_inputs(root / 'caller', descriptor, root / 'wrong-version', patcher.apply_exact_patch)
            manifest['source_files']['source.cpp'] = digest('locked\n')
            manifest['patches'].reverse()
            (current / 'manifest.json').write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, 'Exact patch context mismatch'):
                prepare_inputs(root / 'caller', descriptor, root / 'wrong-order', patcher.apply_exact_patch)


class SettingsStartupPreparingTest(unittest.TestCase):
    def test_install_does_not_apply_an_unread_wifi_default(self):
        # Compile the actual complete production method with a service-side-effect spy.
        source = (ROOT / "firmware/components/espocket_settings/src/app/lifecycle.ipp").read_text()
        start = source.index("std::expected<void, std::string> SettingsApp::on_install(")
        body = source.index("{", start)
        depth, end = 1, body + 1
        while depth:
            depth += (source[end] == "{") - (source[end] == "}")
            end += 1
        harness = r'''
#include <expected>
#include <string>
#include <cassert>
#define BROOKESIA_LOG_TRACE_GUARD_WITH_THIS()
namespace probe {
namespace system::core {struct AppContext {};}
struct SettingsApp {
 struct Wifi {bool enabled=true;} wifi_ui_state_;
 struct DebugUiState {} debug_ui_state_;
 int applied=0;
 void bind_storage_service() {}
 void bind_wifi_service() {}
 void apply_wifi_enabled_preference_to_service() {++applied;}
 std::expected<void,std::string> on_install(system::core::AppContext &);
};
''' + source[start:end] + r'''
}
int main(){probe::SettingsApp app;probe::system::core::AppContext context;
assert(app.on_install(context));assert(app.applied==0);}
'''
        with tempfile.TemporaryDirectory(prefix="espocket-settings-install-") as directory:
            cpp, binary = Path(directory) / "install.cpp", Path(directory) / "install"
            cpp.write_text(harness)
            subprocess.run([os.environ.get("CXX", "clang++"), "-std=c++23", str(cpp), "-o", str(binary)], check=True)
            subprocess.run([str(binary)], check=True)

    def test_real_preference_recovery_cancellation_and_input_paths(self):
        descriptor = os.environ.get("ESPOCKET_SETTINGS_PREPARING_DESCRIPTOR")
        if not descriptor:
            self.skipTest("set ESPOCKET_SETTINGS_PREPARING_DESCRIPTOR for the bounded real fixture")
        descriptor = Path(descriptor)
        self.assertTrue(descriptor.is_file())
        retained = os.environ.get("ESPOCKET_SETTINGS_PREPARING_OUTPUT")
        directory_context = nullcontext(retained) if retained else tempfile.TemporaryDirectory(prefix="espocket-settings-preparing-")
        with directory_context as directory:
            output = Path(directory) / "build"
            build = Build(output, descriptor)
            binary = build.build()
            case = output / "case"
            build.run([sys.executable, PREPARE_CASE, ROOT, build.inputs, case])
            for mode in ("missing", "success", "failure", "timeout", "exit", "stop", "restart", "uninstall", "top", "power", "baseline"):
                _, stdout, stderr = build.run([binary, case, mode, "0" if mode in ("missing", "success", "baseline") else "600"])
                output_text = stdout + stderr
                self.assertIn("actual_Settings=1", output_text)
                self.assertIn("actual_GUI_LVGL=1", output_text)
                self.assertIn("verdict=PASS", output_text)
                self.assertIn("startup_settings_writes=0 startup_settings_lists=0", output_text)
                if mode in ("failure", "timeout"):
                    self.assertIn("actual_failure_dialog=1", output_text)
                    self.assertIn("actual_Core_Retry=1 saved_preferences_restored=1", output_text)
                elif mode == "exit":
                    self.assertIn("actual_Core_Exit=1 stopped=1", output_text)
                elif mode in ("stop", "restart", "uninstall"):
                    self.assertIn("old_mailbox_revoked=1 late_result_ignored=1", output_text)
            self.assertTrue((output / "commands.json").is_file())


if __name__ == "__main__":
    unittest.main()
