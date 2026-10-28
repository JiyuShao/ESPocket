"""Locked Settings resource compatibility and production adapter behavior."""

import json
import hashlib
from pathlib import Path
import re
import os
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[4]
COMPONENT = ROOT / "firmware/components/espocket_system"
SETTINGS = Path(os.environ.get(
    "ESPOCKET_SETTINGS_COMPONENT_DIR",
    str(ROOT / "firmware/components/espocket_settings" if
        (ROOT / "firmware/components/espocket_settings").is_dir() else
        ROOT / "firmware/managed_components/espressif__brookesia_app_settings")
))


class SettingsCompatibility(unittest.TestCase):
    def test_locked_resources_match_adapter(self):
        product_owned = SETTINGS.resolve() == (ROOT / "firmware/components/espocket_settings").resolve()
        lock = (ROOT / "firmware/dependencies.lock").read_text()
        main = (ROOT / "firmware/main/idf_component.yml").read_text()
        if product_owned:
            self.assertNotIn("brookesia_app_settings:", main)
        else:
            section = lock.split("  espressif/brookesia_app_settings:\n", 1)[1].split("\n  espressif/", 1)[0]
            self.assertRegex(section, r"(?m)^    version: 0\.8\.3$")
        if not product_owned and "type: local" in section:
            # A maintained override must match both the selected path and the full approved output.
            block = re.search(r"(?ms)^  espressif/brookesia_app_settings:\n(.*?)(?=^  \S|\Z)", main)
            self.assertIsNotNone(block)
            self.assertRegex(block[1], r'(?m)^    version: "0\.8\.3"$')
            override = re.search(r'(?m)^    override_path: "([^"\n]+)"$', block[1])
            self.assertIsNotNone(override)
            self.assertEqual((ROOT / "firmware/main" / override[1]).resolve(), SETTINGS.resolve())
            source_path = re.search(r"(?m)^      path: (.+)$", section)
            self.assertIsNotNone(source_path)
            self.assertEqual((ROOT / "firmware" / source_path[1]).resolve(), SETTINGS.resolve())
            manifest = json.loads((ROOT / "firmware/patches/espressif__brookesia_app_settings/0.8.3/manifest.json").read_text())
            self.assertEqual(manifest["upstream_version"], "0.8.3")
            self.assertEqual(manifest["registry_component_hash"], "46dd5de734a74672203240420fd52967b3f61f9882b600813d24b1fccd3204a5")
            actual = {p.relative_to(SETTINGS).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in SETTINGS.rglob("*") if p.is_file()}
            self.assertFalse(any(p.is_symlink() for p in SETTINGS.rglob("*")))
            self.assertEqual(actual, manifest["patched_files"], "unapproved Settings source override")
        elif not product_owned:
            self.assertIn("component_hash: 46dd5de734a74672203240420fd52967b3f61f9882b600813d24b1fccd3204a5", section)
            self.assertRegex(main, r'brookesia_app_settings: "0\.8\.3"')
        flow = json.loads((SETTINGS / "package/res/flows/content.json").read_text())
        source = (COMPONENT / "src/settings_navigation_adapter.cpp").read_text()
        mappings = dict(re.findall(r'\{"([a-z_]+)", "(settings\.[a-z_]+)"\}', source))
        self.assertEqual(set(mappings), set(flow["screens"]))
        self.assertEqual(flow["id"], "settings_content")
        self.assertEqual(mappings[flow["initial"]], "settings.root")
        self.assertEqual(len(set(mappings.values())), len(mappings))
        header = json.loads((SETTINGS / "package/res/screens/header.json").read_text())
        self.assertIn("settings.header.back", json.dumps(header))
        # Every declared child has an official route back; this is a prerequisite,
        # not proof that upstream business side effects are correct on hardware.
        routes = {(t["action"], t["to"]) for t in flow["transitions"]}
        required = {
            ("settings.open.home", "settings_home"),
            ("settings.back.device", "settings_home"),
            ("settings.back.wifi", "settings_home"),
            ("settings.back.wifi_connect", "wifi"),
            ("settings.back.sound", "settings_home"),
            ("settings.back.display", "settings_home"),
            ("settings.back.language", "more"),
            ("settings.back.time_zone", "more"),
            ("settings.back.debug", "developer"),
        }
        self.assertTrue(required <= routes)

    def test_approved_local_override_rejects_unexpected_source(self):
        if SETTINGS.resolve() == (ROOT / "firmware/components/espocket_settings").resolve():
            self.skipTest("product-owned Settings component does not use the registry override flow")
        import shutil
        import sys
        sys.path.insert(0, str(ROOT / "scripts/firmware"))
        from prepare_patched_component import prepare
        with tempfile.TemporaryDirectory(prefix="espocket-settings-identity-") as directory:
            checkout = Path(directory) / "checkout"
            firmware = checkout / "firmware"
            test_dir = firmware / "components/espocket_system/test"
            test_dir.mkdir(parents=True)
            shutil.copyfile(Path(__file__), test_dir / "test_settings_adapter.py")
            (test_dir.parent / "src").mkdir()
            shutil.copyfile(COMPONENT / "src/settings_navigation_adapter.cpp", test_dir.parent / "src/settings_navigation_adapter.cpp")
            manifest = ROOT / "firmware/patches/espressif__brookesia_app_settings/0.8.3/manifest.json"
            patch_dir = firmware / "patches/espressif__brookesia_app_settings/0.8.3"
            patch_dir.mkdir(parents=True)
            shutil.copyfile(manifest, patch_dir / "manifest.json")
            selected = prepare(SETTINGS, manifest, checkout / "selected-settings")
            (firmware / "main").mkdir()
            (firmware / "main/idf_component.yml").write_text(
                'dependencies:\n  espressif/brookesia_app_settings:\n    version: "0.8.3"\n    override_path: "../../selected-settings"\n')
            (firmware / "dependencies.lock").write_text(
                'dependencies:\n  espressif/brookesia_app_settings:\n    source:\n      type: local\n      path: ../selected-settings\n    version: 0.8.3\n')
            env = {**os.environ, "ESPOCKET_SETTINGS_COMPONENT_DIR": str(selected)}
            command = [sys.executable, str(test_dir / "test_settings_adapter.py"), "SettingsCompatibility.test_locked_resources_match_adapter"]
            accepted = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertEqual(accepted.returncode, 0, accepted.stderr)
            (selected / "package/res/root.json").write_text("unexpected replacement\n")
            rejected = subprocess.run(command, env=env, capture_output=True, text=True)
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn("unapproved Settings source override", rejected.stderr)

    def test_production_adapter_delegates_and_reads_live_page(self):
        with tempfile.TemporaryDirectory(prefix="espocket-settings-test-") as directory:
            temp = Path(directory)
            (temp / "brookesia").mkdir()
            (temp / "brookesia/system_core.hpp").write_text(STUB)
            (temp / "esp_log.h").write_text('#pragma once\n#define ESP_LOGW(...) ((void)0)\n')
            (temp / "test.cpp").write_text(TEST)
            binary = temp / "test"
            subprocess.run([
                os.environ.get("CXX", "clang++"), "-std=c++23", "-pthread", "-I", str(temp),
                "-I", str(COMPONENT / "include"), "-I",
                str(ROOT / "firmware/components/espocket_navigation/include"),
                str(COMPONENT / "src/settings_navigation_adapter.cpp"),
                str(temp / "test.cpp"), "-o", str(binary),
            ], check=True, capture_output=True, text=True)
            subprocess.run([str(binary)], check=True)


