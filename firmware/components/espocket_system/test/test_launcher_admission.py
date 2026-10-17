"""Launcher exposure uses firmware Native installs and verified Runtime receipts."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

OWNER = Path(__file__).resolve().parents[1]
SHELL = OWNER.parent / 'shell_circular'


class LauncherAdmissionTest(unittest.TestCase):
    def test_native_and_runtime_admission(self):
        source = (OWNER / 'src/system.cpp').read_text()
        method = source[source.index('std::expected<std::vector<LauncherApp>, std::string> System::launcher_apps('):
                        source.index('System::~System()')]
        harness = r'''
#include "espocket/launcher_projection.hpp"
#include <atomic>
#include <cassert>
#include <map>
namespace esp_brookesia::system::core {
enum class AppKind { Native, Runtime };
struct Manifest { std::string id, version, app_path; AppKind kind; bool visible=true; };
auto resolve_app_display_name(const Manifest &m, std::string_view) { return m.id; }
bool has_app_icon_image(const Manifest &) { return false; }
bool is_runtime_package_validation_current(const std::string &path, int) { return path == "verified"; }
}
namespace espocket {
using namespace esp_brookesia::system::core;
struct App { uint32_t app_id; Manifest manifest; };
struct Admission { std::string manifest_id,version; bool requires_developer; };
struct System {
 std::atomic<bool> stopping_=false;
 std::vector<App> apps;
 std::map<uint32_t,Admission> launcher_admissions_;
 auto list_apps() const { return apps; }
 int runtime_package_policy() const { return 0; }
 std::expected<std::vector<LauncherApp>,std::string> launcher_apps(std::string_view) const;
};
''' + method + r'''
}
int main() {
 using namespace espocket;
 System s;
 s.apps={{1,{"native","1","",AppKind::Native}},
         {2,{"runtime","1","verified",AppKind::Runtime}},
         {3,{"missing","1","verified",AppKind::Runtime}},
         {4,{"stale","2","verified",AppKind::Runtime}},
         {5,{"invalid","1","invalid",AppKind::Runtime}},
         {6,{"developer","1","verified",AppKind::Runtime}}};
 s.launcher_admissions_={{2,{"runtime","1",false}},{4,{"stale","1",false}},
                        {5,{"invalid","1",false}},{6,{"developer","1",true}}};
 auto apps=s.launcher_apps("en"); assert(apps && apps->size()==6);
 assert((*apps)[0].admitted && !(*apps)[0].runtime && !(*apps)[0].requires_developer);
 assert((*apps)[1].admitted && (*apps)[1].runtime);
 for(auto i:{2,3,4}) assert(!(*apps)[i].admitted);
 auto visible=project_launcher(*apps,false); assert(visible && visible->size()==2);
 assert(resolve_launcher_target(*apps,"native",false)==1);
 assert(!resolve_launcher_target(*apps,"missing",false));
 assert(!resolve_launcher_target(*apps,"developer",false));
 assert(resolve_launcher_target(*apps,"developer",true)==6);
 s.stopping_=true; assert(!s.launcher_apps("en"));
}
'''
        with tempfile.TemporaryDirectory(prefix='espocket-launcher-admission-') as directory:
            cpp = Path(directory) / 'test.cpp'
            binary = Path(directory) / 'test'
            cpp.write_text(harness)
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23',
                            '-D_LIBCPP_HARDENING_MODE=_LIBCPP_HARDENING_MODE_DEBUG',
                            '-I', str(SHELL / 'include'), str(cpp),
                            str(SHELL / 'src/launcher_projection.cpp'), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=10)


if __name__ == '__main__':
    unittest.main()
