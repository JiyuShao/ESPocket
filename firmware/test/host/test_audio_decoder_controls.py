"""Run production Decoder dependency declaration and Manager bind/unbind lifecycle."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/firmware'))
from prepare_patched_component import prepare


class DecoderControlsTest(unittest.TestCase):
    def test_output_keeps_the_shared_control_owner_until_decoder_stops(self):
        with tempfile.TemporaryDirectory(prefix='espocket-decoder-controls-') as temporary:
            directory = Path(temporary)
            audio_name = 'espressif__brookesia_service_audio'
            audio = prepare(ROOT / 'firmware/managed_components' / audio_name,
                            ROOT / 'firmware/patches' / audio_name / '0.8.2/manifest.json', directory / 'audio')
            manager_name = 'espressif__brookesia_service_manager'
            manager = ROOT / 'firmware/managed_components' / manager_name
            decoder = (audio / 'src/audio_decoder.cpp').read_text()
            constructor = decoder[decoder.index('AudioDecoder::AudioDecoder('):decoder.index('AudioDecoder::~AudioDecoder()')]
            source = (manager / 'src/service/manager.cpp').read_text()
            binding_methods = source[source.index('ServiceBinding::ServiceBinding('):source.index('ServiceManager::~ServiceManager()')]
            lifecycle = source[source.index('ServiceBinding ServiceManager::bind('):source.index('std::vector<std::string> ServiceManager::get_service_names()')]
            header = (manager / 'include/brookesia/service_manager/service/manager.hpp').read_text()
            binding = header[header.index('class ServiceBinding {'):header.index('/**\n * @brief Service manager singleton')]
            code = r'''
#include <cassert>
#include <condition_variable>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <shared_mutex>
#include <string>
#include <string_view>
#include <thread>
#include <utility>
#include <vector>
#define BROOKESIA_LOG_TRACE_GUARD_WITH_THIS()
#define BROOKESIA_LOGD(...)
#define BROOKESIA_LOGW(...)
#define BROOKESIA_LOGI(...)
#define BROOKESIA_LOGE(...)
#define BROOKESIA_CHECK_FALSE_RETURN(expr,result,...) if (!(expr)) return result
#define BROOKESIA_CHECK_NULL_RETURN(expr,result,...) if (!(expr)) return result
#define BROOKESIA_CHECK_FALSE_EXIT(expr,...) if (!(expr)) return
#define BROOKESIA_SERVICE_AUDIO_ENABLE_WORKER 0
#define BROOKESIA_SERVICE_AUDIO_VER_MAJOR 0
#define BROOKESIA_SERVICE_AUDIO_VER_MINOR 8
#define BROOKESIA_SERVICE_AUDIO_VER_PATCH 2
// Real RAII locks with class deduction guides, matching the production Boost
// call sites without relying on alias-template CTAD (unsupported by Clang 18).
namespace boost {
template<class Mutex>struct unique_lock:std::unique_lock<Mutex>{using std::unique_lock<Mutex>::unique_lock;};
template<class Mutex>unique_lock(Mutex&)->unique_lock<Mutex>;
template<class Mutex>struct shared_lock:std::shared_lock<Mutex>{using std::shared_lock<Mutex>::shared_lock;};
template<class Mutex>shared_lock(Mutex&)->shared_lock<Mutex>;
}
namespace helper {struct Audio {static constexpr auto DECODER_NAME_PREFIX="AudioDecoder";};struct AudioPlayback {static constexpr std::string_view get_name(){return "AudioPlayback";}};}
std::string make_version(int,int,int){return "0.8.2";}
struct ServiceBase {
 struct Attributes {std::string name,description,version;std::vector<std::string> dependencies;bool bindable=true;};
 Attributes attributes;bool running=false,fail=false;int starts=0,stops=0;std::function<void()> begin,end;
 explicit ServiceBase(Attributes a):attributes(std::move(a)){}virtual ~ServiceBase()=default;
 const Attributes&get_attributes()const{return attributes;}bool is_running()const{return running;}
 bool start(){++starts;if(fail)return false;if(begin)begin();running=true;return true;}
 void stop(){assert(running);if(end)end();running=false;++stops;}
};
class AudioDecoder:public ServiceBase {public:explicit AudioDecoder(int);int id_;};
std::mutex registry_mutex;std::vector<AudioDecoder*>registry;
std::mutex&get_decoder_registry_mutex(){return registry_mutex;}auto&get_decoder_registry(){return registry;}
''' + constructor + '\n' + binding + r'''
enum class ServiceState{Stopped,Starting,Running,Stopping};
struct ServiceManager {
 struct Entry {std::shared_ptr<ServiceBase>service;ServiceState state=ServiceState::Stopped;int ref_count=0;std::condition_variable_any transition_cv;};
 std::shared_mutex service_mutex_;std::map<std::string,Entry>services_;
 bool is_initialized(){return true;}ServiceBinding bind(const std::string&);void unbind(const std::string&);
 void add(std::shared_ptr<ServiceBase>service){services_[service->attributes.name].service=std::move(service);}
};
''' + binding_methods + '\n' + lifecycle + r'''
int main(){
 // The fake port must really share readers, exclude writers, and release by RAII.
 std::shared_mutex probe;
 {boost::shared_lock reader(probe);std::thread peer([&]{assert(!probe.try_lock());probe.lock_shared();probe.unlock_shared();});peer.join();}
 {boost::unique_lock writer(probe);std::thread peer([&]{assert(!probe.try_lock()&&!probe.try_lock_shared());});peer.join();}
 probe.lock();probe.unlock();
 ServiceManager manager;bool pa=true,control_live=false;int retained_volume=30;
 auto storage=std::make_shared<ServiceBase>(ServiceBase::Attributes{.name="Storage"});
 auto control=std::make_shared<ServiceBase>(ServiceBase::Attributes{.name="AudioPlayback",.dependencies={"Storage"}});
 // Persistence and physical I/O are the service boundary; dependency acquisition,
 // failure rollback, reference counts and teardown execute production methods.
 control->begin=[&]{assert(storage->running);control_live=true;pa=false;};
 control->end=[&]{control_live=false;pa=true;};
 auto decoder=std::make_shared<AudioDecoder>(0);
 decoder->begin=[&]{assert(control_live&&!pa&&"muted controls must be loaded before Decoder first output");assert(retained_volume==30);};
 decoder->end=[&]{assert(control_live&&!pa);};
 manager.add(storage);manager.add(control);manager.add(decoder);
 {auto output=manager.bind("AudioDecoder0");assert(output.is_valid());assert(control->running&&!pa);}
 assert(!control_live&&!control->running&&!storage->running);
 control->fail=true;{auto failed=manager.bind("AudioDecoder0");assert(!failed.is_valid());}
 assert(!control_live&&!storage->running&&manager.services_["AudioDecoder0"].ref_count==0);
 control->fail=false;decoder->fail=true;{auto failed=manager.bind("AudioDecoder0");assert(!failed.is_valid());}
 assert(!control_live&&!storage->running&&manager.services_["AudioPlayback"].ref_count==0);
 decoder->fail=false;
 {auto quick_settings=manager.bind("AudioPlayback");assert(quick_settings.is_valid());
  {auto output=manager.bind("AudioDecoder0");assert(output.is_valid());assert(manager.services_["AudioPlayback"].ref_count==2);}
  assert(control_live&&control->running&&!pa&&manager.services_["AudioPlayback"].ref_count==1);
 }
 assert(!control_live&&!storage->running);
 for(int i=0;i<3;++i){auto output=manager.bind("AudioDecoder0");assert(output.is_valid()&&!pa);}
 for(const auto&[name,entry]:manager.services_)assert(entry.ref_count==0&&entry.state==ServiceState::Stopped);
}
'''
            cpp = directory / 'test.cpp'
            binary = directory / 'test'
            cpp.write_text(code)
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', '-pthread', str(cpp), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=5)


if __name__ == '__main__':
    unittest.main()
