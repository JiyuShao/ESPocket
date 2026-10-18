"""Compile the production NES PCM dequeue/feed/release function against audio I/O."""
from pathlib import Path
import subprocess,sys,tempfile,unittest
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/firmware'))
from prepare_patched_component import prepare
COMPONENT='espressif__brookesia_emulation_nes'

def exercise(component, mode):
 text=(component/'src/private/nes_impl.hpp').read_text();start=text.index('    bool flush_audio_queue(');end=text.index('\nprivate:',start)
 function=text[start:end]
 code=r'''
#include <algorithm>
#include <atomic>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <cstring>
#include <functional>
#include <future>
#include <memory>
#include <mutex>
#include <span>
#include <string>
#include <thread>
#include <vector>
namespace dataflow{enum class AudioWriteResult{Written,DroppedQueueFull,DroppedNotActive,Closed,Error};}
constexpr unsigned BROOKESIA_EMULATION_NES_AUDIO_FEED_MAX_CHUNKS_PER_TICK=2;
constexpr unsigned BROOKESIA_EMULATION_NES_AUDIO_FEED_BUDGET_MS=2;
constexpr size_t NES_AUDIO_BATCH_MAX_FRAMES=4;
int get_current_time_ms(){return 0;}
int warnings=0;
#define BROOKESIA_LOGW(...) (++warnings)
struct Nes{struct AudioStepStats{uint32_t fed_chunks=0,fed_bytes=0,write_calls=0,elapsed_ms=0;};};
struct Buffer:std::vector<uint8_t>{using std::vector<uint8_t>::vector;};
struct Operation{
 using Result=dataflow::AudioWriteResult;
 std::vector<std::vector<uint8_t>> writes;
 Result result=Result::Written;bool delayed=false;
 std::mutex mutex;std::condition_variable cv;
 std::function<void(Result)> pending;std::span<const uint8_t> borrowed;
 Result write_borrowed(const std::string&,std::span<const uint8_t> bytes,std::function<void(Result)> cb,int){
  std::lock_guard lock(mutex);writes.emplace_back(bytes.begin(),bytes.end());
  if(result!=Result::Written){cb(result);return result;}
  if(delayed){pending=std::move(cb);borrowed=bytes;cv.notify_all();}else cb(result);
  return result;
 }
 void wait_borrow(size_t count=1){std::unique_lock lock(mutex);assert(cv.wait_for(lock,std::chrono::seconds(1),[&]{return !!pending && writes.size()==count;}));}
 void release(Result result){std::function<void(Result)> callback;{std::lock_guard lock(mutex);assert(std::equal(borrowed.begin(),borrowed.end(),writes.back().begin()));callback=std::move(pending);}callback(result);}
};
struct Probe{
 struct Chunk{Buffer data=Buffer(4);size_t size=0;};
 std::mutex audio_feed_mutex_;
 std::mutex audio_queue_mutex_;bool audio_started_=true,audio_queue_drop_logged_=false,audio_error_logged_=false;
 std::vector<Chunk> audio_queue_=std::vector<Chunk>(8);
 size_t audio_queue_head_=0,audio_queue_count_=0;
 Buffer audio_feed_buffer_=Buffer(16);
 std::shared_ptr<Operation> audio_operation_=std::make_shared<Operation>();
 std::string audio_output_name_="Speaker0";unsigned audio_drop_count_=0;
 void add(std::initializer_list<uint8_t> data){std::lock_guard lock(audio_queue_mutex_);assert(audio_queue_count_<8);auto& item=audio_queue_[(audio_queue_head_+audio_queue_count_)%8];std::copy(data.begin(),data.end(),item.data.begin());item.size=data.size();++audio_queue_count_;}
'''+function+r'''
};
int main(int argc,char**argv){
 const std::string mode=argv[1];
 if(mode=="partial"){
  Probe p;p.add({1,2,3,4});p.add({5,6});Nes::AudioStepStats stats;assert(p.flush_audio_queue(&stats));
  assert(p.audio_operation_->writes.size()==1&&"already queued PCM frames must share one bounded write");
  assert(p.audio_operation_->writes[0]==std::vector<uint8_t>({1,2,3,4,5,6}));
  assert(stats.fed_chunks==2&&stats.fed_bytes==6&&stats.write_calls==1&&p.audio_queue_count_==0&&warnings==0);
  Probe empty;assert(empty.flush_audio_queue(&stats)&&empty.audio_operation_->writes.empty());
 }else if(mode=="bounded-wrap"){
  Probe p;p.audio_queue_head_=6;for(int i=0;i<7;++i)p.add({uint8_t(i),uint8_t(i),uint8_t(i),uint8_t(i)});
  Nes::AudioStepStats stats;assert(p.flush_audio_queue(&stats));assert(p.audio_operation_->writes.size()==2);
  assert(p.audio_operation_->writes[0].size()==16&&p.audio_operation_->writes[1].size()==12);
  assert(stats.fed_chunks==7&&stats.fed_bytes==28&&stats.write_calls==2&&p.audio_queue_count_==0);
  for(size_t i=0;i<16;++i)assert(p.audio_operation_->writes[0][i]==i/4);
 }else if(mode=="late-release"){
  Probe p;p.add({1,2,3,4});p.add({5,6,7,8});p.audio_operation_->delayed=true;
  Nes::AudioStepStats stats;auto worker=std::async(std::launch::async,[&]{return p.flush_audio_queue(&stats);});
  p.audio_operation_->wait_borrow();assert(worker.wait_for(std::chrono::milliseconds(10))==std::future_status::timeout);
  // Producer may enqueue while its earlier PCM is borrowed, without overwriting it.
  p.add({9,10,11,12});p.audio_operation_->release(dataflow::AudioWriteResult::Closed);
  p.audio_operation_->wait_borrow(2);p.audio_operation_->release(dataflow::AudioWriteResult::Written);
  assert(worker.get());assert(stats.fed_chunks==1&&stats.fed_bytes==4&&stats.write_calls==1);
 }else if(mode=="failure"){
  for(auto result:{dataflow::AudioWriteResult::DroppedQueueFull,dataflow::AudioWriteResult::DroppedNotActive,dataflow::AudioWriteResult::Closed}){
   Probe p;p.add({1,2});p.add({3,4});p.audio_operation_->result=result;Nes::AudioStepStats stats;
   assert(p.flush_audio_queue(&stats)&&stats.fed_chunks==0&&stats.fed_bytes==0&&stats.write_calls==0);
   if(result==dataflow::AudioWriteResult::DroppedQueueFull)assert(p.audio_drop_count_==2);
  }
 }
}
'''
 with tempfile.TemporaryDirectory(prefix='nes-audio-batch-') as temp:
  p=Path(temp);(p/'test.cpp').write_text(code)
  subprocess.run(['c++','-std=c++23','-O2','-pthread',str(p/'test.cpp'),'-o',str(p/'test')],check=True,capture_output=True,text=True)
  subprocess.run([str(p/'test'),mode],check=True,capture_output=True,text=True,timeout=5)
class NesAudioBatchTest(unittest.TestCase):
 def test_original_queued_frames_make_separate_writes(self):
  with self.assertRaises(subprocess.CalledProcessError) as failure:exercise(ROOT/'firmware/managed_components'/COMPONENT,'partial')
  self.assertIn('queued PCM frames',failure.exception.stderr)
 def test_actual_feed_partial_wrap_late_release_and_failure(self):
  with tempfile.TemporaryDirectory(prefix='nes-batch-patched-') as temp:
   q=prepare(ROOT/'firmware/managed_components'/COMPONENT,ROOT/'firmware/patches'/COMPONENT/'0.8.2/manifest.json',Path(temp)/'nes')
   for mode in ('partial','bounded-wrap','late-release','failure'):
    with self.subTest(mode=mode):exercise(q,mode)
if __name__=='__main__':unittest.main()