STUB = r'''
#pragma once
#include <expected>
#include <optional>
#include <string>
#include <string_view>
#include <cstdint>
namespace esp_brookesia::system::core {
using TimerId = uint32_t;
struct AppManifest { std::string id; };
struct AppGuiDescriptor { int marker = 0; };
struct AppGuiRuntime {
    std::optional<std::string> screen = "settings_home";
    std::optional<std::string> get_screen_flow_state(std::string_view flow) {
        return flow == "settings_content" ? screen : std::nullopt;
    }
};
struct AppContext {
    AppGuiRuntime runtime;
    AppGuiRuntime &gui() { return runtime; }
};
class IApp {
public:
    virtual ~IApp() = default;
    virtual AppManifest get_manifest() const = 0;
    virtual AppGuiDescriptor get_gui_descriptor() const { return {}; }
    virtual std::expected<void, std::string> on_install(AppContext &) { return {}; }
    virtual void on_uninstall(AppContext &) {}
    virtual std::expected<void, std::string> on_start(AppContext &) { return {}; }
    virtual std::expected<void, std::string> on_pause(AppContext &) { return {}; }
    virtual std::expected<void, std::string> on_resume(AppContext &) { return {}; }
    virtual std::expected<void, std::string> on_stop(AppContext &) { return {}; }
    virtual std::expected<void, std::string> on_action(AppContext &, std::string_view) { return {}; }
    virtual std::expected<void, std::string> on_timer(AppContext &, TimerId, std::string_view) { return {}; }
};
}
'''

