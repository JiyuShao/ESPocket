"""Run the Native Weather App against deterministic Core and transport boundaries."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CORE = r'''
#pragma once
#include <cstdint>
#include <expected>
#include <map>
#include <optional>
#include <string>
#include <string_view>
#include <vector>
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
struct System { std::optional<State> state=State{}; auto execution_state() const {return state;} };
struct Gui {
 std::map<std::string,std::string> labels; int updates=0; bool fail=false;
 std::expected<void,std::string> set_binding_value(std::string_view path, std::string_view key, std::string value) {
   if (fail) return std::unexpected("binding failed");
   if(key != "labelProps.text" && !(path == "/root/icon" && key == "imageProps.src")) return std::unexpected("bad binding");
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
 virtual std::expected<void,std::string> on_timer(AppContext&,TimerId,std::string_view)=0;
};
}
'''
NAVIGATION = r'''
#pragma once
#include <string>
#include <vector>
namespace espocket { struct PageDeclaration {std::string app_id,root_page_id; std::vector<std::string> page_ids;}; }
'''


class AppTest(unittest.TestCase):
    def test_actual_app_lifecycle_and_display(self):
        with tempfile.TemporaryDirectory(prefix='weather-app-') as directory:
            temp = Path(directory)
            for relative, contents in {'brookesia/system_core.hpp': CORE,
                                       'espocket/page_navigator.hpp': NAVIGATION}.items():
                file = temp / relative
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(contents)
            binary = temp / 'test'
            subprocess.run([
                os.environ.get('CXX', 'clang++'), '-std=c++23', '-Wall', '-Wextra', '-Werror',
                '-pthread', '-I', str(temp), '-I', str(ROOT / 'include'),
                str(ROOT / 'src/weather_client.cpp'), str(ROOT / 'src/weather_app.cpp'),
                str(ROOT / 'test/test_app.cpp'), '-o', str(binary),
            ], check=True)
            subprocess.run([str(binary)], check=True, timeout=15)


if __name__ == '__main__':
    unittest.main()
