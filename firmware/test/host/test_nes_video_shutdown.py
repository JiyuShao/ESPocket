"""ASan real Runtime frame/unload code while conversion and HAL borrow are blocked."""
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


def exercise(component, directory, mode):
    text = (component / 'src/private/nes_impl.hpp').read_text()
    heap = extract(text, 'class HeapBuffer') + ';'
    functions = '\n'.join(extract(text, name) for name in (
        '    void unload()', '    bool step_frame(', '    void unload_locked()',
        '    bool wait_for_present_buffers_idle()'))
    code = r'''
#include <algorithm>
#include <array>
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
#include <optional>
#include <span>
#include <string>
#include <string_view>
#include <thread>
#include <vector>
#define BROOKESIA_LOGW(...)
constexpr int BROOKESIA_EMULATION_NES_DRAW_TIMEOUT_MS=0,NES_PRESENT_DRAIN_EXTRA_TIMEOUT_MS=5,RGB565_BYTES_PER_PIXEL=2;
int64_t get_current_time_ms(){return std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();}
using OwnedBuffer=std::unique_ptr<uint8_t[]>;
std::expected<OwnedBuffer,std::string> allocate_buffer(size_t n,std::string_view){return std::make_unique<uint8_t[]>(n);}
''' + heap + r'''
struct Block {
 std::mutex mutex;std::condition_variable cv;bool entered=false,released=false;
 void arrive(){std::unique_lock lock(mutex);entered=true;cv.notify_all();cv.wait(lock,[&]{return released;});}
 void wait(){std::unique_lock lock(mutex);assert(cv.wait_for(lock,std::chrono::seconds(2),[&]{return entered;}));}
 void release(){std::lock_guard lock(mutex);released=true;cv.notify_all();}
};
namespace Nes {struct FrameStepStats{bool drew_video=false;uint32_t emulate_ms=0,convert_ms=0,present_ms=0;};}
namespace dataflow {
enum class VisualPixelFormat{RGB565};
enum class VisualPresentResult{Presented,DroppedNotActive,DroppedInvalidFrame,DroppedQueueFull,Error};
enum class VisualPresentSubmitState{Queued,DroppedNotActive,DroppedInvalidFrame,Error};
struct VisualFrameInfo {uint32_t x,y,width,height;VisualPixelFormat pixel_format;};
struct VisualBufferView {std::span<uint8_t> data;size_t stride_bytes;};
struct Submit {VisualPresentSubmitState state;};
struct VisualOperation {
 uint8_t output[8]{};std::span<const uint8_t> borrowed;std::function<void(uint32_t,VisualPresentResult)> completion;
 VisualPresentResult present_buffer_frame_sync(const std::string&,VisualFrameInfo&,std::function<bool(VisualBufferView&)> writer){VisualBufferView view{output,4};assert(writer(view));return VisualPresentResult::Presented;}
 Submit present_frame_async(const std::string&,VisualFrameInfo&,std::span<const uint8_t> bytes,std::function<void(uint32_t,VisualPresentResult)> callback,int){borrowed=bytes;completion=callback;return {VisualPresentSubmitState::Queued};}
};
}
void nes_setvidbuf(uint8_t*){}void input_update(int,int){}void nes_emulate(bool){}int gamepad_to_nes_buttons(int){return 0;}
class Runtime:public std::enable_shared_from_this<Runtime>{
public:
 std::mutex frame_mutex_,runtime_mutex_,emulator_mutex_,gamepad_mutex_,present_mutex_;
 std::condition_variable present_cv_;Block converting;bool block_convert=false;
 int *nes_=reinterpret_cast<int*>(1);int gamepad_state_=0;
 uint32_t output_x_=0,output_y_=0,render_width_=2,render_height_=2;
 bool output_is_buffer_=true;std::string output_name_="Panel";
 std::shared_ptr<dataflow::VisualOperation> visual_operation_=std::make_shared<dataflow::VisualOperation>();
 std::array<HeapBuffer,2> nes_vidbufs_;size_t nes_vidbuf_index_=0;
 struct PresentBuffer{HeapBuffer data;bool busy=false;};std::array<PresentBuffer,1> present_buffers_;
 std::vector<uint16_t>palette_{1,2},x_src_map_{0,1},row_src_offset_map_{0,2};
 OwnedBuffer rom_buffer_;size_t rom_size_=0;
 Runtime(){for(auto &b:nes_vidbufs_){assert(b.resize(8,"vid"));b.data()[0]=42;}assert(present_buffers_[0].data.resize(8,"present"));}
 void enqueue_audio_frame(){}void stop_audio(){}void shutdown_emulator(){nes_=nullptr;}
 void release_display(){}void clear_present_buffers(){for(auto &b:present_buffers_)b.data.clear();}
 std::optional<size_t>reserve_present_buffer(size_t){std::lock_guard lock(present_mutex_);present_buffers_[0].busy=true;return 0;}
 void release_present_buffer(size_t i,dataflow::VisualPresentResult){std::lock_guard lock(present_mutex_);present_buffers_[i].busy=false;present_cv_.notify_all();}
 void convert_frame_to(const uint8_t *input,uint8_t *output,size_t){
  if(block_convert)converting.arrive();
  volatile auto pixel=input[0];assert(pixel==42);output[0]=pixel;
  volatile auto palette=palette_[0];assert(palette==1);
 }
''' + functions + r'''
};
int main(int argc,char **argv){
 assert(argc==2);std::string mode=argv[1];auto runtime=std::make_shared<Runtime>();Nes::FrameStepStats stats;
 if(mode=="convert"){
  runtime->block_convert=true;
  auto step=std::async(std::launch::async,[&]{return runtime->step_frame(true,&stats);});runtime->converting.wait();
  auto unload=std::async(std::launch::async,[&]{runtime->unload();});
  // Original unload can free the raw source/palette during conversion.
  std::this_thread::sleep_for(std::chrono::milliseconds(30));
  runtime->converting.release();assert(step.get());unload.get();
 }else{
  runtime->output_is_buffer_=false;auto operation=runtime->visual_operation_;
  assert(runtime->step_frame(true,&stats));assert(operation->borrowed[0]==42);
  auto unload=std::async(std::launch::async,[&]{runtime->unload();});
  // Exceed the production drain diagnostic deadline; borrowing is still valid.
  std::this_thread::sleep_for(std::chrono::milliseconds(30));
  volatile auto sample=operation->borrowed[0];assert(sample==42);
  assert(unload.wait_for(std::chrono::milliseconds(10))==std::future_status::timeout);
  operation->completion(1,dataflow::VisualPresentResult::Presented);unload.get();
 }
 assert(runtime->nes_==nullptr&&runtime->nes_vidbufs_[0].empty()&&runtime->present_buffers_[0].data.empty());
}
'''
    source = directory / 'video.cpp'
    source.write_text(code)
    binary = directory / 'video'
    subprocess.run(['c++', '-std=c++23', '-O1', '-g', '-fsanitize=address', '-fno-omit-frame-pointer', '-pthread', str(source), '-o', str(binary)], check=True, capture_output=True, text=True)
    subprocess.run([str(binary), mode], check=True, capture_output=True, text=True, timeout=10)


class NesVideoShutdownTest(unittest.TestCase):
    def test_original_buffer_conversion_and_late_panel_release_are_unsafe(self):
        for mode in ('convert', 'panel'):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory(prefix='nes-video-red-') as temp:
                with self.assertRaises(subprocess.CalledProcessError) as failure:
                    exercise(ROOT / 'firmware/managed_components' / COMPONENT, Path(temp), mode)
                self.assertIn('heap-use-after-free', failure.exception.stderr)

    def test_actual_frame_and_present_release_fence_precedes_cleanup(self):
        with tempfile.TemporaryDirectory(prefix='nes-video-green-') as temp:
            directory = Path(temp)
            component = prepare(ROOT / 'firmware/managed_components' / COMPONENT,
                                ROOT / 'firmware/patches' / COMPONENT / '0.8.2/manifest.json', directory / 'nes')
            for mode in ('convert', 'panel'):
                with self.subTest(mode=mode):
                    exercise(component, directory, mode)


if __name__ == '__main__':
    unittest.main()
