"""Compile the real Display constructor to check optional scheduler ownership."""
from pathlib import Path
import os,subprocess,sys,tempfile,unittest
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/firmware'))
from prepare_patched_component import prepare
COMPONENT='espressif__brookesia_service_display'
def exercise(component,enabled,external=True):
 text=(component/'include/brookesia/service_display/service_display.hpp').read_text()
 constructor=text[text.index('    Display()\n'):text.index('    ~Display()')]
 source=r'''
#include <cassert>
#include <optional>
#include <string>
#include <vector>
namespace lib_utils {
struct ThreadConfig {std::string name;int core_id=-1;int priority=0;int stack_size=0;bool stack_in_ext=false;};
struct TaskScheduler {struct StartConfig {std::vector<ThreadConfig>worker_configs;int worker_poll_interval_ms=0;};};
}
struct ServiceBase {struct Attributes {std::string name,description,version;std::vector<std::string>dependencies;std::optional<lib_utils::TaskScheduler::StartConfig>task_scheduler_config;};Attributes a;ServiceBase(Attributes x):a(x){}};
struct Helper {static std::string get_name(){return "Display";}};
namespace helper {struct Storage {static std::string get_name(){return "Storage";}};}
struct Display:ServiceBase {
static std::string get_component_version(){return "0.8.2";}
'''+constructor+r'''
};
int main(){Display d;
#if CONFIG_BROOKESIA_SERVICE_DISPLAY_ENABLE_WORKER
assert(d.a.task_scheduler_config&&"Selected Display must own workers instead of sharing blocking service work");
auto&s=*d.a.task_scheduler_config;assert(s.worker_configs.size()==2&&s.worker_poll_interval_ms==1);
assert(s.worker_configs[0].core_id==0&&s.worker_configs[1].core_id==1);
for(auto&w:s.worker_configs)assert(w.priority==8&&w.stack_size==8192&&w.stack_in_ext==EXPECTED_EXTERNAL);
#else
assert(!d.a.task_scheduler_config&&"Default Display keeps its upstream shared scheduler");
#endif
assert(d.a.dependencies==std::vector<std::string>{"Storage"});}
'''
 with tempfile.TemporaryDirectory(prefix='display-workers-') as temp:
  p=Path(temp);(p/'main.cpp').write_text(source)
  definitions=['ENABLE_WORKER=1','WORKER_PRIORITY=8','WORKER_STACK_SIZE=8192','WORKER_POLL_INTERVAL_MS=1','WORKER_0_CORE_ID=0','WORKER_1_CORE_ID=1'] if enabled else []
  if enabled and external:definitions.append('WORKER_STACK_IN_EXT=1')
  source_path=p/'main.cpp';source_path.write_text(source.replace('EXPECTED_EXTERNAL','true' if external else 'false'))
  subprocess.run([os.environ.get('CXX','clang++'),'-std=c++23',*[('-DCONFIG_BROOKESIA_SERVICE_DISPLAY_'+v) for v in definitions],str(p/'main.cpp'),'-o',str(p/'test')],check=True,capture_output=True,text=True)
  subprocess.run([str(p/'test')],check=True,capture_output=True,text=True)
class DisplayWorkerTest(unittest.TestCase):
 def test_original_ignores_dedicated_selection(self):
  with self.assertRaises(subprocess.CalledProcessError) as failure:exercise(ROOT/'firmware/managed_components'/COMPONENT,True)
  self.assertIn('Selected Display must own workers',failure.exception.stderr)
 def test_dedicated_and_shared_ownership_use_the_real_constructor(self):
  with tempfile.TemporaryDirectory(prefix='display-workers-patched-') as temp:
   source=prepare(ROOT/'firmware/managed_components'/COMPONENT,ROOT/'firmware/patches'/COMPONENT/'0.8.2/manifest.json',Path(temp)/'display')
   exercise(source,True);exercise(source,False);exercise(source,True,False)
if __name__=='__main__':unittest.main()
