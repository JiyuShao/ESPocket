"""Compile real NES scheduled callbacks and Owner controls against a blocking Runtime.

Scheduler/HAL boundaries are deterministic substitutes; cancellation deliberately
returns before an active callback. No implementation of epoch or NES controls is
copied into the fixture.
"""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/firmware'))
from prepare_patched_component import prepare

COMPONENT = 'espressif__brookesia_emulation_nes'


def extract(text, signature):
    start = text.index(signature)
    end = text.index('{', start) + 1
    depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def exercise(component, directory):
    impl = (component / 'src/private/nes_impl.hpp').read_text()
    header = (component / 'include/brookesia/emulation_nes/emulation_nes.hpp').read_text()
    frame = (component / 'src/nes_frame_task.cpp').read_text()
    audio = (component / 'src/nes_audio_task.cpp').read_text()
    rom = (component / 'src/nes_rom.cpp').read_text()
    epoch = extract(impl, 'class Nes::CallbackEpoch') + ';'
    stats = header[header.index('    struct FrameStepStats'):header.index('    class Runtime;')]
    members = header[header.index('    // Owner control transactions'):header.index('\n};')]
    declarations = '''
class Runtime; class CallbackEpoch;
bool start_frame_task_locked();bool start_audio_task_locked();
void take_task_ids_locked(std::vector<lib_utils::TaskScheduler::TaskId>&);
void cancel_and_wait_task_ids(const std::vector<lib_utils::TaskScheduler::TaskId>&);
bool frame_task();bool audio_task();bool frame_step(bool,FrameStepStats*);bool audio_step(AudioStepStats*);
std::expected<void,std::string> load(Config);std::expected<void,std::string> start();
std::expected<void,std::string> pause();std::expected<void,std::string> stop();
'''
    functions = '\n'.join(extract(frame, signature) for signature in (
        'bool Nes::start_frame_task_locked()', 'bool Nes::start_audio_task_locked()',
        'void Nes::take_task_ids_locked', 'void Nes::cancel_and_wait_task_ids', 'bool Nes::frame_task()'))
    functions += '\n' + '\n'.join(extract(audio, signature) for signature in (
        'bool Nes::audio_task()', 'bool Nes::frame_step', 'bool Nes::audio_step'))
    functions += '\n' + '\n'.join(extract(rom, 'std::expected<void, std::string> Nes::' + name) for name in ('load(', 'start()', 'pause()', 'stop()'))
    perf = extract(impl, '    struct PerfSnapshot') + ';'
    code = r'''
#include <algorithm>
#include <atomic>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <expected>
#include <functional>
#include <future>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <vector>
#define BROOKESIA_CHECK_NULL_RETURN(x,r,...) if(!(x))return r
#define BROOKESIA_CHECK_FALSE_RETURN(x,r,...) if(!(x))return r
#define BROOKESIA_LOG_TRACE_GUARD_WITH_THIS(...)
#define BROOKESIA_LOGD(...)
#define BROOKESIA_LOGI(...)
#define BROOKESIA_LOGW(...)
#define BROOKESIA_LOGE(...)
#define BROOKESIA_EMULATION_NES_BASE_FRAME_SKIP 0
#define BROOKESIA_EMULATION_NES_FRAME_INTERVAL_MS 1
#define BROOKESIA_EMULATION_NES_FRAME_PERIOD_MS 16
#define BROOKESIA_EMULATION_NES_PERF_LOG_INTERVAL_MS 0
#define BROOKESIA_DESCRIBE_ENUM_TO_STR(...) "fixture"
constexpr int NES_AUDIO_FEED_INTERVAL_MS=4;
constexpr int NES_FRAME_TASK_GROUP=0,NES_AUDIO_TASK_GROUP=1;
uint32_t get_auto_frame_skip_max(){return 2;}
int64_t get_current_time_ms(){return std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();}
namespace lib_utils {
struct ThreadConfig {std::string name;int core_id=0,priority=0;bool stack_in_ext=false;static ThreadConfig get_current_config(){return {};}};
struct TaskScheduler {
 using TaskId=uint64_t;std::vector<std::function<bool()>> tasks;std::atomic<int> canceled=0;
 bool is_running(){return true;}
 bool post_periodic(std::function<bool()> f,int,TaskId *id,int){tasks.push_back(f);*id=tasks.size();return true;}
 void cancel(TaskId){++canceled;}
};using TaskSchedulerTaskId=TaskScheduler::TaskId;
}
class Nes {
public:
 enum class State{Idle,Loaded,Running,Paused,Stopped,Error};enum class AudioMode{Disabled,Enabled};enum class VideoMode{Fit};
 struct Config{std::string save_path;};
''' + stats + declarations + members + r'''
 std::shared_ptr<lib_utils::TaskScheduler> scheduler=std::make_shared<lib_utils::TaskScheduler>();
 auto get_task_scheduler(){return scheduler;}
 std::atomic<int> errors=0;
 void set_state(State s){state_=s;}void publish_error(const std::string&){++errors;}
};
''' + epoch + r'''
struct Block {
 std::mutex mutex;std::condition_variable cv;bool entered=false,released=false;
 void arrive(){std::unique_lock lock(mutex);entered=true;cv.notify_all();cv.wait(lock,[&]{return released;});}
 void wait(){std::unique_lock lock(mutex);assert(cv.wait_for(lock,std::chrono::seconds(2),[&]{return entered;}));}
 void release(){std::lock_guard lock(mutex);released=true;cv.notify_all();}
};
class Nes::Runtime {
public:
''' + perf + r'''
 Block frame,audio;std::atomic<int> frames=0,feeds=0,unloads=0;bool fail=false,audio_enabled=false;
 std::function<void()> hook;
 bool step_frame(bool draw,FrameStepStats *stats){++frames;if(hook)hook();frame.arrive();stats->drew_video=draw;return !fail;}
 bool flush_audio_queue(AudioStepStats *stats){++feeds;audio.arrive();stats->fed_chunks=1;return true;}
 bool consume_display_backpressure(){return false;}PerfSnapshot get_perf_snapshot(){return {};}
 bool is_audio_started(){return audio_enabled;}
 void unload(){++unloads;}std::expected<void,std::string> load(const Config&){return {};}
};
''' + functions + r'''
int main(){
 // A real frame callback remains active after scheduler cancellation. A second
 // Owner transaction cannot replace/reset state until its complete wrapper exits.
 Nes n;n.runtime_=std::make_shared<Nes::Runtime>();n.state_=Nes::State::Loaded;
 n.runtime_->fail=true;assert(n.start());auto old=n.scheduler->tasks.back();
 auto running=std::async(std::launch::async,[&]{return old();});n.runtime_->frame.wait();
 auto stopping=std::async(std::launch::async,[&]{return n.stop();});
 while(n.scheduler->canceled==0)std::this_thread::yield();
 assert(stopping.wait_for(std::chrono::milliseconds(20))==std::future_status::timeout);
 assert(n.runtime_->unloads==0);
 auto loading=std::async(std::launch::async,[&]{assert(n.load({}));return n.start();});
 assert(loading.wait_for(std::chrono::milliseconds(20))==std::future_status::timeout);
 n.runtime_->frame.release();assert(!running.get());assert(stopping.get()&&loading.get());
 assert(n.state_==Nes::State::Running&&n.errors==0&&n.frame_count_since_log_==0);
 auto frames=n.runtime_->frames.load();assert(!old()&&n.runtime_->frames==frames);
 assert(n.stop());
 // Audio callbacks must include post-flush perf updates in their lifetime fence.
 Nes a;a.runtime_=std::make_shared<Nes::Runtime>();a.runtime_->audio_enabled=true;a.state_=Nes::State::Loaded;
 assert(a.start());auto audio=a.scheduler->tasks.front();auto late_frame=a.scheduler->tasks.back();
 auto feed=std::async(std::launch::async,[&]{return audio();});a.runtime_->audio.wait();
 auto pause=std::async(std::launch::async,[&]{return a.pause();});
 while(a.scheduler->canceled==0)std::this_thread::yield();
 assert(pause.wait_for(std::chrono::milliseconds(20))==std::future_status::timeout);
 a.runtime_->audio.release();assert(feed.get()&&pause.get());assert(a.audio_chunks_since_log_==1);
 assert(a.start());assert(a.audio_chunks_since_log_==0);assert(!audio()&&!late_frame());assert(a.stop());
 // Synchronous controls issued from the actual frame callback reject before
 // acquiring control_mutex_ or attempting to wait for themselves.
 Nes r;r.runtime_=std::make_shared<Nes::Runtime>();r.state_=Nes::State::Loaded;
 r.runtime_->hook=[&]{assert(!r.stop()&&!r.pause()&&!r.load({})&&!r.start());};
 r.runtime_->frame.release();assert(r.start());assert(r.scheduler->tasks.back()());assert(r.stop());
 // Canceled callbacks can outlive their Nes object without dereferencing this.
 auto gone=std::make_unique<Nes>();gone->runtime_=std::make_shared<Nes::Runtime>();gone->state_=Nes::State::Loaded;
 assert(gone->start());auto stale=gone->scheduler->tasks.back();assert(gone->stop());gone.reset();assert(!stale());
}
'''
    source = directory / 'callback.cpp'
    source.write_text(code)
    binary = directory / 'callback'
    subprocess.run(['c++', '-std=c++23', '-O1', '-g', '-fsanitize=address', '-fno-omit-frame-pointer', '-pthread', str(source), '-o', str(binary)], check=True, capture_output=True, text=True)
    subprocess.run([str(binary)], check=True, capture_output=True, text=True, timeout=10)


class NesCallbackShutdownTest(unittest.TestCase):
    def test_real_scheduled_callbacks_drain_before_stop_reload_and_restart(self):
        with tempfile.TemporaryDirectory(prefix='nes-callback-shutdown-') as temp:
            directory = Path(temp)
            component = prepare(ROOT / 'firmware/managed_components' / COMPONENT,
                                ROOT / 'firmware/patches' / COMPONENT / '0.8.2/manifest.json', directory / 'nes')
            exercise(component, directory)


if __name__ == '__main__':
    unittest.main()