TEST = r'''
#include <cassert>
#include "espocket/settings_navigation_adapter.hpp"
using namespace esp_brookesia::system::core;
struct FakeSettings : IApp {
    int installed = 0, uninstalled = 0, started = 0, stopped = 0;
    int paused = 0, resumed = 0, backs = 0, actions = 0, timers = 0;
    bool fail_start=false, fail_pause=false, fail_resume=false;
    AppManifest get_manifest() const override { return {"brookesia.general.settings"}; }
    AppGuiDescriptor get_gui_descriptor() const override { return {42}; }
    std::expected<void, std::string> on_install(AppContext &) override { ++installed; return {}; }
    void on_uninstall(AppContext &) override { ++uninstalled; }
    std::expected<void, std::string> on_start(AppContext &c) override {
        ++started; if(fail_start)return std::unexpected("start_error"); c.runtime.screen = "settings_home"; return {};
    }
    std::expected<void, std::string> on_pause(AppContext &) override { ++paused; return fail_pause ? std::expected<void,std::string>(std::unexpected("pause_error")) : std::expected<void,std::string>{}; }
    std::expected<void, std::string> on_resume(AppContext &) override { ++resumed; return fail_resume ? std::expected<void,std::string>(std::unexpected("resume_error")) : std::expected<void,std::string>{}; }
    std::expected<void, std::string> on_stop(AppContext &) override { ++stopped; return {}; }
    std::expected<void, std::string> on_action(AppContext &c, std::string_view a) override {
        ++actions;
        if (a == "settings.header.back") {
            ++backs;
            c.runtime.screen = *c.runtime.screen == "wifi_connect" ? "wifi" : "settings_home";
        } else if (a == "open_wifi") { c.runtime.screen = "wifi"; }
        else if (a == "fail") { return std::unexpected("upstream_error"); }
        return {};
    }
    std::expected<void, std::string> on_timer(AppContext &, TimerId id, std::string_view name) override {
        assert(id == 7 && name == "upstream_timer"); ++timers; return {};
    }
};
int main() {
    auto app = std::make_shared<FakeSettings>();
    espocket::SettingsNavigationAdapter adapter(app);
    AppContext context;
    assert(adapter.get_manifest().id == app->get_manifest().id);
    assert(adapter.get_gui_descriptor().marker == 42);
    assert(!adapter.snapshot() && !adapter.edge_back_enabled());
    assert(adapter.on_install(context) && app->installed == 1);
    assert(adapter.on_start(context));
    assert(adapter.snapshot()->page_id == "settings.root");
    assert(!adapter.request_back() && app->backs == 0);
    assert(adapter.on_action(context, "open_wifi"));
    assert(adapter.snapshot()->can_back && adapter.edge_back_enabled());
    context.runtime.screen = "wifi_connect";
    assert(adapter.snapshot()->page_id == "settings.wifi_connect");
    assert(adapter.request_back() && adapter.snapshot()->page_id == "settings.wifi");
    assert(adapter.on_action(context, "settings.header.back"));
    assert(adapter.snapshot()->page_id == "settings.root" && !adapter.edge_back_enabled());
    assert(app->backs == 2);
    context.runtime.screen = "unknown_new_screen";
    assert(!adapter.snapshot() && !adapter.request_back() && app->backs == 2);
    assert(!adapter.edge_back_enabled());
    context.runtime.screen.reset();
    assert(!adapter.snapshot() && !adapter.request_back());
    context.runtime.screen = "display";
    assert(adapter.on_timer(context, 7, "upstream_timer") && app->timers == 1);
    assert(adapter.edge_back_enabled());
    assert(adapter.on_pause(context) && app->paused == 1);
    auto paused_page=adapter.snapshot();
    assert(paused_page && paused_page->page_id == "settings.display" && paused_page->can_back);
    assert(!adapter.edge_back_enabled());
    const auto actions_before_pause=app->actions;
    assert(!adapter.open_page("settings.wifi") && !adapter.request_back());
    assert(app->actions == actions_before_pause);
    // The actual live Owner remains the source while covered; never a cached page.
    context.runtime.screen="language";
    adapter.refresh();
    assert(adapter.snapshot()->page_id=="settings.language" && !adapter.edge_back_enabled());
    context.runtime.screen="unknown_while_paused";
    assert(!adapter.snapshot());
    context.runtime.screen.reset();assert(!adapter.snapshot());
    context.runtime.screen="language";
    app->fail_resume=true;
    assert(!adapter.on_resume(context));
    assert(adapter.snapshot()->page_id=="settings.language" && !adapter.edge_back_enabled());
    assert(!adapter.open_page("settings.wifi") && !adapter.request_back());
    assert(app->actions == actions_before_pause);
    app->fail_resume=false;
    assert(adapter.on_resume(context) && app->resumed == 2);
    assert(adapter.snapshot()->page_id == "settings.language" && adapter.edge_back_enabled());
    // Core revokes work before pause callback; callback failure must not reenable it.
    app->fail_pause=true;
    assert(!adapter.on_pause(context));
    assert(adapter.snapshot()->page_id=="settings.language" && !adapter.edge_back_enabled());
    assert(!adapter.open_page("settings.wifi") && !adapter.request_back());
    assert(app->actions == actions_before_pause);
    app->fail_pause=false;assert(adapter.on_resume(context));
    auto failure = adapter.on_action(context, "fail");
    assert(!failure && failure.error() == "upstream_error");
    assert(adapter.on_stop(context) && app->stopped == 1);
    assert(!adapter.snapshot() && !adapter.request_back());
    assert(adapter.on_start(context) && adapter.snapshot()->page_id == "settings.root");
    assert(adapter.on_stop(context));
    auto ephemeral=std::make_unique<AppContext>();
    assert(adapter.on_start(*ephemeral));
    ephemeral->runtime.screen="wifi_connect";
    assert(adapter.on_pause(*ephemeral));
    assert(adapter.snapshot()->page_id=="settings.wifi_connect");
    assert(adapter.on_stop(*ephemeral));ephemeral.reset();
    assert(!adapter.snapshot() && !adapter.edge_back_enabled());
    // A fresh Running Instance reads its own flow, with no old pointer or projection.
    auto fresh=std::make_unique<AppContext>();
    assert(adapter.on_start(*fresh) && adapter.snapshot()->page_id=="settings.root");
    adapter.on_uninstall(*fresh);fresh.reset();
    assert(app->uninstalled == 1 && !adapter.snapshot());
    app->fail_start=true;
    assert(!adapter.on_start(context) && !adapter.snapshot());
}
'''

if __name__ == "__main__":
    unittest.main()
