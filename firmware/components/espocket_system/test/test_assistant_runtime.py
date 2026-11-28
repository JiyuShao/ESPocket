"""Run the real System session composition with queue and Owner test doubles.

This checks ordering and lifecycle, not physical audio release or cloud identity.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[4]

CORE = r'''
#pragma once
#include <cstdint>
#include <functional>
#include <expected>
#include <string>
#include <vector>
namespace esp_brookesia::system::core {
enum class MessageDialogButtonRole {Accept, Reject, Action};
enum class MessageDialogCloseReason {Button, Timeout};
enum class MessageDialogIcon {Question};
struct Button {std::string text;MessageDialogButtonRole role;};
struct MessageDialogOptions {std::string text,informative_text;MessageDialogIcon icon{};std::vector<Button> buttons;int32_t auto_close_ms=0;};
struct MessageDialogResult {uint64_t request_id;MessageDialogCloseReason reason;int button_index;MessageDialogButtonRole button_role;};
using MessageDialogResultHandler=std::function<void(const MessageDialogResult&)>;
}
'''
FAKES = r'''
#pragma once
#include <atomic>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <cstring>
#include <deque>
#include <expected>
#include <functional>
#include <map>
#include <mutex>
#include <semaphore>
#include <string>
#include <thread>
#include <variant>
#include <vector>
#include <boost/json.hpp>
namespace fake {
inline std::atomic<uint64_t> clock_ms=100;
inline std::mutex mutex;
inline std::vector<std::thread> threads;
inline bool active=false,started=false,suspended=true,speaking=false,listening=false;
inline int starts=0,stops=0,playback_stops=0; inline std::atomic_int binds=0,queries=0,controls=0,failed_queries=0;
inline bool playback_failure=false, storage_write_failure=false;
inline int storage_failures=0,storage_renames=0;
inline std::map<std::string,std::string> files;
inline std::atomic_bool block_activation=false, bind_failure=false, query_failure=false;
inline std::binary_semaphore activation_entered(0),release_activation(0);
inline void join(){for(auto &thread:threads)thread.join();threads.clear();}
}
inline int64_t esp_timer_get_time(){return fake::clock_ms.load()*1000;}
using TaskHandle_t=void*;
struct FakeQueue {std::mutex mutex;std::condition_variable cv;std::deque<std::vector<char>> items;size_t capacity,size;};
using QueueHandle_t=FakeQueue*;
constexpr int pdPASS=1,pdTRUE=1;
inline int pdMS_TO_TICKS(int value){return value;}
inline QueueHandle_t xQueueCreate(size_t capacity,size_t size){return new FakeQueue{{},{},{},capacity,size};}
inline int xQueueSend(QueueHandle_t q,const void *value,int){std::lock_guard lock(q->mutex);if(q->items.size()==q->capacity)return 0;auto &item=q->items.emplace_back(q->size);std::memcpy(item.data(),value,q->size);q->cv.notify_one();return pdTRUE;}
inline int xQueueReceive(QueueHandle_t q,void *value,int){std::unique_lock lock(q->mutex);q->cv.wait_for(lock,std::chrono::milliseconds(2),[&]{return !q->items.empty();});if(q->items.empty())return 0;std::memcpy(value,q->items.front().data(),q->size);q->items.pop_front();return pdTRUE;}
inline unsigned uxQueueMessagesWaiting(QueueHandle_t q){std::lock_guard lock(q->mutex);return q->items.size();}
inline void vQueueDelete(QueueHandle_t q){delete q;}
inline int xTaskCreate(void(*run)(void*),const char*,int,void*arg,int,TaskHandle_t *handle){*handle=reinterpret_cast<void*>(1);fake::threads.emplace_back([=]{run(arg);});return pdPASS;}
inline void vTaskDelete(void*){}
constexpr unsigned MALLOC_CAP_SPIRAM=1,MALLOC_CAP_8BIT=2;
inline int xTaskCreateWithCaps(void(*run)(void*),const char *name,int bytes,void *arg,int priority,TaskHandle_t *handle,unsigned caps){assert(caps==(MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT) && bytes==8192);return xTaskCreate(run,name,bytes,arg,priority,handle);}
inline void vTaskDeleteWithCaps(void*){}
inline const auto resource_main_thread=std::this_thread::get_id();
inline std::atomic_uint resource_stack_samples=0,resource_end_observations=0;
inline unsigned uxTaskGetStackHighWaterMark(void *handle){
 assert(handle==nullptr && std::this_thread::get_id()!=resource_main_thread);
 ++resource_stack_samples;return 4096;
}
template<class... Args>inline void resource_log(const char*,const char*format,Args&&...){
 if(std::string_view(format).starts_with("LOCAL_END_DRAINED"))++resource_end_observations;
}
struct ResourceProbeCheck{~ResourceProbeCheck(){
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
 assert(resource_stack_samples>0 && resource_stack_samples<512);
#else
 assert(resource_stack_samples==0 && resource_end_observations==0);
#endif
}};
inline ResourceProbeCheck resource_probe_check;
inline void vTaskDelay(int){std::this_thread::sleep_for(std::chrono::milliseconds(1));}
namespace esp_brookesia::service {
using EventItemMap=std::map<std::string,std::variant<bool,std::string>>;
struct EventRegistry {struct SignalConnection {void disconnect(){}};};
struct ServiceBinding {bool valid=false;bool is_valid()const{return valid;}void release(){valid=false;}};
struct ServiceManager {static ServiceManager &get_instance(){static ServiceManager manager;return manager;}ServiceBinding bind(const char*){++fake::binds;return {!fake::bind_failure.load()};}};
namespace helper {
struct Timeout {explicit Timeout(int){}};
struct AgentManager {
enum class FunctionId {GetGeneralState,GetSpeakingStatus,GetListeningStatus,GetSuspendStatus,InterruptSpeaking,ManualStopListening,Suspend,Resume,TriggerGeneralAction};
enum class EventId {SpeakingStatusChanged,ListeningStatusChanged,SuspendStatusChanged,AgentSpeakingTextGot,UserSpeakingTextGot,GeneralEventHappened,GeneralActionTriggered};
using Listener=std::function<void(const std::string&,const EventItemMap&)>;
static inline std::map<EventId,Listener> listeners;
static EventRegistry::SignalConnection subscribe_event(EventId event,Listener listener){listeners[event]=std::move(listener);return {};}
template<class T=void>static std::expected<T,std::string> call_function_sync(FunctionId id,Timeout){
 ++fake::queries; if(fake::query_failure){++fake::failed_queries;return std::unexpected("Wait timeout after 500 ms");} std::lock_guard lock(fake::mutex);
 if constexpr(std::is_same_v<T,std::string>){if(!fake::active)return std::unexpected("No active agent");return std::string(fake::started?"Started":"Stopped");}
 else if constexpr(std::is_same_v<T,bool>){if(!fake::active)return std::unexpected("No active agent");if(id==FunctionId::GetSpeakingStatus)return fake::speaking;if(id==FunctionId::GetListeningStatus)return fake::listening;return fake::suspended;}
 else {if(id==FunctionId::Suspend){fake::suspended=true;fake::listening=false;fake::speaking=false;}if(id==FunctionId::Resume){fake::suspended=false;fake::listening=true;}return {};}
}
static std::expected<void,std::string> call_function_sync(FunctionId,const std::string &action,Timeout){
 ++fake::controls; if(action=="Activate" && fake::block_activation.exchange(false)){fake::activation_entered.release();fake::release_activation.acquire();}
 std::lock_guard lock(fake::mutex);
 if(action=="Activate")fake::active=true;
 if(action=="Start" && fake::playback_failure)return std::unexpected("audio_output_busy");
 if(action=="Start"){++fake::starts;fake::started=true;fake::suspended=false;fake::listening=true;}
 if(action=="Stop"){++fake::stops;fake::started=false;fake::suspended=true;fake::listening=false;}
 return {};
}
};
struct AudioPlayback {
 enum class EventId{PlayStateChanged};
 using Listener=AgentManager::Listener; static inline Listener listener;
 static bool is_available(){return true;}
 static EventRegistry::SignalConnection subscribe_event(EventId,Listener value){listener=std::move(value);return {};}
};
struct Storage {
 enum class FileType{Missing,File};struct FileInfo{FileType type=FileType::Missing;uint64_t size=0;bool exists=false;};
 static std::expected<FileInfo,std::string>fs_stat(const std::string &path,int){std::lock_guard lock(fake::mutex);if(!fake::files.contains(path))return FileInfo{};return FileInfo{FileType::File,fake::files[path].size(),true};}
 static std::expected<std::string,std::string>fs_read_text(const std::string &path,int){std::lock_guard lock(fake::mutex);return fake::files[path];}
 static std::expected<void,std::string>fs_write_text(const std::string &path,const std::string &text,int){std::lock_guard lock(fake::mutex);if(fake::storage_write_failure){++fake::storage_failures;return std::unexpected("write failed");}fake::files[path]=text;return {};}
 static std::expected<void,std::string>fs_rename(const std::string &from,const std::string &to,int){std::lock_guard lock(fake::mutex);++fake::storage_renames;fake::files[to]=fake::files[from];fake::files.erase(from);return {}; }
};
}
}
'''

class AssistantRuntimeTest(unittest.TestCase):
    def test_cross_page_pause_end_and_late_start(self):
        self.run_contract('test_assistant_runtime.cpp')

    def test_local_session_and_lazy_voice_lease(self):
        self.run_contract('test_assistant_voice_lease.cpp')

    def test_resource_probe_fixture_on_and_off(self):
        for fixture in [0, 1]:
            with self.subTest(fixture=fixture):
                self.run_contract('test_assistant_voice_lease.cpp', fixture)
        self.run_contract('test_assistant_runtime.cpp', 1)

    def run_contract(self, contract, fixture=None):
        component=ROOT/'firmware/components/espocket_system'
        semantics=ROOT/'firmware/components/espocket_semantics'
        with tempfile.TemporaryDirectory(prefix='espocket-assistant-runtime-') as directory:
            temp=Path(directory)
            (temp/'fakes.hpp').write_text(FAKES)
            for member in ['brookesia/service_helper/agent/manager.hpp','brookesia/service_helper/system/storage.hpp','brookesia/service_manager/service/manager.hpp','esp_timer.h','esp_heap_caps.h','freertos/FreeRTOS.h','freertos/task.h','freertos/queue.h','freertos/idf_additions.h']:
                p=temp/member;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('#include "fakes.hpp"\n')
            p=temp/'brookesia/system_core.hpp';p.write_text(CORE)
            (temp/'esp_log.h').write_text('#pragma once\n#include "fakes.hpp"\n#define ESP_LOGI(...) resource_log(__VA_ARGS__)\n')
            (temp/'boost.cpp').write_text('#include <boost/json/src.hpp>\n')
            binary=temp/'test'
            sources=[component/'src'/name for name in ['assistant_runtime.cpp','assistant_capability.cpp','assistant_result.cpp','assistant_transcript.cpp','brightness_invocation.cpp','brightness_tool.cpp']]
            subprocess.run([os.environ.get('CXX','clang++'),'-std=c++23','-pthread','-Werror=missing-field-initializers','-Werror=misleading-indentation','-DBOOST_NO_USER_CONFIG',*([f'-DCONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST={fixture}'] if fixture is not None else []),'-I',str(temp),'-I',str(component/'src'),'-I',str(component/'include'),'-I',str(semantics/'include'),'-I',str(ROOT/'firmware/components/espocket_navigation/include'),'-I',str(ROOT/'firmware/managed_components/espressif__esp-boost/src'),*[str(p) for p in sources],str(semantics/'src/brightness.cpp'),str(component/'test'/contract),str(temp/'boost.cpp'),'-o',str(binary)],check=True)
            subprocess.run([str(binary)],check=True,timeout=15)

if __name__ == '__main__':
    unittest.main()
