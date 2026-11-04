"""Bounded diagnostic events, actual Worker lifecycle, real stage spans and guard removal.

Host clocks/solver barriers do not measure ESP overhead, scheduling or visible FPS.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from test_water import ROOT, run

GUARD = '-DCONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST=1'
TIMER = {'esp_timer.h': '#pragma once\n#include <cstdint>\nint64_t esp_timer_get_time();\n'}


class WaterStageProbeTest(unittest.TestCase):
    def test_bounded_ring_saturation_binding_and_concurrent_snapshot(self):
        run(r'''
#include "water_stage_probe.hpp"
#include <atomic>
#include <cassert>
#include <limits>
#include <thread>
using namespace espocket::water::stage_probe;
std::atomic<uint64_t> clock_us{100};
int64_t esp_timer_get_time(){return clock_us.load();}
uint64_t clock_value(){return clock_us.load();}
int main(){
 Probe p(clock_value),other(clock_value);
 for(unsigned i=0;i<1000;++i)p.record(Stage::submitted,i);
 auto s=p.snapshot();assert(s.size==capacity&&s.overwritten==1000-capacity);
 assert(s.events[0].sequence==1001-capacity&&s.events[0].generation==1000-capacity);
 assert(s.events.back().sequence==1000&&s.totals[size_t(Stage::submitted)].count==1000);
 {Binding bind(p,23);{Span span(Stage::solver);clock_us=120;}
  {Binding nested(other,99);Span span(Stage::raster);clock_us=130;}
  {Span span(Stage::raster);clock_us=150;}}
 {Span unbound(Stage::solver);clock_us=160;}
 s=p.snapshot();assert(s.totals[size_t(Stage::solver)].count==1);
 assert(s.totals[size_t(Stage::solver)].duration_us==20);
 assert(s.totals[size_t(Stage::raster)].duration_us==20);
 assert(s.events[s.size-1].generation==23&&other.snapshot().events[0].generation==99);
 p.finish(Stage::pool_wait,23,200);s=p.snapshot();
 assert(s.events[s.size-1].duration_us==0&&(s.events[s.size-1].flags&clock_reversed));
 // Seed private arithmetic at the boundary rather than looping 2^64 events.
 constexpr auto max=std::numeric_limits<uint64_t>::max();
 p.state_.sequence=max-1;p.state_.overwritten=max;
 auto &total=p.state_.totals[size_t(Stage::solver)];total.count=max-1;total.duration_us=max-2;
 p.finish(Stage::solver,24,100);p.finish(Stage::solver,24,100);
 s=p.snapshot();assert(s.sequence==max&&s.overwritten==max);
 assert(s.totals[size_t(Stage::solver)].count==max&&s.totals[size_t(Stage::solver)].duration_us==max);
 assert(s.saturated_additions>0&&s.events.back().generation==24);
 p.state_.saturated_additions=max;p.record(Stage::solver,25);assert(p.snapshot().saturated_additions==max);
 Probe concurrent(clock_value);std::atomic<bool> done=false;
 std::thread reader([&]{while(!done){auto v=concurrent.snapshot();assert(v.size<=capacity);
  for(size_t i=1;i<v.size;++i)assert(v.events[i].sequence==v.events[i-1].sequence+1);}});
 std::thread writers[4];for(auto &thread:writers)thread=std::thread([&]{for(int i=0;i<1000;++i)concurrent.record(Stage::taken,1);});
 for(auto &thread:writers)thread.join();done=true;reader.join();
 s=concurrent.snapshot();assert(s.sequence==4000&&s.overwritten==4000-capacity&&s.totals[size_t(Stage::taken)].count==4000);
}
''', sources=('water_stage_probe.cpp',), extra_files=TIMER, flags=(GUARD, '-fno-access-control'))

    def test_actual_worker_coalescing_pool_wait_late_generation_pause_and_stop(self):
        fake = r'''#pragma once
#include <atomic>
#include <array>
#include <memory>
#include <mutex>
#include <condition_variable>
#include <cstdint>
namespace espocket::water {
struct Impulse{float x=0,y=0,vx=0,vy=0,burst=0;bool active=false;};
struct Gravity{float x_g=0,y_g=1;};
struct Frame{unsigned value=0;static auto create(){return std::make_shared<Frame>();}};
extern std::mutex gate_mutex;extern std::condition_variable gate_cv;
extern bool block_advance,entered;extern unsigned calls;
class Simulation{public:bool initialize(){return true;}
 bool advance(unsigned,const Impulse&,Frame &f,const std::atomic_bool &cancelled,Gravity){
  std::unique_lock lock(gate_mutex);entered=true;gate_cv.notify_all();gate_cv.wait(lock,[]{return !block_advance;});
  f.value=++calls;return !cancelled.load();
 }};
}
'''
        # This fake owns only the solver boundary; actual Worker thread, mutex,
        # single pending update, two slots and cancellation/generation code execute.
        code = r'''
#include "water_worker.hpp"
#include <cassert>
#include <chrono>
#include <thread>
using namespace espocket::water;
namespace espocket::water{std::mutex gate_mutex;std::condition_variable gate_cv;bool block_advance=false,entered=false;unsigned calls=0;}
int64_t esp_timer_get_time(){return std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();}
template<class F>void until(F f){auto end=std::chrono::steady_clock::now()+std::chrono::seconds(3);while(!f()){assert(std::chrono::steady_clock::now()<end);std::this_thread::sleep_for(std::chrono::milliseconds(1));}}
uint64_t count(const Worker&w,stage_probe::Stage s){return w.stage_snapshot().totals[size_t(s)].count;}
auto take(Worker&w){std::shared_ptr<const Frame> f;until([&]{f=w.take_frame();return bool(f);});return f;}
void block(){std::lock_guard lock(gate_mutex);entered=false;block_advance=true;}
void release(){std::lock_guard lock(gate_mutex);block_advance=false;gate_cv.notify_all();}
void await_enter(){until([]{std::lock_guard lock(gate_mutex);return entered;});}
int main(){using stage_probe::Stage;Worker w;assert(w.start());until([&]{return w.status()==Worker::Status::Ready;});
 block();w.submit(1000,{});await_enter();w.submit(1033,{});w.submit(1066,{});
 assert(count(w,Stage::submitted)==3&&count(w,Stage::coalesced)==1);release();
 until([&]{return count(w,Stage::published)==2;});auto first=take(w);
 w.submit(1099,{});auto second=take(w);assert(first.get()!=second.get());
 w.submit(1132,{});until([&]{return count(w,Stage::pool_wait_begin)>0;});
 const auto before=count(w,Stage::published);assert(before==3);
 first.reset();w.submit(1165,{});auto third=take(w);
 assert(count(w,Stage::pool_wait)>0&&count(w,Stage::coalesced)>=2);
 third.reset();second.reset();
 block();w.submit(1198,{});await_enter();
 std::thread pauser([&]{assert(w.pause());});until([&]{return count(w,Stage::pause_requested)==1;});release();pauser.join();
 assert(!w.take_frame()&&count(w,Stage::publish_rejected)==1);
 auto s=w.stage_snapshot();bool rejected=false;uint64_t old_generation=0;
 for(size_t i=0;i<s.size;++i)if(s.events[i].stage==Stage::publish_rejected){auto&e=s.events[i];old_generation=e.generation;
  rejected=(e.flags&stage_probe::generation_changed)&&(e.flags&stage_probe::cancelled)&&(e.flags&stage_probe::paused);}
 assert(rejected);w.submit(1231,{});assert(count(w,Stage::submit_rejected)==1);
 w.cancel_input();assert(count(w,Stage::input_cancelled)==1);assert(w.resume());
 w.submit(60000,{});auto fresh=take(w);fresh.reset();s=w.stage_snapshot();
 assert(s.events[s.size-1].stage==Stage::taken&&s.events[s.size-1].generation!=old_generation);
 block();w.submit(60033,{});await_enter();std::thread stopper([&]{assert(w.stop());});
 until([&]{return count(w,Stage::stop_requested)==1;});release();stopper.join();
 assert(w.status()==Worker::Status::Stopped&&!w.take_frame()&&count(w,Stage::stopped)==1);
 assert(count(w,Stage::publish_rejected)==2);w.submit(60066,{});assert(count(w,Stage::submit_rejected)==2);
 assert(w.start());until([&]{return w.status()==Worker::Status::Ready;});w.submit(1000,{});fresh=take(w);fresh.reset();assert(w.stop());
 assert(count(w,Stage::stopped)==2&&w.stage_snapshot().size<=stage_probe::capacity);
}
'''
        # Only the solver boundary header precedes the real private Worker headers.
        with tempfile.TemporaryDirectory(prefix='water-probe-solver-') as d:
            header = Path(d)/'espocket/water_simulation.hpp'
            header.parent.mkdir(); header.write_text(fake)
            (Path(d)/'esp_timer.h').write_text(TIMER['esp_timer.h'])
            cpp, binary = Path(d)/'test.cpp', Path(d)/'test'
            cpp.write_text(code)
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', '-Wall', '-Wextra', '-Werror',
                            '-pthread', GUARD, '-I'+d, '-I'+str(ROOT/'src'), str(cpp),
                            str(ROOT/'src/water_worker.cpp'), str(ROOT/'src/water_stage_probe.cpp'),
                            '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=45)

    def test_real_solver_and_raster_spans_preserve_fingerprint_and_pixels(self):
        run(r'''
#include "water_stage_probe.hpp"
#include "espocket/water_simulation.hpp"
#include <cassert>
using namespace espocket::water;
int64_t ticks=0;int64_t esp_timer_get_time(){return ticks+=10;}
int main(){Simulation measured,plain;assert(measured.initialize()&&plain.initialize());
 auto a=Frame::create(),b=Frame::create();std::atomic_bool cancel=false;stage_probe::Probe probe;
 for(unsigned i=0;i<8;++i){
  {stage_probe::Binding binding(probe,7);assert(measured.advance(33,{},*a,cancel));}
  assert(plain.advance(33,{},*b,cancel));
  assert(measured.diagnostics().fingerprint==plain.diagnostics().fingerprint);
  for(size_t p=0;p<a->pixels.size();++p)assert(a->pixels[p]==b->pixels[p]);
 }
 auto s=probe.snapshot();assert(s.totals[size_t(stage_probe::Stage::solver)].count==8);
 assert(s.totals[size_t(stage_probe::Stage::raster)].count==8);
 assert(s.totals[size_t(stage_probe::Stage::solver)].duration_us==80);
 assert(s.totals[size_t(stage_probe::Stage::raster)].maximum_us==10);
 cancel=true;{stage_probe::Binding binding(probe,8);assert(!measured.advance(33,{},*a,cancel));}
 assert(probe.snapshot().sequence==16); // cancelled before entry performs no stage
}
''', sources=('water_simulation.cpp', 'water_stage_probe.cpp'), extra_files=TIMER, flags=(GUARD,))

    def test_guard_reads_sdkconfig_before_its_condition(self):
        # Host compilation of the ESP configuration boundary, not an Xtensa build.
        with tempfile.TemporaryDirectory(prefix='water-probe-sdkconfig-') as d:
            temp = Path(d)
            (temp/'sdkconfig.h').write_text('#define CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST 1\n')
            (temp/'esp_timer.h').write_text(TIMER['esp_timer.h'])
            obj = temp/'enabled.o'
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', '-Wall', '-Wextra', '-Werror',
                            '-DESP_PLATFORM', '-I'+d, '-c', str(ROOT/'src/water_stage_probe.cpp'),
                            '-o', str(obj)], check=True)
            symbols = subprocess.check_output(['nm', '-C', str(obj)], text=True)
            self.assertIn('stage_probe::Probe::record', symbols)

    def test_guard_off_removes_symbols_and_cmake_source(self):
        compiler = os.environ.get('CXX', 'clang++')
        with tempfile.TemporaryDirectory(prefix='water-probe-off-') as d:
            temp = Path(d)
            for guard in ((), ('-DCONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST=0',)):
                for index, name in enumerate(('water_simulation.cpp', 'water_worker.cpp', 'water_stage_probe.cpp')):
                    obj = temp/('off'+str(len(guard))+'-'+str(index)+'.o')
                    subprocess.run([compiler, '-std=c++23', '-Wall', '-Wextra', '-Werror', '-pthread',
                                    '-I'+str(ROOT/'include'), '-I'+str(ROOT/'src'), *guard,
                                    '-c', str(ROOT/'src'/name), '-o', str(obj)], check=True)
                    symbols = subprocess.check_output(['nm', '-C', str(obj)], text=True)
                    self.assertNotIn('stage_probe', symbols)
            # Check the actual component CMake graph with only IDF registration
            # supplied; no SDK, target compile or complete firmware build claim.
            (temp/'stub.cpp').write_text('int water_probe_cmake_stub;\n')
            (temp/'CMakeLists.txt').write_text('''cmake_minimum_required(VERSION 3.20)
project(water_probe_graph CXX)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
function(idf_component_register)
 add_library(water_component STATIC "${CMAKE_SOURCE_DIR}/stub.cpp")
 set(COMPONENT_LIB water_component PARENT_SCOPE)
endfunction()
add_subdirectory("'''+str(ROOT)+'''" water)
''')
            for enabled in ('OFF', 'ON'):
                build = temp/enabled
                subprocess.run(['cmake', '-S', str(temp), '-B', str(build),
                                '-DCONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST='+enabled],
                               check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                commands = (build/'compile_commands.json').read_text()
                self.assertEqual('water_stage_probe.cpp' in commands, enabled=='ON')


if __name__ == '__main__':
    unittest.main()
