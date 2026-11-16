"""Exercise production refresh scheduling across navigation, pause and late callbacks."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1] / 'src'


def function(text, name):
    start = text.index('std::expected<void, std::string> SettingsApp::' + name) if name != 'cancel_product_refresh_timer' else text.index('void SettingsApp::' + name)
    body = text.index('{', start)
    depth = 1
    end = body + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


class ProductRefreshTest(unittest.TestCase):
    def test_real_scheduling_and_stale_timer_gate(self):
        product = (SOURCE / 'settings_app_product.cpp').read_text()
        lifecycle = (SOURCE / 'app/lifecycle.ipp').read_text()
        # Keep the actual product timer dispatch; unrelated Wi-Fi timer cases are
        # outside this harness. A fallthrough must not trigger a product refresh.
        dispatch = function(lifecycle, 'on_timer')
        # The lifecycle now has an earlier Settings-preparation timer branch;
        # retain only the production-refresh branch for this focused harness.
        signature = dispatch[:dispatch.index('{') + 1]
        body = dispatch[dispatch.index('    if (name == PRODUCT_REFRESH_TIMER_NAME)'):]
        body = body[:body.index('    if (name == WIFI_SCAN_RETRY_TIMER_NAME)')]
        dispatch = signature + body + '    return {};\n}\n'
        harness = r'''
#include <cassert>
#include <expected>
#include <string>
#include <string_view>
#include <utility>
#include <vector>
#define BROOKESIA_LOGW(...)
#define BROOKESIA_LOG_TRACE_GUARD_WITH_THIS()
namespace esp_brookesia {
namespace system::core {
using TimerId = int;
constexpr TimerId INVALID_TIMER_ID = 0;
struct Timer {
    int next = 1, starts = 0; bool fail = false;
    std::vector<int> stopped;
    std::expected<int, std::string> start_periodic(std::string_view, int ms) {
        assert(ms == 1000); ++starts;
        if (fail) return std::unexpected("injected timer failure");
        return next++;
    }
    bool stop(int id) { stopped.push_back(id); return true; }
};
struct AppContext { Timer timers; Timer &timer() { return timers; } };
}
constexpr std::string_view PAGE_POWER = "power", PAGE_BLE = "ble";
constexpr std::string_view PRODUCT_REFRESH_TIMER_NAME = "settings.product.refresh";
struct SettingsApp {
    bool product_refresh_active_ = true;
    int product_refresh_timer_id_ = 0, refreshes = 0, pairing_cancels = 0;
    std::string_view current_page_ = "home";
    void cancel_product_refresh_timer(system::core::AppContext &);
    void cancel_product_ble_pairing() { ++pairing_cancels; }
    void cancel_product_ble_confirmation(system::core::AppContext &) {}
    std::expected<void, std::string> update_product_refresh_timer(system::core::AppContext &);
    std::expected<void, std::string> on_pause(system::core::AppContext &);
    std::expected<void, std::string> on_resume(system::core::AppContext &);
    std::expected<void, std::string> on_timer(system::core::AppContext &, int, std::string_view);
    std::expected<void, std::string> refresh_product_state(system::core::AppContext &) { ++refreshes; return {}; }
};
'''
        harness += '\n'.join(function(product, name) for name in (
            'cancel_product_refresh_timer', 'update_product_refresh_timer', 'on_pause', 'on_resume'))
        harness += dispatch
        harness += r'''
}
int main() {
    esp_brookesia::SettingsApp app; esp_brookesia::system::core::AppContext context;
    using namespace esp_brookesia;
    assert(app.update_product_refresh_timer(context));
    assert(context.timers.starts == 0);
    app.current_page_ = PAGE_BLE;
    assert(app.update_product_refresh_timer(context));
    int old = app.product_refresh_timer_id_;
    assert(old && app.update_product_refresh_timer(context));
    assert(context.timers.starts == 1);
    assert(app.on_timer(context, old, PRODUCT_REFRESH_TIMER_NAME));
    assert(app.refreshes == 1);
    assert(app.on_pause(context));
    assert(app.pairing_cancels == 1);
    assert(app.product_refresh_timer_id_ == 0 && context.timers.stopped.back() == old);
    assert(app.on_timer(context, old, PRODUCT_REFRESH_TIMER_NAME));
    assert(app.refreshes == 1);
    assert(app.on_resume(context));
    int fresh = app.product_refresh_timer_id_;
    assert(fresh && fresh != old && app.refreshes == 2);
    app.on_timer(context, old, PRODUCT_REFRESH_TIMER_NAME);
    assert(app.refreshes == 2);
    app.on_timer(context, fresh, PRODUCT_REFRESH_TIMER_NAME);
    assert(app.refreshes == 3);
    app.current_page_ = "home";
    assert(app.update_product_refresh_timer(context));
    assert(!app.product_refresh_timer_id_);
    app.on_timer(context, fresh, PRODUCT_REFRESH_TIMER_NAME);
    assert(app.refreshes == 3);
    context.timers.fail = true; app.current_page_ = PAGE_POWER;
    assert(!app.update_product_refresh_timer(context));
    assert(!app.product_refresh_timer_id_);
    context.timers.fail = false;
    assert(app.update_product_refresh_timer(context));
    app.cancel_product_refresh_timer(context);
    app.cancel_product_refresh_timer(context);
}
'''
        with tempfile.TemporaryDirectory(prefix='espocket-settings-refresh-') as directory:
            source, binary = Path(directory) / 'test.cpp', Path(directory) / 'test'
            source.write_text(harness)
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', str(source), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True)
