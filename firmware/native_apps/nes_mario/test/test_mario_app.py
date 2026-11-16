"""Run production App lifecycle/input against NES, Display, Core and filesystem boundaries."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class MarioAppTest(unittest.TestCase):
    def test_service_routing_cleanup_input_and_stale_callbacks(self):
        header = (ROOT / 'include/espocket/nes_mario_app.hpp').read_text()
        header = re.sub(r'^#.*\n', '', header, flags=re.M)
        header = header.replace(' : public esp_brookesia::system::core::IApp', '').replace(' override', '').replace('private:', 'public:')
        source = (ROOT / 'src/nes_mario_app.cpp').read_text()
        methods = source[source.index('std::expected<void, std::string> NesMarioApp::on_start'):]
        methods = methods.removesuffix('\n} // namespace espocket\n')
        # The filesystem is the sole replaced platform boundary in these methods.
        methods = methods.replace('std::filesystem::is_regular_file', 'rom_exists')
        code = r'''
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <expected>
#include <memory>
#include <optional>
#include <span>
#include <string>
#include <string_view>
#include <system_error>
#include <vector>
#include <thread>
#include "nes_file_io.hpp"
const auto callback_thread=std::this_thread::get_id();
#include "espocket/mario_input.hpp"
#include "espocket/sampling_session.hpp"
int64_t now=1000000;int64_t esp_timer_get_time(){return now;}
using Result=std::expected<void,std::string>;
Result outcome(bool fail){return fail?Result(std::unexpected("injected")):Result{};}
namespace espocket::imu {
struct Sensor:Source{
 Sample sample;bool ready=false;
 std::expected<void,Error>start()override{return {};}
 std::expected<void,Error>stop()override{return {};}
 std::expected<void,Error>pause()override{return {};}
 std::expected<void,Error>resume()override{return {};}
 std::expected<Sample,Error>read()override{if(!ready)return std::unexpected(Error::not_ready);return sample;}
};
auto sensor=std::make_shared<Sensor>();std::shared_ptr<Source>create_board_source(Channels){return sensor;}
const char*error_name(Error){return "imu";}
}
namespace esp_brookesia::service {
struct ServiceBinding{bool valid=false;bool is_valid()const{return valid;}void release(){valid=false;}};
struct ServiceManager{bool fail=false;int binds=0;static auto&get_instance(){static ServiceManager m;return m;}ServiceBinding bind(const char*){++binds;return {!fail};}};
namespace helper {struct Nes{struct VideoArea{int x,y,width,height;};static std::string_view get_name(){return "NES";}};}
struct Display{
 struct Point{int x,y;};struct Touch{bool valid=true;std::vector<Point>points;uint32_t sequence=1;};
 struct Source{uint32_t id;std::string name;};struct SourceSelectionGuard{uint32_t from,to;};
 Touch touch;bool fail_read=false;std::string active="LVGL";uint32_t active_id=7;int selections=0;
 std::vector<Source>sources{{7,"LVGL"},{8,"ESPocket.Mario.NES"}};
 static auto&get_instance(){static Display d;return d;}
 std::expected<Touch,std::string>get_touch_snapshot(const std::string&){if(fail_read)return std::unexpected("read");return touch;}
 auto get_sources(){return sources;}
 std::expected<std::string,std::string>get_active_source(const std::string&){return active;}
 Result set_active_source(const std::string&,const std::string&name,SourceSelectionGuard guard){
  ++selections;if(active_id!=guard.from)return std::unexpected("stale source");
  active=name;active_id=guard.to;return {};
 }
};
}
namespace esp_brookesia::gui::lvgl {
constexpr char DISPLAY_SOURCE_NAME[]="LVGL";
struct DisplaySource{static auto&get_instance(){static DisplaySource s;return s;}std::string output_name(){return "panel";}uint32_t source_id(){return 7;}};
}
namespace esp_brookesia::emulation {
struct Nes{
 enum class VideoMode{Fit,Native};enum class AudioMode{Auto};
 struct Config{std::string rom_path,save_path,display_output_name,display_source_name;service::helper::Nes::VideoArea video_area;VideoMode video_mode;AudioMode audio_mode;bool auto_activate_display;};
 using GamepadState=espocket::mario::InputState;
 GamepadState pad;bool fail_load=false,fail_start=false,fail_stop=false,fail_pause=false,fail_save=false;int loads=0,starts=0,stops=0,pauses=0,saves=0,inputs=0;
 static auto&get_instance(){static Nes n;return n;}
 Result load(Config c){assert(std::this_thread::get_id()!=callback_thread);++loads;assert(!c.auto_activate_display);assert(c.video_mode==VideoMode::Native&&"Mario must bypass scaled conversion for playable speed");assert(c.video_area.x==105&&c.video_area.y==96&&c.video_area.width==256&&c.video_area.height==224);return outcome(fail_load);}
 Result start(){++starts;return outcome(fail_start);}Result resume(){return start();}
 Result pause(){++pauses;return outcome(fail_pause);}Result save(){assert(std::this_thread::get_id()!=callback_thread);++saves;return outcome(fail_save);}
 Result stop(){++stops;return outcome(fail_stop);}
 Result set_gamepad_state(GamepadState p){pad=p;++inputs;return {};}
};
}
namespace esp_brookesia::system::core {
using TimerId=int;struct AppManifest{};struct AppGuiDescriptor{};
struct State{uint64_t instance=1;bool paused=false;std::optional<uint64_t>activity_epoch=5;bool suspended()const{return paused;}};
struct System{std::optional<State>state=State{};int activity=0;auto execution_state(){return state;}void report_user_activity(uint64_t,uint64_t){++activity;}};
struct Timer{int next=1,stops=0;bool fail=false;std::expected<int,std::string>start_periodic(const char*,int){if(fail)return std::unexpected("timer");return next++;}void stop(int){++stops;}};
struct Gui{bool fail=false;int clears=0;Result set_text(const std::string&path,const std::string&value){assert(path=="/root/hint"&&value.empty());++clears;return outcome(fail);}};
struct AppContext{System s;Timer t;Gui g;auto&system_service(){return s;}auto&timer(){return t;}auto&gui(){return g;}};
}
namespace espocket {struct PageDeclaration{};}
''' + header + r'''
namespace espocket {
namespace core=esp_brookesia::system::core;
using Display=esp_brookesia::service::Display;using DisplaySource=esp_brookesia::gui::lvgl::DisplaySource;
using Nes=esp_brookesia::emulation::Nes;using NesHelper=esp_brookesia::service::helper::Nes;
constexpr char ROM_PATH[]="rom",SAVE_PATH[]="save",SOURCE_NAME[]="ESPocket.Mario.NES";
constexpr uint32_t TICK_MS=16;
bool has_rom=false;bool rom_exists(const char*,std::error_code&){assert(std::this_thread::get_id()!=callback_thread);return has_rom;}
NesMarioApp::NesMarioApp():nes_(Nes::get_instance()){}NesMarioApp::~NesMarioApp()=default;
''' + methods + r'''
}
int main(){using namespace espocket;NesMarioApp app;core::AppContext c;
 auto&nes=Nes::get_instance();auto&display=Display::get_instance();auto&manager=esp_brookesia::service::ServiceManager::get_instance();
 c.s.state.reset();assert(!app.on_start(c));c.s.state=core::State{};
 test_fail_thread_config=true;assert(!app.on_start(c)&&!app.timer_&&nes.loads==0);test_fail_thread_config=false;
 auto failure=mario::file_io([]()->Result{throw std::runtime_error("IO");});assert(!failure);
 assert(test_thread_config.stack_alloc_caps==MALLOC_CAP_SPIRAM);
 assert(app.on_start(c)&&!app.timer_&&manager.binds==0&&nes.loads==0);assert(app.on_pause(c)&&app.on_resume(c)&&app.on_stop(c));
 assert(c.g.clears==0);has_rom=true;c.g.fail=true;assert(!app.on_start(c)&&!app.timer_&&nes.loads==0);c.g.fail=false;
 c.t.fail=true;assert(!app.on_start(c)&&manager.binds==0);c.t.fail=false;
 manager.fail=true;assert(!app.on_start(c)&&app.timer_==0);manager.fail=false;
 nes.fail_load=true;assert(!app.on_start(c)&&!app.nes_binding_.is_valid());nes.fail_load=false;
 nes.fail_start=true;assert(!app.on_start(c)&&display.active=="LVGL"&&!app.nes_binding_.is_valid());nes.fail_start=false;
 assert(app.on_start(c)&&app.nes_binding_.is_valid()&&display.active==SOURCE_NAME);const auto timer=app.timer_;
 auto tick=[&](){now+=16000;return app.on_timer(c,timer,"");};
 now+=300000;display.touch.points={{233,350}};assert(tick()&&nes.pad.b);
 display.touch.points={{233,100}};assert(tick()&&nes.pad.a&&nes.pad.b);
 assert(app.on_pause(c)&&!nes.pad.a&&!nes.pad.b&&app.runtime_paused_);const int inputs=nes.inputs;assert(tick()&&nes.inputs==inputs);
 display.touch.points.clear();assert(app.on_resume(c)&&tick()&&!nes.pad.a&&!nes.pad.b);
 display.touch.valid=false;display.touch.points={{233,100}};assert(tick()&&!nes.pad.a);display.touch.valid=true;
 auto sensor=imu::sensor;sensor->ready=true;sensor->sample={.accel_y_mg=300,.timestamp_us=uint64_t(now+16000),.generation=1,.accel_valid=true};
 display.touch.points.clear();assert(tick());const auto held=nes.pad;assert(held.left||held.right);
 assert(tick()&&nes.pad==held); // Duplicate sample still fresh: no transient input loss.
 now+=120000;assert(tick()&&!nes.pad.left&&!nes.pad.right);
 display.touch.points={{233,350}};assert(tick()&&nes.pad.b);display.fail_read=true;assert(!tick()&&!nes.pad.b);display.fail_read=false;
 auto state=c.s.state;c.s.state->instance=2;const int stale=nes.inputs;assert(tick()&&nes.inputs==stale);c.s.state=state;
 assert(app.on_timer(c,timer+1,"")&&nes.inputs==stale);
 display.active="new owner";display.active_id=99;nes.fail_save=true;
 assert(!app.on_stop(c)&&!app.runtime_running_&&!app.nes_binding_.is_valid()&&display.active=="new owner");nes.fail_save=false;
 assert(app.on_stop(c));assert(tick()&&nes.inputs==stale+1);
 display.active="LVGL";display.active_id=7;assert(app.on_start(c));nes.fail_stop=true;assert(!app.on_stop(c)&&app.runtime_running_&&app.nes_binding_.is_valid());
 nes.fail_stop=false;assert(app.on_stop(c)&&!app.runtime_running_&&!app.nes_binding_.is_valid());
 assert(test_thread_config.stack_alloc_caps==MALLOC_CAP_SPIRAM);
}
'''
        with tempfile.TemporaryDirectory(prefix='nes-mario-app-') as temp:
            cpp = Path(temp) / 'test.cpp'
            binary = Path(temp) / 'test'
            (Path(temp) / 'esp_heap_caps.h').write_text('#pragma once\n#define MALLOC_CAP_INTERNAL 1\n#define MALLOC_CAP_8BIT 2\n#define MALLOC_CAP_SPIRAM 4\n')
            (Path(temp) / 'esp_pthread.h').write_text(r'''#pragma once
#include <cassert>
#include <cstring>
#define ESP_OK 0
struct esp_pthread_cfg_t{size_t stack_size=0;int prio=0;const char*thread_name="original";int stack_alloc_caps=4;};
inline esp_pthread_cfg_t test_thread_config;
inline bool test_fail_thread_config=false;
inline auto esp_pthread_get_default_config(){return esp_pthread_cfg_t{};}
inline int esp_pthread_get_cfg(esp_pthread_cfg_t*p){*p=test_thread_config;return 0;}
inline int esp_pthread_set_cfg(const esp_pthread_cfg_t*p){
 if(!strcmp(p->thread_name,"mario-file-io")){
  assert((p->stack_alloc_caps&1)&&!(p->stack_alloc_caps&4));
  if(test_fail_thread_config)return -1;
 }
 test_thread_config=*p;return 0;
}
''')
            cpp.write_text(code)
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', '-Wall', '-Wextra', '-Werror',
                            '-I', temp, '-I', str(ROOT / 'src'), '-I', str(ROOT / 'include'), '-I', str(ROOT.parents[1] / 'components/espocket_imu/include'),
                            str(cpp), str(ROOT / 'src/mario_input.cpp'), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=10)


if __name__ == '__main__':
    unittest.main()
