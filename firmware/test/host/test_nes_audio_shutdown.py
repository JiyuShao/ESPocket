"""ASan the real HeapBuffer + PCM flush + stop against an in-flight HAL read."""
from pathlib import Path
import subprocess,sys,tempfile,unittest
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/firmware'))
from prepare_patched_component import prepare
COMPONENT='espressif__brookesia_emulation_nes'

def exercise(component, directory):
 text=(component/'src/private/nes_impl.hpp').read_text()
 def extract(signature):
  start=text.index(signature);end=text.index('{',start)+1;depth=1
  while depth:depth+=(text[end]=='{')-(text[end]=='}');end+=1
  return text[start:end]
 heap=extract('class HeapBuffer')+';';stop=extract('    void stop_audio()')
 script=(ROOT/'firmware/test/host/test_nes_audio_batch.py').read_text()
 script=script.replace('struct Buffer:std::vector<uint8_t>{using std::vector<uint8_t>::vector;};',r'''
using OwnedBuffer=std::unique_ptr<uint8_t[]>;
std::expected<OwnedBuffer,std::string> allocate_buffer(size_t bytes,std::string_view){return std::make_unique<uint8_t[]>(bytes);}
'''+heap+r'''
struct Buffer:HeapBuffer{explicit Buffer(size_t bytes=0){resize(bytes,"fixture");}};
''').replace('item.data.begin()','item.data.data()').replace('#include <future>','#include <future>\n#include <expected>')
 script=script.replace(' void wait_borrow(size_t count=1)',r'''
 std::atomic<bool> closed=false;
 void close(){closed=true;}
 void wait_borrow(size_t count=1)''')
 script=script.replace('std::string audio_output_name_="Speaker0";unsigned audio_drop_count_=0;', 'std::string audio_output_name_="Speaker0";size_t audio_chunk_bytes_=4;unsigned audio_drop_count_=0;')
 script=script.replace("'''+function+r'''", "'''+function+"+repr(stop)+"+r'''")
 script=script.replace(' if(mode=="partial"){',r'''
 if(mode=="shutdown"){
  Probe p;p.add({1,2,3,4});p.audio_operation_->delayed=true;auto operation=p.audio_operation_;
  Nes::AudioStepStats first_stats,late_stats;
  auto first=std::async(std::launch::async,[&]{return p.flush_audio_queue(&first_stats);});
  operation->wait_borrow();
  auto stop=std::async(std::launch::async,[&]{p.stop_audio();});
  // A canceled task handle may already be gone. Stop still must wait for HAL.
  std::this_thread::sleep_for(std::chrono::milliseconds(10));
  // Reading the borrowed bytes after Stop has entered catches the original UAF.
  volatile uint8_t sample=operation->borrowed[0];assert(sample==1);
  assert(stop.wait_for(std::chrono::milliseconds(10))==std::future_status::timeout);
  operation->release(dataflow::AudioWriteResult::Written);
  assert(first.get());stop.get();assert(operation->closed&&!p.audio_started_&&p.audio_feed_buffer_.empty());
  // A late scheduled invocation cannot write after the actual stop fence.
  assert(p.flush_audio_queue(&late_stats)&&late_stats.fed_chunks==0&&operation->writes.size()==1);
 }else if(mode=="concurrent-flush"){
  Probe p;p.add({1,2});p.audio_operation_->delayed=true;auto operation=p.audio_operation_;
  Nes::AudioStepStats first_stats,second_stats;
  auto first=std::async(std::launch::async,[&]{return p.flush_audio_queue(&first_stats);});operation->wait_borrow();
  auto second=std::async(std::launch::async,[&]{return p.flush_audio_queue(&second_stats);});
  p.add({3,4});assert(second.wait_for(std::chrono::milliseconds(10))==std::future_status::timeout);
  operation->release(dataflow::AudioWriteResult::Written);operation->wait_borrow(2);
  operation->release(dataflow::AudioWriteResult::Written);assert(first.get()&&second.get());
  assert(first_stats.fed_chunks+second_stats.fed_chunks==2);
 }else if(mode=="partial"){''')
 script=script.replace("'-O2','-pthread'", "'-O1','-g','-fsanitize=address','-fno-omit-frame-pointer','-pthread'")
 script=script.replace("with tempfile.TemporaryDirectory(prefix='nes-audio-batch-') as temp:","if True:\n  temp="+repr(str(directory)))
 space={'__name__':'nes_shutdown_fixture','__file__':str(ROOT/'firmware/test/host/test_nes_audio_batch.py')}
 exec(compile(script,'nes_shutdown_fixture','exec'),space)
 for mode in ('shutdown','concurrent-flush'):space['exercise'](component,mode)

class NesAudioShutdownTest(unittest.TestCase):
 def test_original_stop_frees_pcm_still_borrowed_by_hal(self):
  with tempfile.TemporaryDirectory(prefix='nes-audio-stop-red-') as temp:
   with self.assertRaises(subprocess.CalledProcessError) as failure:exercise(ROOT/'firmware/managed_components'/COMPONENT,Path(temp))
   self.assertIn('heap-use-after-free',failure.exception.stderr)
 def test_actual_stop_and_concurrent_flush_wait_for_hal_release(self):
  with tempfile.TemporaryDirectory(prefix='nes-audio-stop-green-') as temp:
   q=prepare(ROOT/'firmware/managed_components'/COMPONENT,ROOT/'firmware/patches'/COMPONENT/'0.8.2/manifest.json',Path(temp)/'nes')
   exercise(q,Path(temp))
if __name__=='__main__':unittest.main()
