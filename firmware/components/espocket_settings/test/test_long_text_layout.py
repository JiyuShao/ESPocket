"""Guard bounded resources and exercise the actual device-name keyboard Owner."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

COMPONENT = Path(__file__).resolve().parents[1]
RES = COMPONENT / 'package/res'


def resource(path):
    return json.loads((RES / path).read_text())


def method(name):
    text = (COMPONENT / 'src/settings_app_product.cpp').read_text()
    start = text.index('void SettingsApp::' + name)
    end = text.index('{', start) + 1
    depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


class LongTextLayoutTest(unittest.TestCase):
    def test_full_width_device_name_wraps_above_following_content(self):
        page = resource('screens/my_device.json')['children'][0]
        self.assertTrue(page['commonProps']['scrollable'])
        row = next(n for n in page['children'] if n['id'] == 'summary_card')
        # Full-width, content-height column children make both spaced and unbroken
        # board/device identifiers wrap; no competing label/value grid column.
        self.assertEqual(row['layout']['flexFlow'], 'column')
        self.assertEqual(row['placement']['height'], 'wrap')
        self.assertEqual(row['events'], [
            {'type': 'clicked', 'action': 'settings.product.device_name.edit'}])
        self.assertEqual([n['id'] for n in row['children']], ['device_label', 'device_value'])
        for label in row['children']:
            self.assertEqual(label['placement']['width'], 'match')
            self.assertEqual(label['placement']['height'], 'wrap')
            self.assertFalse(label['commonProps']['clickable'])
            self.assertEqual(label['bindings']['labelProps.text'], 'labelProps.text')

    def test_header_stretches_to_its_grid_cell_instead_of_parent_width(self):
        bar = resource('screens/header.json')['children'][0]
        back, title, _ = bar['children']
        self.assertEqual(title['placement']['gridColumn'], 1)
        # LVGL's grid stretch resolves to the cell width. A centered width=match
        # label resolves to the whole bar width and crosses into the Back cell.
        self.assertEqual(title['placement']['alignSelf'], 'stretch')
        self.assertFalse(title['commonProps']['clickable'])
        self.assertEqual(back['placement']['gridColumn'], 0)
        self.assertEqual(back['events'], [{'type': 'clicked', 'action': 'settings.header.back'}])
        self.assertEqual(back['placement']['width'], '${constant.settings.layout.headerBackSize}')
        circular = resource('root.json')['variants'][-1]['assets'][0]['data']['settings']
        defaults = resource('constants/default.json')['data']['settings']['layout']
        layout = defaults | circular['layout']
        dp = lambda key: int(layout[key].removesuffix('dp'))
        self.assertGreaterEqual(dp('headerSideWidth'), dp('headerBackSize'))
        self.assertLessEqual(dp('headerY') + dp('headerHeight'), dp('pageY'))
        # Two 20sp Montserrat lines fit in the bounded 48dp inner row.
        self.assertEqual(circular['font']['title'], '20sp')
        self.assertGreaterEqual(dp('headerHeight') - 16, 48)

    def test_real_keyboard_cancel_save_failure_and_full_value(self):
        harness = r'''
#include <cassert>
#include <expected>
#include <functional>
#include <string>
#include <vector>
#define BROOKESIA_LOGW(...)
namespace system { namespace core {
constexpr int INVALID_KEYBOARD_REQUEST_ID = 0;
enum class MessageDialogIcon { Warning };
struct KeyboardResult { int request_id; bool confirmed; std::string text; };
struct KeyboardRequestOptions {
 std::string title, placeholder, initial_text; int max_length; bool password;
 std::string mode; std::vector<std::string> allowed_modes;
};
struct Service {
 KeyboardRequestOptions options; std::function<void(const KeyboardResult&)> callback;
 std::expected<int,std::string> show_keyboard(KeyboardRequestOptions o,
     std::function<void(const KeyboardResult&)> cb) { options=o; callback=cb; return 7; }
};
struct AppContext { Service service; Service& system_service() { return service; } };
}}
std::string localized_text(int, const char* text) { return text; }
struct SettingsApp {
 int current_locale_=0, device_name_keyboard_request_id_=0, refreshes=0, warnings=0;
 system::core::AppContext* context_=nullptr;
 struct { std::string device_name; } product_ui_state_;
 struct { std::function<std::expected<void,std::string>(std::string)> device_name_set; } product_bridge_;
 void handle_product_device_name_click(system::core::AppContext&);
 void handle_product_device_name_keyboard_result(const system::core::KeyboardResult&);
 bool refresh_product_state(system::core::AppContext&) { ++refreshes; return true; }
 void ensure_message_dialog(system::core::AppContext&,std::string,system::core::MessageDialogIcon,int) { ++warnings; }
};
'''
        harness += method('handle_product_device_name_click')
        harness += method('handle_product_device_name_keyboard_result')
        harness += r'''
int main() {
 SettingsApp app; system::core::AppContext ctx; app.context_=&ctx;
 const std::string original="esp32_s3_touch_amoled_1_75c";
 app.product_ui_state_.device_name=original;
 int saves=0; std::string persisted=original; bool fail=false;
 app.product_bridge_.device_name_set=[&](std::string value)->std::expected<void,std::string> {
   ++saves; if(fail) return std::unexpected("storage failure"); persisted=value; return {};
 };
 app.handle_product_device_name_click(ctx);
 assert(ctx.service.options.initial_text==original);
 ctx.service.callback({99,true,"stale"}); assert(saves==0);
 ctx.service.callback({7,false,"discarded draft"});
 assert(saves==0 && persisted==original && app.product_ui_state_.device_name==original);
 app.handle_product_device_name_click(ctx); fail=true;
 ctx.service.callback({7,true,"new name"});
 assert(persisted==original && app.product_ui_state_.device_name==original && app.warnings==1);
 app.handle_product_device_name_click(ctx); fail=false;
 const std::string full="Long device name with spaces 123";
 ctx.service.callback({7,true,full});
 assert(persisted==full && app.product_ui_state_.device_name==full && app.refreshes==1);
 ctx.service.callback({7,true,"late"}); assert(persisted==full);
}
'''
        # Avoid collision with the C library's global system() function.
        harness = harness.replace('namespace system', 'namespace test_system').replace('system::', 'test_system::')
        with tempfile.TemporaryDirectory(prefix='espocket-settings-name-') as directory:
            source, binary = Path(directory) / 'test.cpp', Path(directory) / 'test'
            source.write_text(harness)
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', str(source), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True)
