"""Compile every production System capability branch with doubled hardware ports.

The method body is copied verbatim; request parsing, result projection and
Brightness remain production code. This is not cloud or physical audio evidence.
"""
import os
import signal
from pathlib import Path
import subprocess
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[4]
FAKES=r'''
#include "assistant_runtime.hpp"
#include "espocket/foreground_restoration.hpp"
#include "espocket/watch_face_preference.hpp"
#include "espocket/card_configuration_store.hpp"
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cmath>
#include <map>
#include <thread>
namespace fake {
inline auto core=std::this_thread::get_id();inline bool available=true,muted=true,display=true,arrived=false,fail_io=false;
inline double volume=30;inline std::string timezone="UTC0";inline int writes=0,launches=0,homes=0,backs=0;
inline std::map<std::string,int>bindings;
inline void io(){assert(std::this_thread::get_id()!=core);}
}
namespace esp_brookesia::service {
struct ServiceBinding{std::string name;ServiceBinding(std::string value):name(std::move(value)){++fake::bindings[name];}~ServiceBinding(){--fake::bindings[name];}bool is_valid()const{return fake::available;}};
struct ServiceManager{static ServiceManager &get_instance(){static ServiceManager value;return value;}ServiceBinding bind(const char *name){fake::io();return ServiceBinding{name};}};
}
struct AppDescription{const char *version="fixture";};inline const AppDescription *esp_app_get_description(){static AppDescription value;return &value;}
#define ESP_LOGW(...)
inline int64_t esp_timer_get_time(){return 100'000;}
namespace esp_brookesia::service::helper {
struct Timeout {explicit Timeout(int){}};
struct AudioPlayback {
 static std::string_view get_name(){return "AudioPlayback";}
 enum class FunctionId{Stop,SetVolume,SetMute,GetVolume,GetMute};
 static bool is_available(){return fake::available;}
 template<class T=void,class... A>static std::expected<T,std::string>call_function_sync(FunctionId id,A...args){
  fake::io();assert(fake::bindings["AudioPlayback"]>0);if(fake::fail_io)return std::unexpected("timeout");
  if constexpr(std::is_void_v<T>){++fake::writes;auto tuple=std::tuple(args...);if constexpr(sizeof...(A)==2){if(id==FunctionId::SetVolume)fake::volume=std::get<0>(tuple);if(id==FunctionId::SetMute)fake::muted=std::get<0>(tuple);}return {};}
  else if constexpr(std::is_same_v<T,bool>)return fake::muted;
  else return fake::volume;
 }
};
struct Device {
 static std::string_view get_name(){return "Device";}
 enum class FunctionId{GetPowerBatteryState,GetNetworkConnectivityInfo};
 struct PowerBatteryState{bool is_present=true;std::optional<uint8_t>percentage=80;bool is_low=false,is_critical=false;};
 struct NetworkConnectivityInfo{bool network_ready=true,internet_ready=false;};using NetworkConnectivityInfos=std::vector<NetworkConnectivityInfo>;
 template<class T>static std::expected<T,std::string>call_function_sync(FunctionId,Timeout){fake::io();assert(fake::bindings["Device"]>0);return T{};}
};
struct SNTP {
 static std::string_view get_name(){return "SNTP";}
 enum class FunctionId{SetTimezone,GetTimezone};static bool is_available(){return fake::available;}
 template<class T=void,class... A>static std::expected<T,std::string>call_function_sync(FunctionId,A...args){
  fake::io();assert(fake::bindings["SNTP"]>0);if(fake::fail_io)return std::unexpected("timeout");
  if constexpr(std::is_void_v<T>){fake::timezone=std::get<0>(std::tuple(args...));++fake::writes;return {};}else return fake::timezone;
 }
};
}
template<class A>bool decode(const A &,esp_brookesia::service::helper::Device::PowerBatteryState &){return true;}
template<class A>bool decode(const A &,esp_brookesia::service::helper::Device::NetworkConnectivityInfos &value){value.push_back({});return true;}
#define BROOKESIA_DESCRIBE_FROM_JSON(a,b) decode(a,b)
namespace esp_brookesia::service {
struct Display{static Display &get_instance(){static Display value;return value;}std::expected<void,std::string>set_backlight_on_off_if_current(double,bool on,std::function<bool()>current){fake::io();if(current && !current())return std::unexpected("superseded");fake::display=on;return {};}};
}
namespace esp_brookesia::hal {
namespace system {struct GeneralIface{bool restart(){fake::io();++fake::writes;return true;}};}
template<class T>std::shared_ptr<T>acquire_first_interface(){return fake::available?std::make_shared<T>():nullptr;}
}
namespace espocket {
enum class ShellSurface:uint8_t{WatchFace,Launcher,QuickSettings,BatteryCard,BrightnessCard,LeftAppCard,RightAppCard};
struct DisplayHelper{enum class FunctionId{SetBacklightOnOff};template<class...A>static std::expected<void,std::string>call_function_sync(FunctionId,A...args){fake::io();if(fake::fail_io)return std::unexpected("timeout");fake::display=std::get<1>(std::tuple(args...));return {};}};
constexpr int DISPLAY_TIMEOUT_MS=500;
struct FakeFace{std::string id,name;};
struct FakeShell{
 ShellSurface surface=ShellSurface::WatchFace;std::string current="tiger";uint64_t next=0;
 ShellSurface current_surface()const{return surface;}bool is_watch_face()const{return surface==ShellSurface::WatchFace;}
 std::vector<FakeFace>watch_faces()const{return {{"tiger","Tiger"},{"blue_arctic","Blue Arctic"}};}
 std::string current_watch_face_id()const{return current;}
 std::expected<uint64_t,std::string>request_watch_face_id(std::string id){assert(std::this_thread::get_id()==fake::core);current=id;return ++next;}
 std::optional<WatchFacePreference::Snapshot>observe_watch_face_selection(uint64_t version)const{return WatchFacePreference::Snapshot{version,current,WatchFacePreference::State::Succeeded,{}};}
};
struct FakeGui{
 std::optional<std::string>theme="dark",language="en";
 std::vector<std::string>list_supported_languages()const{return {"en","zh_CN"};}
 std::string get_theme()const{return "dark";}std::string get_language()const{return "en";}
 std::optional<std::string>get_stored_theme_preference()const{return theme;}
 std::optional<std::string>get_stored_language_preference()const{return language;}
 std::expected<void,std::string>save_theme_preference(std::string_view id){fake::io();theme=id;++fake::writes;return {};}
 std::expected<void,std::string>save_language_preference(std::string_view id){fake::io();language=id;++fake::writes;return {};}
};
struct LauncherApp{std::string manifest_id,name;bool runtime=false,visible=true,admitted=true;};
struct FakeSettings{
 struct Manifest{std::string id="settings";};Manifest get_manifest()const{return {};}
 std::expected<void,std::string>open_page(std::string_view){return {};}
 bool reject_back=false;
 std::expected<void,std::string>request_back(){assert(std::this_thread::get_id()==fake::core);++fake::backs;if(reject_back)return std::unexpected("settings_back_rejected");return {};}
 static bool supports_page(std::string_view id){return id=="settings.display";}
};using SettingsNavigationAdapter=FakeSettings;
class System{
public:
 struct NavigationBackReceipt{std::shared_ptr<const BackReceipt> navigator;};
 std::expected<NavigationBackReceipt,std::string>request_navigation_back(RunningInstanceIdentity,const PageSnapshot&,const std::shared_ptr<PageNavigator>&);
 std::shared_ptr<PageNavigator> navigation;
 std::optional<RunningInstanceIdentity> running=RunningInstanceIdentity{7,1};
 bool flow_matches=true,visible=true;
 uint32_t shell_id_=99;
 std::atomic_bool default_back_visible_=true,edge_back_enabled_=true,edge_back_reserved_=true;
 struct Active{uint32_t app_id;struct Manifest{bool visible;}manifest;};
 std::optional<Active>get_active_app()const{if(!running)return {};return Active{running->app_id,{visible}};}
 std::shared_ptr<PageNavigator>navigator_for(uint32_t)const{return navigation;}
 bool runtime_page_matches(uint32_t)const{return flow_matches;}
 void restore_surface(ShellSurface surface){shell_->surface=surface;}

 std::atomic_bool stopping_=false,display_on_=true;std::unique_ptr<FakeShell>shell_=std::make_unique<FakeShell>();
 std::unique_ptr<semantic::Brightness>brightness_;std::atomic<uint64_t>display_transition_generation_=0;
 std::atomic<uint32_t>display_power_jobs_pending_=0;
 uint32_t display_output_id_=0,settings_id_=7;std::atomic<uint32_t>foreground_app_id_=0;
 std::shared_ptr<std::atomic<uint64_t>>foreground_token_=std::make_shared<std::atomic<uint64_t>>(0);
 FakeGui gui;FakeGui &system_gui(){return gui;}
 uint32_t timeout=30;std::string name="ESPocket";
 uint32_t read_screen_timeout_seconds()const{return timeout;}
 std::string read_device_name()const{fake::io();return name;}
 std::expected<void,std::string>set_screen_timeout_seconds(uint32_t seconds){fake::io();timeout=seconds;++fake::writes;return {};}
 std::expected<void,std::string>set_device_name(std::string value){fake::io();name=value;++fake::writes;return {};}
 std::expected<void,std::string>publish_display_on(bool on){assert(std::this_thread::get_id()==fake::core);display_on_=on;return {};}
 std::expected<std::vector<LauncherApp>,std::string>launcher_apps(std::string_view){return std::vector<LauncherApp>{{"hello","Hello"}};}
 std::expected<PageSnapshot,std::string>foreground_page_snapshot()const{
  if(navigation)return navigation->snapshot();
  if(fake::arrived)return PageSnapshot{"hello","root",false,false};
  return PageSnapshot{"settings","settings.display",true,false};
 }
 std::optional<RunningInstanceIdentity>current_foreground_instance()const{return running;}
 std::expected<void,std::string>launch_app(std::string_view,ShellSurface){assert(std::this_thread::get_id()==fake::core);++fake::launches;return {};}
 std::expected<void,std::string>request_home(){assert(std::this_thread::get_id()==fake::core);++fake::homes;foreground_token_->store(0);shell_->surface=ShellSurface::WatchFace;return {};}
 void handle_back();
 std::unique_ptr<FakeSettings>settings_adapter_=std::make_unique<FakeSettings>();
 AssistantRuntime *assistant_=nullptr;
 struct PendingAssistantSettingsPage{uint64_t session;uint32_t app_id;std::string page_id;};std::optional<PendingAssistantSettingsPage>pending_assistant_settings_page_;
 std::unique_ptr<CardRegistry>cards_=std::make_unique<CardRegistry>();CardConfiguration configuration;
 CardConfiguration card_configuration()const{return configuration;}
 std::expected<uint64_t,std::string>request_cards_configuration(CardConfiguration value){configuration=value;return 1;}
 std::expected<CardPersistenceResult,std::string>observe_cards_configuration(uint64_t){return CardPersistenceResult{CardPersistenceState::Succeeded,{}};}
 std::expected<AssistantOwnerWork,std::string>prepare_assistant_capability(const CapabilityRequest &);
};
}
'''
TEST=r'''
#include <future>
using namespace espocket;
int main(){
 System system;system.brightness_=std::make_unique<semantic::Brightness>("display",[]()->std::expected<double,std::string>{fake::io();return 60;},[](double)->std::expected<void,std::string>{return {};},[](auto){return semantic::Permission{true,true,true};});
 auto run=[&](const char *op,const char *arguments="{}"){
  auto request=parse_capability_arguments(op,arguments);assert(request);
  auto work=system.prepare_assistant_capability(*request);assert(work);
  AssistantOwnerWork::Result result=AssistantOwnerResult{};
  if(work->submit)result=std::async(std::launch::async,work->submit).get();
  if(work->complete){result=work->complete(std::move(result));}
  assert(result);
  auto encoded=boost::json::parse(encode_assistant_result(request->operation,*result));assert(encoded.at("operation")==op);
  for(const auto &[name,count]:fake::bindings)assert(count==0); // Per-call lease released on every path.
  return *result;
 };
 assert(run("device.snapshot").status==AssistantOutcome::Succeeded);
 assert(run("display.brightness.get").status==AssistantOutcome::Succeeded);
 assert(system.prepare_assistant_capability(parse_capability_arguments("display.brightness.set","{\"percent\":30}").value()));
 run("audio.snapshot");run("audio.volume.set","{\"percent\":50}");assert(fake::volume==50);
 run("audio.mute.set","{\"muted\":true}");assert(fake::muted);run("audio.stop");
 run("display.sleep");assert(!system.display_on_ && !fake::display);run("display.wake");assert(system.display_on_ && fake::display);
 run("display.timeout.set","{\"seconds\":60}");assert(system.timeout==60);
 run("device.name.set","{\"name\":\"Local device\"}");assert(system.name=="Local device");
 run("time.zone.get");run("time.zone.set","{\"timezone\":\"CST-8\"}");assert(fake::timezone=="CST-8");
 run("preferences.get");run("preferences.theme.set","{\"id\":\"light\"}");assert(system.gui.theme=="light");
 run("preferences.language.set","{\"id\":\"zh_CN\"}");assert(system.gui.language=="zh_CN");
 run("apps.list");run("navigation.snapshot");assert(run("app.launch","{\"manifest_id\":\"hello\"}").status==AssistantOutcome::Accepted && fake::launches==1);
 run("navigation.home");assert(run("navigation.back").status==AssistantOutcome::Succeeded);assert(fake::homes==1 && fake::backs==1);
 run("settings.open_page","{\"page_id\":\"settings.display\"}");assert(system.pending_assistant_settings_page_);
 run("watchfaces.list");run("watchface.select","{\"id\":\"blue_arctic\"}");assert(system.shell_->current=="blue_arctic");
 run("cards.get");assert(run("cards.set","{\"left\":[],\"right\":[]}").status==AssistantOutcome::Succeeded);
 assert(run("system.restart").status==AssistantOutcome::Uncertain);
 auto huge=encode_assistant_result(AssistantOperation::AppsList,{AssistantOutcome::Succeeded,AppsFacts{{AppFacts{std::string(9000,'x'),"name",false}}},{}});
 assert(boost::json::parse(huge).at("status")=="Uncertain" && huge.size()<256);
 // Owner-side admission repeats at execution; invalid targets do not become silent alternatives.
 assert(!system.prepare_assistant_capability(parse_capability_arguments("time.zone.set","{\"timezone\":\"Mars\"}").value()));
 assert(!system.prepare_assistant_capability(parse_capability_arguments("preferences.theme.set","{\"id\":\"espocket.dark\"}").value()));
 assert(!system.prepare_assistant_capability(parse_capability_arguments("app.launch","{\"manifest_id\":\"hidden\"}").value()));
 assert(!system.prepare_assistant_capability(parse_capability_arguments("settings.open_page","{\"page_id\":\"settings.developer\"}").value()));
 assert(!system.prepare_assistant_capability(parse_capability_arguments("watchface.select","{\"id\":\"space\"}").value()));
 auto stale=system.prepare_assistant_capability(parse_capability_arguments("display.sleep","{}").value()).value();++system.display_transition_generation_;
 assert(!std::async(std::launch::async,stale.submit).get());
 fake::fail_io=true;assert(run("audio.volume.set","{\"percent\":20}").status==AssistantOutcome::Uncertain);
 assert(run("time.zone.set","{\"timezone\":\"UTC0\"}").status==AssistantOutcome::Uncertain);
 system.stopping_=true;assert(!system.prepare_assistant_capability(parse_capability_arguments("device.snapshot","{}").value()));
}
'''
def run_system_owner(test_body, *, expect_core_abort=False):
    component=ROOT/'firmware/components/espocket_system'
    with tempfile.TemporaryDirectory(prefix='espocket-system-tools-') as directory:
        temp=Path(directory)
        # Do not include the complete platform header graph in a host test.
        source=(component/'src/system_assistant_capabilities.cpp').read_text()
        source='\n'.join(line for line in source.splitlines() if not line.startswith('#include'))
        navigation=(component/'src/system_navigation.cpp').read_text()
        navigation=navigation[navigation.index('void System::handle_back()'):navigation.index('void System::handle_back_timeout()')]
        navigation='namespace espocket {\n'+navigation+'\n}\n'
        (temp/'test.cpp').write_text(FAKES+source+navigation+test_body)
        (temp/'brookesia').mkdir();(temp/'brookesia/system_core.hpp').write_text('''#pragma once\n#include <cstdint>\n#include <functional>\nnamespace esp_brookesia::system::core {struct MessageDialogOptions{};using MessageDialogResultHandler=std::function<void()>;}\n''')
        (temp/'boost.cpp').write_text('#include <boost/json/src.hpp>\n')
        (temp/'runtime.cpp').write_text('#include "assistant_runtime.hpp"\nuint64_t espocket::AssistantRuntime::session_id()const{return 1;}\n')
        binary=temp/'test'
        subprocess.run([os.environ.get('CXX','clang++'),'-std=c++23','-pthread','-Werror=missing-field-initializers','-Werror=misleading-indentation','-DBOOST_NO_USER_CONFIG','-I',str(temp),'-I',str(component/'include'),'-I',str(component/'src'),'-I',str(ROOT/'firmware/components/espocket_navigation/include'),'-I',str(ROOT/'firmware/components/espocket_semantics/include'),'-I',str(ROOT/'firmware/components/shell_circular/include'),'-I',str(ROOT/'firmware/managed_components/espressif__esp-boost/src'),str(component/'src/assistant_capability.cpp'),str(component/'src/assistant_result.cpp'),str(ROOT/'firmware/components/espocket_semantics/src/brightness.cpp'),str(ROOT/'firmware/components/espocket_navigation/src/card_registry.cpp'),str(ROOT/'firmware/components/espocket_navigation/src/page_navigator.cpp'),str(temp/'runtime.cpp'),str(temp/'boost.cpp'),str(temp/'test.cpp'),'-o',str(binary)],check=True)
        if expect_core_abort:
            result=subprocess.run([str(binary)],capture_output=True,text=True,timeout=10)
            print(f"Core guard negative fixture raw exit: {result.returncode}",flush=True)
            print(result.stderr,end="",flush=True)
            if result.returncode != -signal.SIGABRT or 'std::this_thread::get_id()==fake::core' not in result.stderr:
                raise AssertionError(f"Expected the Core boundary assertion (SIGABRT), got {result.returncode}: {result.stdout}{result.stderr}")
        else:
            subprocess.run([str(binary)],check=True,timeout=10)

# Exercise the actual production prepare/complete path from a real worker.
# Only the doubled Settings boundary enforces this host thread contract.
OFF_CORE_BACK_TEST=r'''
using namespace espocket;
int main(){
 System system;
 auto request=parse_capability_arguments("navigation.back","{}");assert(request);
 auto work=system.prepare_assistant_capability(*request);assert(work && work->complete);
 std::thread worker([&]{(void)work->complete(AssistantOwnerResult{});});
 worker.join();
}
'''

class SystemOwnerTest(unittest.TestCase):
    def test_production_capabilities_keep_io_off_core(self):
        run_system_owner(TEST)

    def test_off_core_back_completion_trips_core_boundary(self):
        run_system_owner(OFF_CORE_BACK_TEST,expect_core_abort=True)

if __name__=='__main__':unittest.main()
