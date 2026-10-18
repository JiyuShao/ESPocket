"""Production PCM adapter against the public Audio Owner boundary."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
OWNER = Path(__file__).resolve().parents[1]


class PcmEffectTest(unittest.TestCase):
    def test_flash_borrow_admission_and_owned_cleanup(self):
        header = (OWNER / 'include/espocket/pcm_effect.hpp').read_text()
        source = (OWNER / 'src/pcm_effect.cpp').read_text()
        code = r'''
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cstdint>
#include <expected>
#include <functional>
#include <memory>
#include <optional>
#include <span>
#include <string>
#include <string_view>
#include <vector>
int64_t now=1'000'000;int64_t esp_timer_get_time(){return now;}
namespace esp_brookesia::service {
struct RawBuffer {const void*data;size_t bytes;RawBuffer(const void*p,size_t n):data(p),bytes(n){}};
enum class AudioWriteResult {Written,Error};
struct AudioStreamConfig {struct General {int channels,sample_bits,sample_rate,frame_duration;}general;size_t queue_size_bytes;};
inline int playback_refs=0;
struct ServiceBinding {bool valid=false,playback=false;bool is_valid(){return valid;}void release(){if(valid&&playback)--playback_refs;valid=false;}};
struct ServiceManager {static ServiceManager&get_instance(){static ServiceManager m;return m;}ServiceBinding bind(std::string_view name){bool p=name=="AudioPlayback";if(p)++playback_refs;return {true,p};}};
struct AudioDecoder {
 static AudioDecoder*get_instance(int){static AudioDecoder d;return &d;}
 struct Output {std::string name="Speaker0",role="speaker";};std::vector<Output>get_outputs(){return {{}};}
 struct Source {std::string name,role;std::vector<std::string>preferred_outputs;int priority;};
 int created=0,destroyed=0,global_stops=0;bool busy=false,fail_open=false,fail_write=false,throw_write=false;
 std::string active,name;RawBuffer input{nullptr,0};std::function<void(AudioWriteResult)>release;
 std::expected<uint32_t,std::string>register_source(Source s){assert(s.priority<0);name=s.name;return ++created;}
 std::expected<void,std::string>request_output(uint32_t,std::string_view){return {};}
 std::expected<void,std::string>set_active_source(std::string_view,std::string_view s){if(busy)return std::unexpected("busy");active=s;return {};} 
 std::expected<std::string,std::string>get_active_source(std::string_view){return active;}
 std::expected<void,std::string>open_stream(uint32_t,std::string_view,const AudioStreamConfig&c){assert(c.queue_size_bytes>0 && c.queue_size_bytes<=96000 && c.general.channels==1 && c.general.sample_rate==16000);if(fail_open)return std::unexpected("open");return {};}
 AudioWriteResult write_stream_borrowed(uint32_t,std::string_view,RawBuffer b,std::function<void(AudioWriteResult)>cb,int timeout){assert(timeout==0);if(throw_write)throw std::bad_alloc{};input=b;release=cb;if(fail_write){cb(AudioWriteResult::Error);return AudioWriteResult::Error;}return AudioWriteResult::Written;}
 std::expected<void,std::string>close_stream(uint32_t,std::string_view){if(release){auto cb=std::move(release);cb(AudioWriteResult::Error);}return {};}
 std::expected<void,std::string>release_output(uint32_t,std::string_view){if(active==name)active="";return {};}
 std::expected<void,std::string>unregister_source(uint32_t){++destroyed;return {};}
};
namespace helper {
struct Timeout{Timeout(int){}};
struct AudioPlayback {enum class FunctionId {GetMute};static inline bool available=true,running=true;static inline std::optional<bool>muted=false;
 static bool is_available(){return available;}static bool is_running(){return available&&(running||playback_refs>0);}template<class T>static std::expected<T,std::string>call_function_sync(FunctionId,Timeout){if(!muted)return std::unexpected("unknown mute");return *muted;}
};}
}
''' + header[header.index('namespace espocket {'):] + source[source.index('namespace espocket {'):] + r'''
int main(){
 using namespace espocket;using namespace esp_brookesia::service;using P=helper::AudioPlayback;
 static const int16_t pcm[15000]={1,2,3,4};auto*d=AudioDecoder::get_instance(0);PcmEffect effect("pet");
 P::available=false;assert(!effect.play(pcm));assert(!d->created);P::available=true;
 P::muted=true;assert(!effect.play(pcm));assert(!d->created);P::muted.reset();assert(!effect.play(pcm));
 P::muted=false;d->busy=true;d->active="chat";assert(!effect.play(pcm));assert(d->created==d->destroyed && d->active=="chat");
 d->busy=false;d->fail_open=true;assert(!effect.play(pcm));assert(d->created==d->destroyed);
 d->fail_open=false;assert(effect.play(pcm));assert(d->input.data==pcm && d->input.bytes==30000); // Direct immutable Flash borrow.
 assert(!effect.play(pcm));auto cb=std::move(d->release);cb(AudioWriteResult::Written);effect.poll();assert(d->created==d->destroyed+1);
 now+=1'037'499;effect.poll();assert(d->created==d->destroyed+1);++now;effect.poll();assert(d->created==d->destroyed);
 assert(effect.play(pcm));auto late=d->release;effect.close();assert(d->created==d->destroyed);
 assert(effect.play(pcm));late(AudioWriteResult::Written);effect.poll();assert(d->created==d->destroyed+1);
 d->active="chat";effect.poll();assert(d->created==d->destroyed && d->active=="chat");
 assert(effect.play(pcm));now+=2'000'001;effect.poll();assert(d->created==d->destroyed);
 d->throw_write=true;assert(!effect.play(pcm));assert(d->created==d->destroyed);d->throw_write=false;
 d->fail_write=true;assert(!effect.play(pcm));assert(d->created==d->destroyed);
 static const int16_t oversized[48001]={};assert(!effect.play(oversized));assert(!effect.play({}));
 d->fail_write=false;
 // A full 2.625s voice must survive the former two-second cleanup deadline.
 static const int16_t long_pcm[42000]={};assert(effect.play(long_pcm));
 assert(d->input.data==long_pcm && d->input.bytes==84000);
 auto finished=std::move(d->release);finished(AudioWriteResult::Written);
 now+=2'000'001;effect.poll();assert(d->created==d->destroyed+1);
 now+=724'998;effect.poll();assert(d->created==d->destroyed+1);
 ++now;effect.poll();assert(d->created==d->destroyed);
 // A missing completion is bounded by this clip's duration plus one second.
 assert(effect.play(long_pcm));now+=3'625'000;effect.poll();assert(d->created==d->destroyed+1);
 ++now;effect.poll();assert(d->created==d->destroyed);
 static const int16_t maximum[48000]={};assert(effect.play(maximum));effect.close();
 assert(effect.play(std::span(pcm,3)));effect.close(); // Odd sample counts are valid mono.
 effect.close();assert(!d->global_stops);
 // Settings released its last playback binding: first and repeated interactions must start it.
 P::running=false;d->fail_write=false;P::muted=false;
 for(int i=0;i<3;++i){assert(effect.play(pcm));assert(playback_refs==1);effect.close();assert(playback_refs==0);}
 P::muted=true;assert(!effect.play(pcm));assert(playback_refs==0);
 P::muted.reset();assert(!effect.play(pcm));assert(playback_refs==0);
 P::muted=false;d->busy=true;d->active="chat";assert(!effect.play(pcm));assert(playback_refs==0 && d->active=="chat");

}
'''
        with tempfile.TemporaryDirectory(prefix='espocket-pcm-') as directory:
            cpp, binary = Path(directory) / 'test.cpp', Path(directory) / 'test'
            cpp.write_text(code)
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', str(cpp), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=10)
