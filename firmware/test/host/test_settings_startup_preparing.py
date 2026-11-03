"""Run the real Settings preparation fixture when a frozen build descriptor is supplied.

The descriptor is intentionally explicit because this proof consumes the locked native
assembly prepared by the bounded evidence runner.  Ordinary host discovery keeps the
test available without allocating that large fixture; CI/targeted runs set
``ESPOCKET_SETTINGS_PREPARING_DESCRIPTOR`` to the verified ``reuse.json`` path.
"""
import os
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
        descriptor_data = json.loads(descriptor.read_text())
        retained = os.environ.get("ESPOCKET_SETTINGS_PREPARING_OUTPUT")
        directory_context = nullcontext(retained) if retained else tempfile.TemporaryDirectory(prefix="espocket-settings-preparing-")
        with directory_context as directory:
            output = Path(directory) / "build"
            build = Build(output, descriptor)
            binary = build.build()
            case = output / "case"
            old = Path(descriptor_data["product"])
            inputs = old.parent / "inputs"
            if not old.is_dir() or not inputs.is_dir():
                self.skipTest("descriptor does not retain its verified product/inputs roots")
            build.run([sys.executable, PREPARE_CASE, old, inputs, case])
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
