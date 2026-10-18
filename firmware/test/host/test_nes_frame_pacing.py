"""Exercise production frame scheduling with a controlled clock and frame duration."""
from pathlib import Path
import subprocess,tempfile,sys,unittest
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/"scripts/firmware"))
from prepare_patched_component import prepare
COMPONENT="espressif__brookesia_emulation_nes"

def exercise(component):
 text=(component/'src/nes_frame_task.cpp').read_text();start=text.index('bool Nes::frame_task()');end=text.index('\n    {\n        std::lock_guard lock(perf_mutex_);',start)
 function=text[start:end].replace('bool Nes::frame_task()', 'bool Probe::frame_task()').replace('using Clock = std::chrono::steady_clock;', 'using Clock = FakeClock;')+'\nreturn true;\n}\n'
 code=r'''
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cassert>
#include <memory>
#include <mutex>
constexpr uint32_t BROOKESIA_EMULATION_NES_FRAME_PERIOD_MS=16;
uint64_t now_ms=100;uint32_t step_ms=45;
auto get_current_time_ms(){return now_ms;}
struct FakeClock{static auto now(){return std::chrono::steady_clock::time_point{std::chrono::milliseconds(now_ms)};}};
struct Runtime{bool consume_display_backpressure(){return false;}};
struct FrameStepStats{bool drew_video=true;};
struct Probe{
 std::mutex mutex_;std::shared_ptr<Runtime>runtime_=std::make_shared<Runtime>();
 uint64_t next_frame_deadline_ms_=100;
 uint32_t frame_skip_remaining_=0,consecutive_frame_skip_count_=0,current_frame_skip_=0;
 bool skip_next_video_frame_=false;
 uint32_t get_auto_frame_skip_max(){return 2;}
 bool frame_step(bool draw,FrameStepStats*stats){now_ms+=step_ms;stats->drew_video=draw;return true;}
 bool frame_task();
};
'''+function+r'''
int main(){
 for(uint32_t duration:{1,10,20,45,100}){
  now_ms=100;step_ms=duration;Probe p;assert(p.frame_task());
  if(duration>32){assert(p.next_frame_deadline_ms_<=now_ms&&"overrun must not add a fresh full-frame idle wait");}
  else{assert(p.next_frame_deadline_ms_==116);}
 }
 now_ms=99;step_ms=10;Probe early;assert(early.frame_task());assert(now_ms==99&&early.next_frame_deadline_ms_==100);
}
'''
 with tempfile.TemporaryDirectory(prefix='nes-pacing-') as temp:
  p=Path(temp);(p/'test.cpp').write_text(code)
  subprocess.run(['c++','-std=c++23','-O2',str(p/'test.cpp'),'-o',str(p/'test')],check=True,capture_output=True,text=True)
  subprocess.run([str(p/'test')],check=True,capture_output=True,text=True)
class NesFramePacingTest(unittest.TestCase):
 def test_original_waits_an_extra_frame_after_overrun(self):
  with self.assertRaises(subprocess.CalledProcessError) as failure:exercise(ROOT/'firmware/managed_components'/COMPONENT)
  self.assertIn('fresh full-frame idle wait',failure.exception.stderr)
 def test_patched_normal_late_early_and_overrun_deadlines(self):
  with tempfile.TemporaryDirectory(prefix='nes-pacing-patched-') as temp:
   exercise(prepare(ROOT/'firmware/managed_components'/COMPONENT,ROOT/'firmware/patches'/COMPONENT/'0.8.2/manifest.json',Path(temp)/'nes'))
if __name__=='__main__':unittest.main()
