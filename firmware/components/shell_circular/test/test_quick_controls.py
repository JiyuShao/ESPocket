"""Exercise real Quick Settings Owner methods with observable service failures."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

OWNER = Path(__file__).resolve().parents[1]


class QuickControlsTest(unittest.TestCase):
    def test_service_lifetime_truthful_mute_and_coalesced_brightness(self):
        source = (OWNER / 'src/shell_quick_settings.cpp').read_text()
        source = '\n'.join(line for line in source.splitlines() if not line.startswith('#include'))
        harness = r'''
#define LV_SYMBOL_MUTE "muted"
#define LV_SYMBOL_VOLUME_MAX "speaker"
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cstdio>
#include <expected>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <optional>
#include <string>
#include <string_view>
#include <vector>
int binds=0,releases=0,read_count=0,writes=0,brightness_writes=0;
bool muted=false,fail_get=false,fail_set=false,fail_bind=false;
std::function<void()> mute_event;
namespace esp_brookesia {
namespace gui {struct BindingValueUpdate{std::string absolute_path,key,value;};}
namespace service {
using EventItemMap=std::map<std::string,int>;
struct ServiceBinding {bool valid=false;bool is_valid()const{return valid;}void release(){if(valid)++releases;valid=false;}};
struct EventRegistry {struct SignalConnection{bool valid=false;void disconnect(){valid=false;mute_event={};}};};
struct ServiceManager {static ServiceManager& get_instance(){static ServiceManager m;return m;}ServiceBinding bind(const char*){++binds;return {!fail_bind};}};
namespace helper {
struct Timeout{Timeout(int){}};
struct AudioPlayback {
 enum class FunctionId{GetMute,SetMute};enum class EventId{MuteChanged};
 static bool is_available(){return true;}
 static EventRegistry::SignalConnection subscribe_event(EventId,auto cb){mute_event=[cb]{cb("",{});};return {true};}
 template<class T>static std::expected<T,std::string> call_function_sync(FunctionId,Timeout){++read_count;if(fail_get)return std::unexpected("read failed");return muted;}
 static std::expected<void,std::string> call_function_sync(FunctionId,bool value,Timeout){++writes;if(fail_set)return std::unexpected("write failed");muted=value;if(mute_event)mute_event();return {};}
};
}}}
namespace espocket {
constexpr auto QUICK_BRIGHTNESS_PATH="/quick_settings/brightness_action/brightness";
struct Gui {std::map<std::string,std::string> bindings;std::expected<void,std::string> set_binding_values(const std::vector<esp_brookesia::gui::BindingValueUpdate>& updates){for(auto& u:updates)bindings[u.absolute_path+":"+u.key]=u.value;return {};}};
struct Context {Gui g;Gui& gui(){return g;}};
class CircularShell {
public:
 struct CallbackState{std::mutex mutex;CircularShell* owner=nullptr;};
 Context context;Context* context_=&context;
 std::shared_ptr<CallbackState> callback_state_=std::make_shared<CallbackState>();
 esp_brookesia::service::ServiceBinding quick_audio_binding_;
 esp_brookesia::service::EventRegistry::SignalConnection quick_mute_connection_;
 std::atomic_int quick_brightness_intent_{-1};std::atomic_bool quick_status_dirty_{false};
 bool open=false;unsigned status_refreshes=0;std::map<std::string,std::string> texts;
 struct {std::function<bool()> display_on=[] {return true;};std::function<std::expected<double,std::string>(double)> brightness_set=[](double v){++brightness_writes;return v;};} host_;
 CircularShell(){callback_state_->owner=this;}
 bool quick_settings_open()const{return open;}
 uint32_t theme_color(std::string_view name)const{return name=="primary.fill"?0xffffff:0x111111;}
 void set_status_text(std::string_view path,std::string text){texts[std::string(path)]=text;}
 void refresh_status(){++status_refreshes;refresh_wifi();refresh_quick_controls();}
 void refresh_wifi(){}void refresh_brightness(){}void report_user_activity(){}
 void refresh_quick_controls();void close_quick_controls();void dispatch_quick_brightness();
 std::expected<void,std::string> toggle_mute();
 void set_quick_toggle(std::string_view,std::optional<bool>,std::string_view);
};
}
'''
        main = r'''
int main(){
 using namespace espocket;CircularShell s;
 s.refresh_quick_controls();assert(binds==0 && read_count==0);
 s.open=true;s.refresh_quick_controls();s.refresh_quick_controls();assert(binds==1);
 assert(s.texts["/quick_settings/mute_action/label"]=="Off");
 assert(s.toggle_mute() && muted);
 assert(s.texts["/quick_settings/mute_action/glyph"]=="muted");
 assert(s.texts["/quick_settings/mute_action/label"]=="On");
 fail_set=true;assert(!s.toggle_mute() && muted);
 assert(s.texts["/quick_settings/mute_action/label"]=="On");
 fail_get=true;int old_writes=writes;assert(!s.toggle_mute() && writes==old_writes);
 assert(s.texts["/quick_settings/mute_action/label"]=="Unavailable");
 s.quick_brightness_intent_=20;s.quick_brightness_intent_=80;
 s.dispatch_quick_brightness();assert(brightness_writes==1);
 s.dispatch_quick_brightness();assert(brightness_writes==1);
 s.quick_brightness_intent_=30;s.open=false;s.dispatch_quick_brightness();assert(brightness_writes==1);
 s.open=true;s.host_.display_on=[]{return false;};s.quick_brightness_intent_=50;
 s.dispatch_quick_brightness();assert(brightness_writes==1);
 s.quick_brightness_intent_=50;s.close_quick_controls();s.close_quick_controls();
 assert(releases==1 && !mute_event && s.quick_brightness_intent_==-1);
 fail_bind=true;s.refresh_quick_controls();assert(!s.toggle_mute());
 // Status notifications must drain on Watch Face too, with the panel closed.
 s.open=false;s.quick_status_dirty_=true;auto refreshes=s.status_refreshes;
 s.dispatch_quick_brightness();assert(s.status_refreshes==refreshes+1 && !s.quick_status_dirty_);
 s.dispatch_quick_brightness();assert(s.status_refreshes==refreshes+1);
}
'''
        with tempfile.TemporaryDirectory(prefix='espocket-quick-controls-') as directory:
            cpp = Path(directory) / 'test.cpp'
            binary = Path(directory) / 'test'
            cpp.write_text(harness + source + main)
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', str(cpp), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=10)


if __name__ == '__main__':
    unittest.main()
