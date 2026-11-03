"""Freeze exact product slices and their original byte/line bounds; no body edits."""
import hashlib
import json
from pathlib import Path


def freeze(root, destination):
    root, destination = Path(root), Path(destination)
    records = []

    def take(path, start, end):
        raw = (root / path).read_text()
        first = raw.index(start)
        last = raw.index(end, first) if end else len(raw)
        value = raw[first:last]
        records.append({'source': path, 'source_sha256': hashlib.sha256(raw.encode()).hexdigest(),
                        'start_line': raw[:first].count('\n') + 1,
                        'end_line': raw[:last].count('\n') + 1,
                        'bytes': len(value.encode()), 'slice_sha256': hashlib.sha256(value.encode()).hexdigest(),
                        'start_anchor': start, 'end_anchor_exclusive': end})
        return value

    bridge_types = take('firmware/components/espocket_settings/include/brookesia/app_settings/settings_app.hpp',
                        'struct ProductBlePeer {', '/**\n * @brief Built-in settings')
    action = take('firmware/components/espocket_settings/src/settings_app.cpp',
                  'static constexpr const char *ACTION_PRODUCT_DEVELOPER =', '\n')
    subscription = take('firmware/components/espocket_settings/src/app/lifecycle.ipp',
                        '    subscriptions.push_back({\n        .action = ACTION_PRODUCT_DEVELOPER,',
                        '    for (const auto *action : {')
    handler = take('firmware/components/espocket_settings/src/settings_app_product.cpp',
                   'void SettingsApp::handle_product_developer_event(',
                   'std::expected<void, std::string> SettingsApp::show_product_prompt(')
    bridge = take('firmware/components/espocket_system/src/system_settings.cpp',
                  '    bridge.developer_mode_read =', '    bridge.factory_reset =')
    tick = take('firmware/components/espocket_system/src/system_power.cpp',
                'void System::tick_runtime_package_policy(', 'void System::poll_system_input()')
    poll = take('firmware/components/espocket_system/src/system_power.cpp',
                'void System::poll_system_input()', '    const bool hardware_press =')
    output = '''#pragma once
#include <algorithm>
#include <atomic>
#include <cinttypes>
#include <cstdio>
#include "espocket/developer_mode.hpp"
#include "brookesia/lib_utils/log.hpp"
#define ESP_LOGE(tag, format, ...) std::fprintf(stderr, format "\\n", __VA_ARGS__)
namespace esp_brookesia::app::settings {
'''+bridge_types+action+'''
// Exact selected subscription and full handler; the Settings layout/lifecycle
// outside this selected block is deliberately not represented as executed.
class SettingsApp {
public:
 ProductSettingsBridge product_bridge_;
 struct {bool developer_mode=true;} product_ui_state_;
 explicit SettingsApp(ProductSettingsBridge bridge):product_bridge_(std::move(bridge)){}
 std::vector<system::core::GuiActionHandlerSubscription> selected_subscriptions(){
 std::vector<system::core::GuiActionHandlerSubscription> subscriptions;
'''+subscription+''' return subscriptions;
 }
 void handle_product_developer_event(const gui::Event &event);
};
'''+handler+'''}
inline int64_t controlled_now_us=0;
inline int64_t esp_timer_get_time(){return controlled_now_us;}
namespace espocket {
// Extraction boundary object: exact developer bridge block, full policy tick,
// exact stopping guard/policy prefix of poll. The complete Core is inherited.
class System : public esp_brookesia::system::core::System {
public:
 std::shared_ptr<DeveloperMode> developer_mode_;
 std::atomic_bool stopping_=false;
 bool package_developer_was_enabled_=true;
 uint64_t package_policy_retry_at_ms_=0;
 uint32_t package_policy_retry_delay_ms_=1000;
 void tick_runtime_package_policy(bool developer_enabled,uint64_t now_ms);
 void poll_system_input();
 esp_brookesia::app::settings::ProductSettingsBridge selected_settings_bridge(){
 esp_brookesia::app::settings::ProductSettingsBridge bridge;
'''+bridge+''' return bridge;
 }
};
'''+tick+poll+'''// End exact poll prefix; hardware/power/navigation remainder not executed.
}
}
'''
    (destination / 'chain.hpp').write_text(output)
    (destination / 'extractions.json').write_text(json.dumps(records, indent=2)+'\n')
    product = destination / 'product'
    (product / 'include/espocket').mkdir(parents=True)
    for name in ('developer_mode.cpp', 'developer_mode_nvs.cpp'):
        (product / name).write_bytes((root / 'firmware/components/espocket_test_adapter/src' / name).read_bytes())
    (product / 'include/espocket/developer_mode.hpp').write_bytes(
        (root / 'firmware/components/espocket_test_adapter/include/espocket/developer_mode.hpp').read_bytes())
    return records
