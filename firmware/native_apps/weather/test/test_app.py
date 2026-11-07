"""Run the Native Weather App against deterministic Core and transport boundaries."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BOOST = Path(os.environ.get('ESPOCKET_WEATHER_BOOST_INCLUDE', str(ROOT.parents[1] / 'managed_components/espressif__esp-boost/src')))
PRODUCT_INPUTS = Path(os.environ.get('ESPOCKET_WEATHER_PRODUCT_INPUTS',
    str(ROOT.parents[1] / 'managed_components')))
GUI_INCLUDES = [PRODUCT_INPUTS / ('brookesia_gui_interface' if os.environ.get('ESPOCKET_WEATHER_PRODUCT_INPUTS') else 'espressif__brookesia_gui_interface') / 'include',
                PRODUCT_INPUTS / ('brookesia_lib_utils' if os.environ.get('ESPOCKET_WEATHER_PRODUCT_INPUTS') else 'espressif__brookesia_lib_utils') / 'include']
NAV_SOURCE = ROOT.parents[1] / 'components/espocket_navigation/src/page_navigator.cpp'

CORE = r'''
#pragma once
#include <cstdint>
#include <brookesia/gui_interface/event.hpp>
#include <brookesia/gui_interface/scoped_connection.hpp>
#include <functional>
#include <expected>
#include <map>
#include <optional>
#include <string>
#include <string_view>
#include <vector>
namespace esp_brookesia::gui {struct BindingValueUpdate {std::string absolute_path,key,value;};}
namespace esp_brookesia::system::core {
using TimerId = uint64_t;
enum class AppKind { Native };
enum class GuiRootKind { JsonString };
enum class GuiAppLayer { AppDefault };
struct AppManifest {
 std::string id, icon_id, icon_path, resource_dir, name, version;
 std::map<std::string,std::string> localized_names;
 AppKind kind; bool visible; std::vector<std::string> supported_systems;
};
struct AppGuiDescriptor {
 GuiRootKind root_kind; std::string root; std::vector<int> resources;
 struct Flow { std::string screen_flow; GuiAppLayer layer; }; std::vector<Flow> screen_flows;
};
struct State { uint64_t instance=7; bool paused=false; bool suspended() const {return paused;} };
enum class StoragePathKind {AppData};
struct StorageFileLocation {StoragePathKind kind; std::string volume_id,relative_path;};
struct StorageFileInfo {bool exists=false; size_t size=0;};
using KeyboardRequestId=uint64_t;
struct KeyboardRequestOptions {std::string title,placeholder,initial_text; int32_t max_length=0; bool password=false; std::string mode; std::vector<std::string> allowed_modes;};
struct KeyboardResult {KeyboardRequestId request_id=0; int app_id=1; bool confirmed=false; std::string text;};
using KeyboardResultHandler=std::function<void(const KeyboardResult&)>;
struct System {
 std::optional<State> state=State{}; auto execution_state() const {return state;}
 std::map<std::string,std::string> files; bool fail_write=false,fail_rename=false,fail_read=false,fail_keyboard=false;
 KeyboardRequestId last_keyboard=0; KeyboardResultHandler keyboard_handler;
 std::expected<StorageFileInfo,std::string> storage_stat(const StorageFileLocation &p) const {
  auto it=files.find(p.relative_path); return StorageFileInfo{it!=files.end(),it==files.end()?0:it->second.size()};
 }
 std::expected<std::string,std::string> storage_read(const StorageFileLocation &p) const {
  auto it=files.find(p.relative_path); if(fail_read || it==files.end()) return std::unexpected("read failed"); return it->second;
 }
 std::expected<void,std::string> storage_write(const StorageFileLocation &p,std::string_view value) {
  if(fail_write)return std::unexpected("write failed");files[p.relative_path]=value;return {};
 }
 std::expected<void,std::string> storage_rename(const StorageFileLocation &from,const StorageFileLocation &to) {
  if(fail_rename)return std::unexpected("rename failed"); auto it=files.find(from.relative_path);
  if(it==files.end())return std::unexpected("missing temporary state");files[to.relative_path]=it->second;files.erase(it);return {};
 }
 std::expected<KeyboardRequestId,std::string> show_keyboard(KeyboardRequestOptions,KeyboardResultHandler handler) {
  if(fail_keyboard)return std::unexpected("keyboard failed");keyboard_handler=std::move(handler);return ++last_keyboard;
 }
 std::expected<void,std::string> hide_keyboard(KeyboardRequestId) {return {};}
};
struct Gui {
 std::map<std::string,std::string> labels; std::vector<std::string> actions; int updates=0; bool fail=false;
 std::map<std::string,std::function<void(const esp_brookesia::gui::Event&)>> handlers;
 esp_brookesia::gui::ScopedConnection subscribe_action(std::string_view action,std::function<void(const esp_brookesia::gui::Event&)> handler) {
  if(fail)return {};const std::string key(action);handlers[key]=std::move(handler);
  return esp_brookesia::gui::ScopedConnection(std::function<void()>([this,key]{handlers.erase(key);}));
 }
 void pointer(esp_brookesia::gui::EventType type,int x,int y,std::string action="weather.pointer.root") {
  esp_brookesia::gui::Event event;event.type=type;event.action=std::move(action);event.payload={{"x",x},{"y",y}};
  if(auto it=handlers.find(event.action);it!=handlers.end())it->second(event);
 }
 std::expected<void,std::string> set_binding_values(const std::vector<esp_brookesia::gui::BindingValueUpdate> &values) {
  if(fail)return std::unexpected("binding failed");
  for(const auto &v:values){auto result=set_binding_value(v.absolute_path,v.key,v.value);if(!result)return result;}return {};
 }
 std::expected<void,std::string> subscribe_actions(const std::vector<std::string> &value) {actions=value;return {};}
 std::expected<void,std::string> set_binding_value(std::string_view path, std::string_view key, std::string value) {
   if (fail) return std::unexpected("binding failed");
   if(key != "labelProps.text" && key != "commonProps.hidden" && !(key == "imageProps.src" && (path == "/root/icon" || (path.starts_with("/root/hourly/slot_") || path.starts_with("/root/forecast/"))))) return std::unexpected("bad binding");
   labels[std::string(path)]=std::move(value); ++updates; return {};
 }
};
struct Timer {
 bool fail=false, active=false; TimerId id=99;
 std::expected<TimerId,std::string> start_periodic(std::string_view,uint32_t) {
   if(fail)return std::unexpected("timer failed"); active=true; return id;
 }
 void stop(TimerId) {active=false;}
};
struct AppContext {
 System system_; Gui gui_; Timer timer_;
 System &system_service(){return system_;} Gui &gui(){return gui_;} Timer &timer(){return timer_;}
};
struct IApp {
 virtual ~IApp()=default;
 virtual AppManifest get_manifest() const=0;
 virtual AppGuiDescriptor get_gui_descriptor() const=0;
 virtual std::expected<void,std::string> on_start(AppContext&)=0;
 virtual std::expected<void,std::string> on_stop(AppContext&)=0;
 virtual std::expected<void,std::string> on_pause(AppContext&)=0;
 virtual std::expected<void,std::string> on_resume(AppContext&)=0;
 virtual std::expected<void,std::string> on_action(AppContext&,std::string_view) {return {};}
 virtual std::expected<void,std::string> on_timer(AppContext&,TimerId,std::string_view)=0;
};
}
'''
NAVIGATION = (ROOT.parents[1] / 'components/espocket_navigation/include/espocket/page_navigator.hpp').read_text()


class AppTest(unittest.TestCase):
    def test_actual_app_lifecycle_and_display(self):
        with tempfile.TemporaryDirectory(prefix='weather-app-') as directory:
            temp = Path(directory)
            for relative, contents in {'brookesia/system_core.hpp': CORE,
                                       'espocket/page_navigator.hpp': NAVIGATION}.items():
                file = temp / relative
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(contents)
            (temp / 'boost.cpp').write_text('#include <boost/json/src.hpp>\n')
            binary = temp / 'test'
            subprocess.run([
                os.environ.get('CXX', 'clang++'), '-std=c++23', '-Wall', '-Wextra', '-Werror',
                '-pthread', '-DBOOST_NO_USER_CONFIG', '-I', str(temp), '-I', str(ROOT / 'include'), '-I', str(BOOST),
                *[flag for path in GUI_INCLUDES for flag in ('-I', str(path))], str(NAV_SOURCE),
                str(ROOT / 'src/weather_client.cpp'), str(ROOT / 'src/weather_city.cpp'), str(temp / 'boost.cpp'), str(ROOT / 'src/weather_app.cpp'),
                str(ROOT / 'test/test_app.cpp'), '-o', str(binary),
            ], check=True)
            subprocess.run([str(binary)], check=True, timeout=15)


if __name__ == '__main__':
    unittest.main()
