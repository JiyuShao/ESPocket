"""A watch-face Off event must describe a committed Display State transition."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[4]


class WatchFaceDisplayEdgeTest(unittest.TestCase):
    def test_failed_off_and_repeated_off_do_not_emit_an_edge(self):
        source = (ROOT / 'firmware/components/espocket_system/src/system_display.cpp').read_text()
        method = source[source.index('std::expected<void, std::string> System::set_display_on('):
                        source.index('std::expected<void, std::string> System::set_quick_settings_display(')]
        harness = r'''
#include <atomic>
#include <cassert>
#include <expected>
#include <optional>
#include <string>
#include <vector>
#define ESP_LOGW(...)
#define ESP_LOGI(...)
constexpr int DISPLAY_TIMEOUT_MS=20;
namespace esp_brookesia::service::helper {struct Timeout{Timeout(int){}};}
enum class ShellSurface {WatchFace,LeftAppCard,RightAppCard};
struct Shell {
 bool input=true, fail=false; std::vector<bool> committed;
 std::expected<void,std::string> set_display_on(bool on){if(fail)return std::unexpected("input");input=on;return {};}
 void watch_face_display_changed(bool on){committed.push_back(on);}
 ShellSurface underlying_surface(){return ShellSurface::WatchFace;}
};
struct DisplayHelper {
 enum class FunctionId{SetBacklightOnOff};inline static bool fail=false;
 static std::expected<void,std::string> call_function_sync(FunctionId,double,bool,auto){
  if(fail)return std::unexpected("hardware");return {};
 }
};
struct Restoration {int offs=0;void screen_off(std::optional<int>){++offs;}};
namespace espocket {
struct System {
 Shell *shell_=nullptr;std::atomic<bool> display_on_{true};int display_output_id_=1;
 std::atomic<uint64_t> display_transition_generation_{0};std::atomic<uint32_t> display_power_jobs_pending_{0};
 Restoration foreground_restoration_;std::atomic<int> token{0};std::atomic<int>* foreground_token_=&token;
 void assistant_screen_off(){}
 std::optional<int> current_foreground_instance(){return {};}
 void pause_card(){}std::expected<void,std::string> resume_card(){return {};}
 void sync_foreground_suspension(){}
 std::expected<void,std::string> set_display_on(bool);
 std::expected<void,std::string> publish_display_on(bool);
};
''' + method + r'''
}
int main(){
 Shell shell;espocket::System system;system.shell_=&shell;
 DisplayHelper::fail=true;assert(!system.set_display_on(false));
 assert(system.display_on_ && shell.input && shell.committed.empty());
 DisplayHelper::fail=false;shell.fail=true;assert(!system.set_display_on(false));
 assert(system.display_on_ && shell.committed.empty());
 shell.fail=false;assert(system.set_display_on(false));
 assert(!system.display_on_ && !shell.input && shell.committed==std::vector<bool>{false});
 assert(system.set_display_on(false));assert(shell.committed.size()==1 && system.foreground_restoration_.offs==1);
 assert(system.set_display_on(true));assert(system.display_on_ && shell.input);
 assert((shell.committed==std::vector<bool>{false,true}));
 assert(system.set_display_on(true));assert(shell.committed.size()==2);
}
'''
        with tempfile.TemporaryDirectory(prefix='watch-face-display-') as directory:
            cpp = Path(directory) / 'test.cpp'
            binary = Path(directory) / 'test'
            cpp.write_text(harness)
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', str(cpp), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=10)
