"""Compile actual Settings BLE methods; double only GUI and the System bridge."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1] / 'src/settings_app_product.cpp'


def method(name):
    text = SOURCE.read_text()
    start = text.index('SettingsApp::' + name + '(')
    start = text.rfind('\n', 0, start) + 1
    body = text.index('{', start)
    end, depth = body + 1, 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


class BleControlsTest(unittest.TestCase):
    def test_status_pair_retry_select_bound_confirmation_failure_and_pause(self):
        harness = r'''
#include <cassert>
#define BROOKESIA_LOGW(...) ((void)0)
#include <expected>
#include <string>
#include <string_view>
#include <vector>
#include <map>
#include <functional>
#include <utility>
namespace probe {
namespace gui {struct BindingValueUpdate {std::string path,key,value;};}
namespace system::core {
enum class MessageDialogCloseReason {Button,Closed};
enum class MessageDialogIcon {Warning,Question};
enum class MessageDialogButtonRole {Accept,Reject};
struct MessageDialogButton {std::string text;MessageDialogButtonRole role;};
struct MessageDialogResult {MessageDialogCloseReason reason=MessageDialogCloseReason::Closed;int button_index=-1;};
constexpr int INVALID_MESSAGE_DIALOG_REQUEST_ID=0;
struct AppContext {
 std::map<std::string,std::string> values;
 AppContext &gui(){return *this;}
 std::expected<void,std::string> set_binding_values(const std::vector<gui::BindingValueUpdate> &v){for(auto &x:v)values[x.path]=x.value;return {};}
};
}
constexpr const char *ACTION_PRODUCT_BLE_PAIR="pair",*ACTION_PRODUCT_BLE_DISCONNECT="disconnect",*ACTION_PRODUCT_BLE_FORGET="forget",*ACTION_PRODUCT_BLE_SELECT="select";
struct Peer {std::string identity;bool connected=false;};
struct BleState {bool available=false,advertising=false,connected=false;std::string phase,selected_peer;std::vector<Peer> peers;};
struct Bridge {
 std::function<std::expected<BleState,std::string>()> ble_state_read;
 std::function<std::expected<void,std::string>()> ble_pair,ble_disconnect,ble_pairing_cancel;
 std::function<std::expected<void,std::string>(std::string)> ble_select_peer,ble_forget_peer;
};
struct SettingsApp {
 struct Impl {enum class ProductPromptKind{None,BleForget};};
 struct {BleState ble;} product_ui_state_;
 Bridge product_bridge_;int current_locale_=0,message_dialog_request_id_=0,warnings=0,dialogs=0;
 std::string pending_ble_forget_peer_,dialog_text;
 Impl::ProductPromptKind product_prompt_kind_=Impl::ProductPromptKind::None;
 std::string localized_text(int,std::string_view v){return std::string(v);}
 void ensure_message_dialog(system::core::AppContext&,std::string text,system::core::MessageDialogIcon icon,int,std::vector<system::core::MessageDialogButton>={}){++dialogs;warnings+=icon==system::core::MessageDialogIcon::Warning;dialog_text=text;message_dialog_request_id_=dialogs;}
 void hide_message_dialog_if_visible(system::core::AppContext&){message_dialog_request_id_=0;}
 std::expected<void,std::string> refresh_product_ble_state(system::core::AppContext&);
 void handle_product_ble_action(system::core::AppContext&,std::string_view);
 bool product_refresh_active_=true;
 void cancel_product_refresh_timer(system::core::AppContext&){}
 std::expected<void,std::string> on_pause(system::core::AppContext&);
 void cancel_product_ble_pairing();
 void cancel_product_ble_confirmation(system::core::AppContext&);
 void handle_product_ble_forget_result(system::core::AppContext&,const system::core::MessageDialogResult&);
};
'''
        harness += '\n'.join(method(n) for n in (
            'refresh_product_ble_state', 'cancel_product_ble_pairing', 'on_pause', 'cancel_product_ble_confirmation',
            'handle_product_ble_forget_result', 'handle_product_ble_action'))
        harness += r'''
}
int main(){using namespace probe;SettingsApp app;system::core::AppContext context;
 BleState owner{true,true,false,"Pairing","A",{{"A",false},{"B",false}}};
 int pairs=0,disconnects=0,forgets=0,cancellations=0;bool fail=true;std::string selected,forgotten;
 app.product_bridge_.ble_pairing_cancel=[&]()->std::expected<void,std::string>{++cancellations;return {};};
 app.product_bridge_.ble_state_read=[&]()->std::expected<BleState,std::string>{return owner;};
 app.product_bridge_.ble_pair=[&]()->std::expected<void,std::string>{++pairs;if(fail)return std::unexpected("owner_pair_failed");return {};};
 app.product_bridge_.ble_disconnect=[&]()->std::expected<void,std::string>{++disconnects;return {};};
 app.product_bridge_.ble_select_peer=[&](std::string peer)->std::expected<void,std::string>{selected=peer;owner.selected_peer=peer;return {};};
 app.product_bridge_.ble_forget_peer=[&](std::string peer)->std::expected<void,std::string>{++forgets;forgotten=peer;if(fail)return std::unexpected("owner_forget_failed");return {};};
 assert(app.refresh_product_ble_state(context));assert(context.values["/ble/page/status_card/state/value"]=="Pairing");
 assert(context.values["/ble/page/paired_card/peers/value"]=="A, B");
 app.handle_product_ble_action(context,"pair");assert(pairs==1&&app.warnings==1);
 fail=false;app.handle_product_ble_action(context,"pair");assert(pairs==2);
 app.handle_product_ble_action(context,"select");assert(selected=="B");
 app.handle_product_ble_action(context,"forget");assert(forgets==0&&app.pending_ble_forget_peer_=="B");
 assert(app.dialog_text.find("B")!=std::string::npos);
 // Cancel makes no Owner call.
 app.handle_product_ble_forget_result(context,{system::core::MessageDialogCloseReason::Button,1});assert(forgets==0);
 app.handle_product_ble_action(context,"forget");owner.selected_peer="A";app.product_ui_state_.ble.selected_peer="A";
 app.handle_product_ble_forget_result(context,{system::core::MessageDialogCloseReason::Button,0});assert(forgets==1&&forgotten=="B");
 fail=true;app.handle_product_ble_action(context,"forget");app.handle_product_ble_forget_result(context,{system::core::MessageDialogCloseReason::Button,0});assert(app.warnings==2&&forgets==2);
 app.handle_product_ble_action(context,"forget");app.cancel_product_ble_confirmation(context);
 assert(app.pending_ble_forget_peer_.empty()&&app.product_prompt_kind_==SettingsApp::Impl::ProductPromptKind::None);
 app.handle_product_ble_forget_result(context,{system::core::MessageDialogCloseReason::Button,0});assert(forgets==2&&disconnects==0);
 app.handle_product_ble_action(context,"disconnect");assert(disconnects==1);
 assert(app.on_pause(context));assert(cancellations==1&&!app.product_refresh_active_&&disconnects==1);
 owner.phase="Failed: io";assert(app.refresh_product_ble_state(context));assert(context.values["/ble/page/status_card/state/value"]=="Failed: io");
 app.product_bridge_.ble_state_read=[]()->std::expected<BleState,std::string>{return std::unexpected("owner_unavailable");};
 assert(app.refresh_product_ble_state(context));assert(context.values["/ble/page/status_card/state/value"]=="owner_unavailable");
}
'''
        # Avoid the tokenization of >= in a default template argument in the small fake.
        harness = harness.replace('MessageDialogButton>={}', 'MessageDialogButton> = {}')
        with tempfile.TemporaryDirectory(prefix='settings-ble-controls-') as directory:
            d = Path(directory)
            (d / 'test.cpp').write_text(harness)
            subprocess.run([os.environ.get('CXX','clang++'), '-std=c++23', str(d/'test.cpp'), '-o', str(d/'test')], check=True)
            subprocess.run([str(d/'test')], check=True)


if __name__ == '__main__':
    unittest.main()
