"""Execute real URL Playback admission, Decoder selection and native DataFlow setup.

Only HAL, scheduling and Service binding are faked. No public getter or event
cache substitutes for the output Owner's admission decision.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/firmware'))
from prepare_patched_component import prepare


def method(text, signature):
    start = text.index(signature)
    brace = text.index('{', start)
    depth = 1
    end = brace + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end] + '\n'


PRELUDE = r'''
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cstdint>
#include <deque>
#include <expected>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <optional>
#include <queue>
#include <set>
#include <span>
#include <string>
#include <string_view>
#include <thread>
#include <utility>
#include <vector>
#define BROOKESIA_LOG_TRACE_GUARD_WITH_THIS()
#define BROOKESIA_LOGD(...)
#define BROOKESIA_LOGI(...)
#define BROOKESIA_LOGW(...)
#define BROOKESIA_LOGE(...)
#define BROOKESIA_DESCRIBE_TO_STR(...) "event"
#define BROOKESIA_CHECK_FALSE_EXECUTE(value,unused,...) if(!(value)) __VA_ARGS__
#define BROOKESIA_CHECK_FALSE_EXIT(value,...) if(!(value)) return
#define BROOKESIA_CHECK_NULL_EXIT(value,...) if(!(value)) return
int64_t get_current_time_ms(){return 100;}
enum class AudioPlayState{Idle,Playing,Paused};
struct AudioPlayUrlConfig{bool interrupt=false;uint32_t delay_ms=0,loop_count=0,loop_interval_ms=0,timeout_ms=0;};
struct Scheduler{
 using TaskId=uint32_t;
 std::map<TaskId,std::function<void()>>work;TaskId next=1;bool accept=true;
 bool post(std::function<void()>f,TaskId*id,int){if(!accept)return false;auto n=next++;if(id)*id=n;work.emplace(n,std::move(f));return true;}
 bool post_delayed(std::function<void()>f,uint32_t,TaskId*id,int g){return post(std::move(f),id,g);}
 void cancel(TaskId id){work.erase(id);}void suspend(TaskId){}void resume(TaskId){}
 void run(){auto batch=std::move(work);work.clear();for(auto&[_,f]:batch)f();}
};
namespace lib_utils{using TaskScheduler=Scheduler;using TaskSchedulerTaskId=Scheduler::TaskId;}
struct PlaybackHal{bool play_ok=true,stop_ok=true;int plays=0,stops=0,closes=0;
 bool play(std::string){++plays;return play_ok;}bool stop(){++stops;return stop_ok;}
 bool pause(){return true;}bool resume(){return true;}void close(){++closes;}
};
class AudioDecoder;
'''


class AudioOutputReservationTest(unittest.TestCase):
    def prepare(self, directory):
        name = 'espressif__brookesia_service_audio'
        return prepare(ROOT / 'firmware/managed_components' / name,
                       ROOT / 'firmware/patches' / name / '0.8.2/manifest.json', directory / 'audio')

    def execute(self, directory, source):
        cpp, binary = directory / 'test.cpp', directory / 'test'
        cpp.write_text(source)
        subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', '-pthread', str(cpp), '-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True, timeout=10)

    def playback_owner(self, audio):
        header = (audio / 'include/brookesia/service_audio/service_audio.hpp').read_text()
        source = (audio / 'src/audio_playback.cpp').read_text()
        # Actual Owner data layout and state transitions; substitute its Service/HAL seam.
        reservation_api = header[header.index('    static constexpr int DEFAULT_PLAYBACK_DECODER_INSTANCE'):header.index('private:', header.index('    static constexpr int DEFAULT_PLAYBACK_DECODER_INSTANCE'))]
        playlist_types = header[header.index('    enum class PlaylistPhase'):header.index('    AudioPlayback()')]
        declarations = header[header.index('    void on_playback_event'):header.index('    void initialize_control_default_state')]
        fields = header[header.index('    std::expected<void, std::string> claim_url_output();'):header.index('\n};\n\nclass AudioEncoder')]
        body = source[source.index('std::expected<void, std::string> AudioPlayback::claim_decoder_output('):source.index('bool AudioPlayback::on_init()')]
        body += method(source, 'void AudioPlayback::on_stop()')
        body += source[source.index('std::expected<void, std::string> AudioPlayback::submit_playback_request('):source.index('std::string AudioEncoder::get_component_version()')]
        return ('struct AudioPlayback {\n' + reservation_api + playlist_types + declarations + fields + r'''
 Scheduler scheduler;std::shared_ptr<PlaybackHal>playback_iface_=std::make_shared<PlaybackHal>(),player_iface_;
 bool control_data_loaded_=false;
 Scheduler*get_task_scheduler(){return &scheduler;}int get_call_task_group(){return 0;}
 bool publish_event(std::string,std::initializer_list<std::string>){return true;}
 static AudioPlayback&get_instance(){static AudioPlayback v;return v;}
 void on_stop();std::expected<void,std::string>submit_playback_request(PlaybackRequest);
 std::expected<void,std::string>submit_interrupt_playback_request(PlaybackRequest);
 std::expected<void,std::string>function_stop();std::expected<void,std::string>function_pause();
 std::expected<void,std::string>function_resume();
};
''' + body)

    def test_url_and_decoder_share_actual_admission_across_all_playback_states(self):
        with tempfile.TemporaryDirectory(prefix='audio-output-owner-') as temporary:
            directory = Path(temporary)
            audio = self.prepare(directory)
            self.execute(directory, PRELUDE + self.playback_owner(audio) + r'''
int main(){
 AudioPlayback owner;auto*a=reinterpret_cast<AudioDecoder*>(1);auto*b=reinterpret_cast<AudioDecoder*>(2);
 auto claim=[&]{return owner.claim_decoder_output(0,0,a,1,true);};
 auto event=[&](AudioPlayState s){owner.on_playback_event(s);owner.scheduler.run();};
 assert(claim());assert(!owner.submit_playback_request({{"blocked"},{}}));assert(owner.playback_queue_.empty());
 owner.release_decoder_output(0,0,a,1);
 assert(owner.submit_playback_request({{"delayed"},{.delay_ms=100}}));
 assert(owner.play_state_==AudioPlayState::Idle&&!claim()); // first start requires no Idle event
 assert(owner.claim_decoder_output(1,0,b,1,true)); // do not infer nondefault HAL mappings
 owner.release_decoder_output(1,0,b,1);
 assert(owner.submit_playback_request({{"queued"},{}}));assert(!claim());
 owner.scheduler.run();event(AudioPlayState::Playing);assert(!claim());
 assert(owner.function_pause());assert(!claim());event(AudioPlayState::Paused);assert(!claim());
 assert(owner.submit_playback_request({{"interrupt"},{.interrupt=true,.delay_ms=100}}));
 assert(owner.stop_for_pending_interrupt_&&!claim());
 assert(owner.function_stop());assert(owner.playback_queue_.empty()&&!owner.pending_interrupt_request_);
 assert(!claim());event(AudioPlayState::Idle);assert(claim());
 // A stale release cannot revoke the later selected Decoder grant.
 owner.release_decoder_output(0,0,a,99);assert(!owner.claim_decoder_output(0,0,b,2,true));
 owner.release_decoder_output(0,0,a,1);
 // Natural completion keeps queued intent reserved and releases only after final URL.
 assert(owner.submit_playback_request({{"first"},{}}));assert(owner.submit_playback_request({{"second"},{}}));
 owner.scheduler.run();event(AudioPlayState::Playing);event(AudioPlayState::Idle);assert(!claim());
 owner.scheduler.run();event(AudioPlayState::Playing);event(AudioPlayState::Idle);assert(claim());owner.release_decoder_output(0,0,a,1);
 // HAL startup failure continues queued work without leaking the route.
 owner.playback_iface_->play_ok=false;
 assert(owner.submit_playback_request({{"bad"},{}}));assert(owner.submit_playback_request({{"also-bad"},{}}));
 owner.scheduler.run();assert(!claim());owner.scheduler.run();assert(claim());owner.release_decoder_output(0,0,a,1);
 // Scheduler failure has no lane for queued work; all intents must be cancelled.
 owner.scheduler.accept=false;assert(owner.submit_playback_request({{"unscheduled"},{}}));assert(claim());
 owner.release_decoder_output(0,0,a,1);owner.scheduler.accept=true;
 // Real pause during delayed/Idle URL plus failed interrupt has no remaining intent.
 assert(owner.submit_playback_request({{"paused-delay"},{.delay_ms=100}}));
 assert(owner.function_pause());assert(owner.pause_requested_&&owner.play_state_==AudioPlayState::Idle);
 owner.playback_iface_->stop_ok=false;
 assert(!owner.submit_playback_request({{"failed-interrupt"},{.interrupt=true}}));
 assert(claim());owner.release_decoder_output(0,0,a,1);
 // Explicit failed stop while truly Idle must also release cancelled delayed intent.
 assert(owner.submit_playback_request({{"cancel-delay"},{.delay_ms=100}}));
 assert(!owner.function_stop());assert(claim());owner.release_decoder_output(0,0,a,1);
 // Stop failure while actual output remains Playing must continue to reject admission.
 owner.playback_iface_->play_ok=true;assert(owner.submit_playback_request({{"live"},{}}));owner.scheduler.run();event(AudioPlayState::Playing);
 owner.playback_iface_->stop_ok=false;assert(!owner.function_stop());assert(!claim());
 owner.on_stop();assert(claim());owner.release_decoder_output(0,0,a,1);
 // Concurrent admissions have exactly one winner; no shadow getters participate.
 for(int i=0;i<100;++i){AudioPlayback race;std::atomic<int>ready=0;bool u=false,d=false;
  std::thread one([&]{++ready;while(ready<2){};u=bool(race.claim_url_output());});
  std::thread two([&]{++ready;while(ready<2){};d=bool(race.claim_decoder_output(0,0,a,1,true));});
  one.join();two.join();assert(u!=d);
 }
}
''')

    def test_registry_provider_decoder_busy_rollback_and_failure_cleanup(self):
        with tempfile.TemporaryDirectory(prefix='audio-dataflow-owner-') as temporary:
            directory = Path(temporary)
            audio = self.prepare(directory)
            decoder = (audio / 'src/audio_decoder.cpp').read_text()
            provider = (audio / 'src/dataflow_provider.cpp').read_text()
            native_manager = 'espressif__brookesia_service_manager'
            manager = prepare(ROOT / 'firmware/managed_components' / native_manager,
                              ROOT / 'firmware/patches' / native_manager / '0.8.2/manifest.json', directory / 'manager')
            native = (manager / 'include/brookesia/service_manager/dataflow/audio/playback_operation.hpp').read_text()
            config = native[native.index('struct AudioPlaybackOperationConfig'):native.index('class AudioPlaybackOperation')]
            methods = '\n'.join(method(decoder, signature) for signature in (
                'std::expected<uint32_t, std::string> AudioDecoder::register_source(',
                'std::expected<void, std::string> AudioDecoder::unregister_source(uint32_t',
                'std::expected<void, std::string> AudioDecoder::request_output(uint32_t',
                'std::expected<void, std::string> AudioDecoder::release_output(uint32_t',
                'std::expected<void, std::string> AudioDecoder::set_active_source(',
                'std::expected<void, std::string> AudioDecoder::open_stream(\n    uint32_t',
                'std::expected<void, std::string> AudioDecoder::close_stream(uint32_t',
                'void AudioDecoder::release_active_output_locked(',
                'void AudioDecoder::on_stop()',
            ))
            op_methods = '\n'.join(method(provider, signature) for signature in (
                '    std::expected<void, std::string> initialize(const df::AudioPlaybackOperationConfig',
                '    std::expected<void, std::string> request_output(std::string_view',
                '    std::expected<void, std::string> release_output(std::string_view',
                '    std::expected<void, std::string> set_active_source(std::string_view',
                '    std::expected<void, std::string> open_stream(\n        std::string_view',
                '    void cleanup()',
            ))
            op_methods = op_methods.replace(' override', '')
            registry_source = (manager / 'src/service/dataflow_registry.cpp').read_text()
            registry_method = method(registry_source, 'std::expected<std::shared_ptr<AudioPlaybackOperation>, std::string> DataFlowRegistry::open_audio_playback_operation(')
            provider_open = method(provider, '    std::expected<std::shared_ptr<df::AudioPlaybackOperation>, std::string> open_audio_playback_operation(').replace(' override', '')
            agent_name = 'espressif__brookesia_agent_manager'
            agent = prepare(ROOT / 'firmware/managed_components' / agent_name,
                            ROOT / 'firmware/patches' / agent_name / '0.8.2/manifest.json', directory / 'agent')
            agent_source = (agent / 'src/base.cpp').read_text()
            agent_methods = method(agent_source, 'bool Base::start_audio_decoder()') + method(agent_source, 'void Base::stop_audio_decoder()')
            code = PRELUDE + self.playback_owner(audio) + r'''
enum class AudioSourceState{Requested,Granted,Released};
struct AudioStreamConfig{uint32_t queue_size_bytes=0;};
struct AudioSourceInfo{uint32_t id=0;std::string name,role;std::vector<std::string>preferred_outputs;int priority=0;};
constexpr uint32_t DECODER_STREAM_QUEUE_SIZE_DEFAULT=1024;
std::string make_dataflow_provider_id(std::string,int){return "audio.decoder.0";}
struct ServiceManager{struct Registry{int invalidates=0;void invalidate_provider_operations(std::string){++invalidates;}}registry;
 static ServiceManager&get_instance(){static ServiceManager m;return m;}Registry&get_dataflow_registry(){return registry;}};
struct AudioDecoder {
 struct StreamContext{AudioStreamConfig config;bool opened=false;int queued=0;};
 struct SourceContext{AudioSourceInfo info;std::set<std::string>requested_outputs;std::map<std::string,StreamContext>streams;};
 struct OutputContext{struct{uint32_t id=0;std::string name="speaker";}info;uint32_t active_source_id=0;};
 int id_=0,stops=0,starts=0,events=0,clears=0;bool hal_ok=true,task_ok=true;
 std::shared_ptr<int>decoder_iface_=std::make_shared<int>(1);std::mutex decoder_state_mutex_;uint32_t next_source_id_=1;
 std::map<uint32_t,SourceContext>sources_;std::vector<OutputContext>outputs_{{}};
 SourceContext*find_source_by_id_locked(uint32_t id){auto i=sources_.find(id);return i==sources_.end()?nullptr:&i->second;}
 SourceContext*find_source_by_name_locked(std::string_view n){for(auto&[_,s]:sources_)if(s.info.name==n)return &s;return nullptr;}
 OutputContext*find_output_locked(std::string_view n){for(auto&o:outputs_)if(o.info.name==n)return &o;return nullptr;}
 bool is_source_active_locked(uint32_t id,std::string_view n){return find_output_locked(n)->active_source_id==id;}
 void clear_stream_queue_locked(StreamContext&s){s.queued=0;++clears;}
 void clear_all_queues_locked(){for(auto&[_,s]:sources_)for(auto&[__,t]:s.streams)clear_stream_queue_locked(t);}
 void stop_hal_decoder_locked(){++stops;}void stop_decoder_stream_task(){}
 bool start_decoder_stream_task_locked(){return task_ok;}bool ensure_hal_decoder_for_active_stream_locked(SourceContext&,std::string){++starts;return hal_ok;}
 void emit_source_state_changed(auto,auto,auto){++events;}void emit_active_source_changed(auto,auto){++events;}
 std::expected<uint32_t,std::string>register_source(AudioSourceInfo);
 std::expected<void,std::string>unregister_source(uint32_t);
 std::expected<void,std::string>request_output(uint32_t,std::string_view);
 std::expected<void,std::string>release_output(uint32_t,std::string_view);
 std::expected<void,std::string>set_active_source(std::string_view,std::string_view,bool=false);
 std::expected<void,std::string>open_stream(uint32_t,std::string_view,const AudioStreamConfig&);
 std::expected<void,std::string>close_stream(uint32_t,std::string_view);
 void release_active_output_locked(OutputContext&);void on_stop();
};
''' + methods + r'''
namespace df {
enum class Model{AudioPlayback};enum class OperationState{Ready};
using AudioStreamConfig=::AudioStreamConfig;using SourceInfo=::AudioSourceInfo;
struct OperationConfig{std::string owner,provider_id;Model model;SourceInfo source;std::string output_name;bool request_output=false,activate_source=false;};
''' + config + r'''
struct OperationInfo{std::string id,owner,provider_id;Model model;SourceInfo source;std::string output_name;OperationState state;};
// Registry metadata is the framework seam. Cleanup executes actual Provider and Decoder methods.
struct AudioPlaybackOperation{
 OperationInfo info;std::function<void(std::string_view)>release;bool closed=false;
 virtual ~AudioPlaybackOperation()=default;virtual void cleanup()=0;
 void close(){if(closed)return;closed=true;cleanup();auto r=std::move(release);if(r)r(info.id);}
 OperationState get_state(){return OperationState::Ready;}OperationInfo get_info(){return info;}
 void set_registry_metadata(OperationInfo v,std::function<void(std::string_view)>r,std::function<void(const OperationInfo&)>){info=std::move(v);release=std::move(r);}
};
}
AudioSourceInfo to_audio_source_info(df::SourceInfo v){return v;}
std::expected<AudioStreamConfig,std::string>to_audio_stream_config(df::AudioStreamConfig v){return v;}
struct AudioPlaybackDataFlowOperation:df::AudioPlaybackOperation{
 AudioDecoder&decoder_;std::string provider_id_,source_name_;uint32_t source_id_=0;bool only_if_idle_=false;
 AudioPlaybackDataFlowOperation(AudioDecoder&d,std::string p):decoder_(d),provider_id_(std::move(p)){}
''' + op_methods + r'''
};
struct Provider{AudioDecoder&decoder_;std::string provider_id_="audio.decoder.0";
''' + provider_open + r'''
};
namespace df{
int held_bindings=0;
struct ServiceBinding{bool held=true;ServiceBinding(){++held_bindings;}ServiceBinding(ServiceBinding&&v):held(std::exchange(v.held,false)){}
 ~ServiceBinding(){if(held)--held_bindings;}bool is_valid(){return held;}};
std::string utils_generate_uuid(){static int n=0;return std::to_string(++n);}
struct DataFlowRegistry{
 struct Impl{
  struct OperationRecord{std::shared_ptr<AudioPlaybackOperation>operation;std::unique_ptr<ServiceBinding>binding;std::vector<int>connections;int provider_generation;};
  struct Selection{struct{std::string service_name="AudioDecoder0",id="audio.decoder.0";}info;Provider*provider;int generation=1;};
  struct Manager{ServiceBinding bind(std::string){return {};}}manager;
  Provider&provider;bool current=true;std::mutex mutex;std::map<std::string,OperationRecord>operations;
  std::expected<Selection,std::string>select_provider(Model,std::string){return Selection{.provider=&provider};}
  bool is_selection_current(const Selection&){return current;}bool is_selection_current_locked(const Selection&){return current;}
  void operation_state_changed_signal(const OperationInfo&){}
 };
 std::unique_ptr<Impl>impl_;explicit DataFlowRegistry(Provider&p):impl_(new Impl{.provider=p}){}
 void remove_operation_record(std::string_view id){impl_->operations.erase(std::string(id));}
 std::expected<std::shared_ptr<AudioPlaybackOperation>,std::string>open_audio_playback_operation(AudioPlaybackOperationConfig);
};
''' + registry_method + r'''
}
#define BROOKESIA_CHECK_FALSE_RETURN(value,result,...) if(!(value)) return result
namespace service {struct ServiceManager{
 df::DataFlowRegistry*registry=nullptr;static ServiceManager&get_instance(){static ServiceManager m;return m;}
 df::DataFlowRegistry&get_dataflow_registry(){return *registry;}
};}
constexpr char AGENT_AUDIO_DECODER_PROVIDER_ID[]="audio.decoder.0",AGENT_AUDIO_SOURCE_NAME[]="Agent",
 AGENT_AUDIO_SOURCE_ROLE[]="assistant",AGENT_AUDIO_OUTPUT_NAME[]="speaker";
AudioStreamConfig to_dataflow_audio_stream_config(AudioStreamConfig c){return c;}
struct Base{
 bool is_decoder_started_=false;std::shared_ptr<df::AudioPlaybackOperation>audio_playback_operation_;
 struct{std::string name="Assistant";}attributes;struct Config{AudioStreamConfig decoder;};
 const auto&get_attributes(){return attributes;}Config get_audio_config(){return {};}
 bool is_decoder_started(){return is_decoder_started_;}bool start_audio_decoder();void stop_audio_decoder();
};
''' + agent_methods + r'''
int main(){
 AudioDecoder decoder;Provider provider{decoder};df::DataFlowRegistry registry(provider);auto&owner=AudioPlayback::get_instance();
 service::ServiceManager::get_instance().registry=&registry;
 Base assistant;assert(assistant.start_audio_decoder());assert(assistant.is_decoder_started_);
 assert(assistant.start_audio_decoder());assert(decoder.sources_.size()==1&&df::held_bindings==1);
 assistant.stop_audio_decoder();assert(decoder.sources_.empty()&&df::held_bindings==0);
 assert(owner.submit_playback_request({{"busy-agent"},{.delay_ms=100}}));
 assert(!assistant.start_audio_decoder());assert(!assistant.is_decoder_started_&&!assistant.audio_playback_operation_);
 assert(decoder.sources_.empty()&&df::held_bindings==0);owner.on_stop();

 auto cfg=[](std::string name,bool idle=true){df::AudioPlaybackOperationConfig c;c.owner="Assistant";c.provider_id="audio.decoder.0";
  c.source.name=name;c.output_name="speaker";c.request_output=true;c.activate_source=true;c.open_stream=true;c.only_if_idle=idle;return c;};
 // No previous Playback event is needed for first idle conversation.
 auto first=registry.open_audio_playback_operation(cfg("first"));assert(first);assert(df::held_bindings==1&&decoder.sources_.size()==1);
 const auto active=decoder.outputs_[0].active_source_id;const int stops=decoder.stops,events=decoder.events,clears=decoder.clears;
 auto busy=registry.open_audio_playback_operation(cfg("busy"));assert(!busy&&busy.error()=="audio_output_busy");
 assert(df::held_bindings==1&&decoder.sources_.size()==1&&decoder.outputs_[0].active_source_id==active);
 assert(decoder.stops==stops&&decoder.events==events+1&&decoder.clears==clears); // request notification only
 assert(!owner.submit_playback_request({{"url"},{}}));
 (*first)->close();(*first)->close();assert(df::held_bindings==0&&decoder.sources_.empty());
 // URL waiting while HAL is Idle is still an actual busy Owner route.
 assert(owner.submit_playback_request({{"delayed"},{.delay_ms=100}}));auto delayed=registry.open_audio_playback_operation(cfg("blocked-url"));
 assert(!delayed&&delayed.error()=="audio_output_busy"&&decoder.sources_.empty()&&df::held_bindings==0);owner.on_stop();
 // HAL/start task failure revokes activation and source registration.
 decoder.hal_ok=false;auto failed=registry.open_audio_playback_operation(cfg("bad-hal"));assert(!failed&&decoder.sources_.empty()&&df::held_bindings==0);
 assert(owner.claim_url_output());owner.release_url_output_if_idle();decoder.hal_ok=true;decoder.task_ok=false;
 failed=registry.open_audio_playback_operation(cfg("bad-task"));assert(!failed&&decoder.sources_.empty()&&df::held_bindings==0);
 assert(owner.claim_url_output());owner.release_url_output_if_idle();decoder.task_ok=true;
 // Default false preserves explicit legacy Decoder switching; old release cannot revoke new grant.
 static_assert(!df::AudioPlaybackOperationConfig{}.only_if_idle);
 first=registry.open_audio_playback_operation(cfg("old"));auto next=registry.open_audio_playback_operation(cfg("new",false));assert(first&&next);
 (*first)->close();assert(!owner.claim_url_output());(*next)->close();assert(df::held_bindings==0&&decoder.sources_.empty());
 assert(owner.claim_url_output());owner.release_url_output_if_idle();
 // Explicit release and unregister each release the grant exactly once.
 first=registry.open_audio_playback_operation(cfg("release"));assert(first);auto id=decoder.outputs_[0].active_source_id;
 assert(decoder.release_output(id,"speaker"));assert(owner.claim_url_output());owner.release_url_output_if_idle();(*first)->close();
 // Closing only a stream deliberately keeps selected source ownership until release/unregister.
 first=registry.open_audio_playback_operation(cfg("closed-stream"));id=decoder.outputs_[0].active_source_id;
 assert(decoder.close_stream(id,"speaker"));assert(!owner.claim_url_output());(*first)->close();
 // Service stop releases physical selection even if a stale framework handle survives.
 first=registry.open_audio_playback_operation(cfg("stop"));assert(first);decoder.on_stop();assert(owner.claim_url_output());owner.release_url_output_if_idle();(*first)->close();
 assert(df::held_bindings==0&&decoder.sources_.empty());
}
'''
            self.execute(directory, code)
