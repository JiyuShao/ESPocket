// SPDX-License-Identifier: Apache-2.0
// Complete production Core/RuntimeJS/manager/provider TUs; HAL is the hardware seam.
#include <atomic>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <cstring>
#include <dlfcn.h>
#include <execinfo.h>
#include <cstdlib>
#include <new>
#include <iostream>
#include <filesystem>
#include <fstream>
#include <future>
#include <sstream>
#include "private/system/impl.hpp"
#include <mutex>
#include <thread>
#include "private/runtime/host_bridge.hpp"
#include "brookesia/service_manager.hpp"
#include "brookesia/runtime_js.hpp"
#include "brookesia/service_device/service_device.hpp"
#include "brookesia/service_sntp/service_sntp.hpp"
#include "brookesia/service_audio/service_audio.hpp"
#include "brookesia/agent_manager/manager.hpp"
#include "brookesia/hal_interface/device.hpp"
#include "brookesia/hal_interface/interfaces/audio/processor.hpp"
namespace core=esp_brookesia::system::core;
namespace svc=esp_brookesia::service;
namespace rt=esp_brookesia::runtime;
namespace hal=esp_brookesia::hal;
namespace utils=esp_brookesia::lib_utils;
using namespace std::chrono_literals;
static std::atomic<bool> observe{false};
static std::atomic<int> slow_provider{-1};
static std::atomic<unsigned> entered[3],exited[3];
static std::thread::id starts[3],stops[3];
extern "C" __attribute__((no_instrument_function)) void __cyg_profile_func_enter(void *function,void*) {
 static thread_local bool in_hook=false;if(in_hook)return;in_hook=true;
 if(!observe.load()){in_hook=false;return;}
 Dl_info info{};if(!dladdr(function,&info)||!info.dli_sname){in_hook=false;return;}
 const char *s=info.dli_sname;int id=-1;
 auto hook=[&](const char *name){const auto *match=std::strstr(s,name);return match&&std::strcmp(match,name)==0;};
 if(hook("6Device8on_startEv"))id=0;
 else if(hook("7Manager8on_startEv"))id=1;
 else if(hook("13AudioPlayback8on_startEv"))id=2;
 if(id>=0){starts[id]=std::this_thread::get_id();++entered[id];if(slow_provider==id)std::this_thread::sleep_for(500ms);in_hook=false;return;}
 if(hook("6Device7on_stopEv"))id=0;
 else if(hook("7Manager7on_stopEv"))id=1;
 else if(hook("13AudioPlayback7on_stopEv"))id=2;
 if(id>=0){stops[id]=std::this_thread::get_id();++exited[id];}
 in_hook=false;
}
extern "C" __attribute__((no_instrument_function)) void __cyg_profile_func_exit(void*,void*) {}
static std::atomic<bool> reject_lane_allocation{false};
static std::atomic<unsigned> lane_allocation_failures{0};
void *operator new(std::size_t size){
 static thread_local bool inspecting=false;
 if(reject_lane_allocation&&!inspecting){
  inspecting=true;void *frames[32];int count=backtrace(frames,32);bool lane=false;
  for(int i=0;i<count;++i){Dl_info info{};if(dladdr(frames[i],&info)&&info.dli_sname&&std::strstr(info.dli_sname,"ensure_service_lane"))lane=true;}
  inspecting=false;if(lane){reject_lane_allocation=false;++lane_allocation_failures;throw std::bad_alloc();}
 }
 if(auto *p=std::malloc(size?size:1))return p;throw std::bad_alloc();
}
void operator delete(void *pointer)noexcept{std::free(pointer);}
void operator delete(void *pointer,std::size_t)noexcept{std::free(pointer);}
struct Gate {
 std::mutex mutex;std::condition_variable cv;bool value=false;
 void signal(){std::lock_guard lock(mutex);value=true;cv.notify_all();}
 void wait(){std::unique_lock lock(mutex);assert(cv.wait_for(lock,5s,[&]{return value;}));}
};
class Controlled final:public svc::ServiceBase {
public:
 Gate entered,leave,stop_entered,stop_leave;
 std::atomic<unsigned> starts{0},stops{0};bool block=false,block_stop=false,fail=false;
 std::thread::id start_thread,stop_thread;
 Controlled(std::string name,std::vector<std::string> dependencies={}):ServiceBase({.name=std::move(name),.description="Controlled native provider",.version="0.8.2",.dependencies=std::move(dependencies)}){}
 bool on_start()override{start_thread=std::this_thread::get_id();++starts;entered.signal();if(block)leave.wait();return !fail;}
 void on_stop()override{stop_thread=std::this_thread::get_id();++stops;stop_entered.signal();if(block_stop)stop_leave.wait();}
};
class Playback final:public hal::audio::PlaybackIface {
public:
 static inline std::atomic<bool> fail=false;bool opened=false;
 bool open(EventCallback)override{opened=!fail;return opened;}
 void close()override{opened=false;}
 bool play(const std::string&)override{return true;}bool pause()override{return true;}
 bool resume()override{return true;}bool stop()override{return true;}bool is_opened()const override{return opened;}
};
class Connectivity final:public hal::network::ConnectivityIface {
public:
 hal::network::NetworkStatus get_status()const override{return {.link_state=hal::network::LinkState::Down};}
};
class Hardware final:public hal::Device {
public:
 Hardware():Device("fixture"){}
 bool probe()override{return true;}
 std::vector<hal::InterfaceSpec> get_interface_specs()const override{return {{hal::audio::PlaybackIface::NAME,hal::audio::PlaybackIface::get_default_instance_name()},{hal::network::ConnectivityIface::NAME,"Network:Fixture"}};}
 bool on_init()override{return publish_interface(hal::audio::PlaybackIface::get_default_instance_name(),std::make_shared<Playback>())&&publish_interface("Network:Fixture",std::make_shared<Connectivity>());}
 void on_deinit()override{}
};
static core::AppManifest manifest(){return {.id="chat",.services={{"Device","0.8.2"},{"AgentManager","0.8.2"},{"AudioPlayback","0.8.2"}}};}
static rt::NativeFunctionSpec function(core::SystemHostBridge &bridge,const std::string &name){
 for(auto &module:bridge.get_modules())if(module.name=="brookesia")for(auto &f:module.functions)if(f.name==name)return f;
 std::abort();
}
struct Result {unsigned calls=0;int64_t handle=0;std::string error;std::thread::id owner;};
static void acquire(core::SystemHostBridge &bridge,const std::string &name,Result &result,unsigned timeout=2000){
 auto guard=bridge.make_app_context_guard(7);
 function(bridge,"start_service_async").async_function({name,int64_t(timeout)},[&result](rt::NativeResult value){
  ++result.calls;result.owner=std::this_thread::get_id();if(value)result.handle=std::get<int64_t>(*value);else result.error=value.error();
 });
}
static void stop(core::SystemHostBridge &bridge,int64_t handle){auto guard=bridge.make_app_context_guard(7);assert(function(bridge,"stop_service").function({handle}));}
template<class Predicate>static void until(Predicate predicate){auto deadline=std::chrono::steady_clock::now()+5s;while(!predicate()){assert(std::chrono::steady_clock::now()<deadline);std::this_thread::sleep_for(1ms);}}
static void complete(core::SystemHostBridge &bridge,Result &result){until([&]{bridge.poll_service_starts();return result.calls;});}
#include "host_storage.hpp"
static void lifecycle_controls(){
 auto &manager=svc::ServiceManager::get_instance();auto device=std::make_shared<Controlled>("Device");device->block=true;assert(manager.add_service(device));
 auto bridge=std::make_unique<core::SystemHostBridge>();bridge->register_app_manifest(7,manifest());
 reject_lane_allocation=true;Result lane_failure;acquire(*bridge,"Device",lane_failure);
 assert(lane_allocation_failures==1&&!reject_lane_allocation&&lane_failure.calls==1&&!lane_failure.error.empty()&&!lane_failure.handle&&device->starts==0);
 Result old;auto before=std::chrono::steady_clock::now();acquire(*bridge,"Device",old);assert(std::chrono::steady_clock::now()-before<100ms);device->entered.wait();
 bridge->release_app_resources(7);bridge->unregister_app_manifest(7);bridge->register_app_manifest(7,manifest());
 Result fresh;acquire(*bridge,"Device",fresh);device->leave.signal();complete(*bridge,fresh);
 assert(fresh.handle>0&&fresh.owner==std::this_thread::get_id()&&old.calls==0);assert(device->start_thread!=fresh.owner);
 stop(*bridge,fresh.handle);until([&]{return device->stops>=1;});assert(device->start_thread==device->stop_thread);
 // Unregister alone revokes the old registration, even when the numeric ID is reused.
 manager.remove_service("Device");device=std::make_shared<Controlled>("Device");device->block=true;assert(manager.add_service(device));
 Result unregistered,replacement;acquire(*bridge,"Device",unregistered);device->entered.wait();bridge->unregister_app_manifest(7);bridge->register_app_manifest(7,manifest());acquire(*bridge,"Device",replacement);device->leave.signal();complete(*bridge,replacement);assert(unregistered.calls==0&&replacement.handle>0);stop(*bridge,replacement.handle);until([&]{return !device->is_running();});
 // Timeout is Owner-observed while a real hook remains in flight; no hard cancellation.
 manager.remove_service("Device");device=std::make_shared<Controlled>("Device");device->block=true;assert(manager.add_service(device));
 Result timeout;acquire(*bridge,"Device",timeout,20);device->entered.wait();std::this_thread::sleep_for(25ms);bridge->poll_service_starts();assert(timeout.calls==1&&!timeout.error.empty()&&timeout.handle==0&&device->stops==0);
 device->leave.signal();until([&]{return device->stops==1;});bridge->poll_service_starts();assert(timeout.calls==1);
 // Two genuine bindings retain the service until the final reference is released.
 Result a,b;acquire(*bridge,"Device",a);acquire(*bridge,"Device",b);complete(*bridge,a);complete(*bridge,b);auto stopped=device->stops.load();stop(*bridge,a.handle);std::this_thread::sleep_for(20ms);assert(device->stops==stopped);stop(*bridge,b.handle);until([&]{return device->stops>stopped;});
 // Slow final stop yields the Owner; a real concurrent manager bind waits for Stopping.
 device->block_stop=true;device->stop_entered.value=false;Result slow_stop;acquire(*bridge,"Device",slow_stop);complete(*bridge,slow_stop);
 auto start_count=device->starts.load();before=std::chrono::steady_clock::now();stop(*bridge,slow_stop.handle);assert(std::chrono::steady_clock::now()-before<100ms);device->stop_entered.wait();
 auto competing=std::async(std::launch::async,[&]{return manager.bind("Device");});
 assert(competing.wait_for(20ms)==std::future_status::timeout&&device->starts==start_count);
 device->stop_leave.signal();auto concurrent_binding=competing.get();assert(concurrent_binding&&device->starts==start_count+1);concurrent_binding.release();
 // Admission never queues denied names/manifests, and never returns a fake handle.
 Result denied;acquire(*bridge,"Storage",denied);assert(denied.calls==1&&denied.handle==0&&!denied.error.empty());
 bridge->register_app_manifest(7,{.id="denied"});Result undeclared;acquire(*bridge,"Device",undeclared);assert(undeclared.calls==1&&!undeclared.error.empty());bridge->register_app_manifest(7,manifest());
 // Dependency failure unwinds through the real manager and never publishes a handle.
 auto dep=std::make_shared<Controlled>("Dependency");dep->fail=true;auto agent=std::make_shared<Controlled>("AgentManager",std::vector<std::string>{"Dependency"});assert(manager.add_service(dep)&&manager.add_service(agent));
 Result failure;acquire(*bridge,"AgentManager",failure);complete(*bridge,failure);assert(!failure.error.empty()&&!failure.handle&&agent->starts==0);manager.remove_service("AgentManager");manager.remove_service("Dependency");
 // Bounded destructor retains standalone lane cleanup ownership while the hook is blocked.
 manager.remove_service("Device");device=std::make_shared<Controlled>("Device");device->block=true;assert(manager.add_service(device));Result deinit;acquire(*bridge,"Device",deinit);device->entered.wait();
 std::vector<Result> queued(31);for(auto &item:queued)acquire(*bridge,"Device",item);
 Result overflow;acquire(*bridge,"Device",overflow);assert(overflow.calls==1&&!overflow.error.empty()&&!overflow.handle);
 before=std::chrono::steady_clock::now();bridge.reset();auto elapsed=std::chrono::steady_clock::now()-before;assert(elapsed>=90ms&&elapsed<500ms&&device->stops==0&&deinit.calls==0);device->leave.signal();until([&]{return device->stops==1;});assert(device->start_thread==device->stop_thread);assert(device->starts==1);for(auto &item:queued)assert(item.calls==0);manager.remove_service("Device");
 std::cout<<"PASS lifecycle revoke reuse timeout dependencies shared-ref bounded-deinit; callbacks Owner; stops provider lane\n";
}
static void real_providers(){
 auto &manager=svc::ServiceManager::get_instance();auto storage=std::make_shared<Controlled>("Storage");assert(manager.add_service(storage));
 auto alias=[](auto &value){return std::shared_ptr<svc::ServiceBase>(&value,[](auto*){});};
 assert(manager.add_service(alias(svc::Device::get_instance())));assert(manager.add_service(alias(svc::SNTP::get_instance())));assert(manager.add_service(alias(esp_brookesia::agent::Manager::get_instance())));assert(manager.add_service(alias(svc::AudioPlayback::get_instance())));
 utils::PluginRegistry<hal::Device>::register_plugin<Hardware>("fixture",[]{return std::make_shared<Hardware>();});
 const char *names[]={"Device","AgentManager","AudioPlayback"};observe=true;
 for(int i=0;i<3;++i){
  core::SystemHostBridge bridge;bridge.register_app_manifest(7,manifest());slow_provider=i;Result result;
  auto before=std::chrono::steady_clock::now();acquire(bridge,names[i],result);assert(std::chrono::steady_clock::now()-before<100ms);
  until([&]{return entered[i]>0;});assert(result.calls==0);complete(bridge,result);assert(result.handle>0&&result.owner==std::this_thread::get_id());assert(std::chrono::steady_clock::now()-before>=500ms);
  stop(bridge,result.handle);until([&]{return exited[i]>0;});assert(starts[i]!=result.owner&&starts[i]==stops[i]);
  std::cout<<"PASS real provider "<<names[i]<<" cold500 Owner-yield start/stop same lane\n";
 }
 slow_provider=-1;Playback::fail=true;
 {core::SystemHostBridge bridge;bridge.register_app_manifest(7,manifest());Result partial_device,partial_agent,failed_audio;
  acquire(bridge,"Device",partial_device);acquire(bridge,"AgentManager",partial_agent);acquire(bridge,"AudioPlayback",failed_audio);
  complete(bridge,partial_device);complete(bridge,partial_agent);complete(bridge,failed_audio);
  assert(partial_device.handle>0&&partial_agent.handle>0&&!failed_audio.handle&&!failed_audio.error.empty());
  stop(bridge,partial_device.handle);stop(bridge,partial_agent.handle);
 }
 Playback::fail=false;assert(!svc::AudioPlayback::get_instance().is_running()&&!svc::Device::get_instance().is_running()&&!esp_brookesia::agent::Manager::get_instance().is_running());
 std::cout<<"PASS real partial success HAL.open failure; dependency and provider refs drained\n";
 observe=false;slow_provider=-1;
 manager.remove_service("Device");manager.remove_service("AgentManager");manager.remove_service("AudioPlayback");manager.remove_service("SNTP");manager.remove_service("Storage");utils::PluginRegistry<hal::Device>::remove_all_plugins();
}
static void actual_owner_and_js(const std::filesystem::path &root){
 auto &manager=svc::ServiceManager::get_instance();auto device=std::make_shared<Controlled>("Device");device->block=true;assert(manager.add_service(device));
 assert(manager.add_service(std::make_shared<HostStorage>(root)));
 (void)rt::js::Backend::get_instance();
 std::ofstream(root/"main.js")<<R"JS(
 globalThis.result=0;globalThis.failed=0;
 globalThis.brookesia_app={on_start(){result=0;brookesia.start_service_async('Device',2000).then(h=>result=h).catch(()=>failed++);return true;},on_stop(){return true;},snapshot(){return result;}};
 )JS";
 core::System system;auto &impl=*system.impl_;
 impl.task_scheduler_=std::make_shared<utils::TaskScheduler>();utils::TaskScheduler::StartConfig config;config.worker_configs.resize(1);assert(impl.task_scheduler_->start(config));assert(impl.configure_task_groups());
 auto bridge=std::make_shared<core::SystemHostBridge>(std::make_shared<rt::RuntimeFunctionBridge>(),impl.task_scheduler_);impl.host_bridge_=bridge;
 rt::Runtime runtime(bridge);assert(runtime.init());auto loaded=runtime.load_app({.type=rt::BackendType::JavaScript,.app_path=root.string(),.entry="main.js"});if(!loaded){std::cerr<<loaded.error()<<"\n";std::abort();}auto id=*loaded;bridge->register_app_manifest(id,manifest());
 auto app=[&](auto fn){auto result=impl.run_task_sync<std::expected<void,std::string>>(core::SYSTEM_APP_TASK_GROUP,[&]{fn();return std::expected<void,std::string>{};},std::unexpected("Owner post rejected"));assert(result);};
 auto before=std::chrono::steady_clock::now();app([&]{assert(runtime.start_app(id));auto started=runtime.call_function(id,"brookesia_app","on_start");assert(started&&std::get<bool>(*started));});assert(std::chrono::steady_clock::now()-before<100ms);device->entered.wait();
 auto snapshot=[&]{auto value=runtime.call_function(id,"brookesia_app","snapshot");assert(value);return std::get<int64_t>(*value);};
 assert(snapshot()==0);device->leave.signal();until([&]{return device->is_running();});
 // An off-Owner poll must not reach RuntimeJS, even with a ready binding.
 bridge->poll_service_starts();assert(snapshot()==0);
 until([&]{system.process_timers();return snapshot()>0;});assert(runtime.stop_app(id));until([&]{return !device->is_running();});
 // Scheduler shutdown must not turn Core's caller fallback into a JS completion.
 device->block=true;device->entered.value=false;device->leave.value=false;
 app([&]{assert(runtime.start_app(id));auto started=runtime.call_function(id,"brookesia_app","on_start");assert(started&&std::get<bool>(*started));});device->entered.wait();impl.task_scheduler_->stop();device->leave.signal();until([&]{return device->is_running();});
 system.process_timers();assert(snapshot()==0);bridge->release_app_resources(id);until([&]{return !device->is_running();});assert(runtime.stop_app(id));assert(runtime.unload_app(id));runtime.deinit();impl.host_bridge_.reset();bridge.reset();impl.task_scheduler_.reset();manager.remove_service("Device");manager.remove_service("Storage");
 std::cout<<"PASS real System Owner poll QuickJS Promise; off-Owner/stopped-scheduler no caller fallback; cleanup drained\n";
}
static void actual_core_deinit(){
 // Controlled bootstrap, as in the real Owner fixtures: real scheduler groups,
 // bridge and complete System::deinit, without installing a hardware GUI/App.
 auto &manager=svc::ServiceManager::get_instance();auto device=std::make_shared<Controlled>("Device");device->block=true;assert(manager.add_service(device));
 core::System system;auto &impl=*system.impl_;impl.task_scheduler_=std::make_shared<utils::TaskScheduler>();
 utils::TaskScheduler::StartConfig config;config.worker_configs.resize(1);assert(impl.task_scheduler_->start(config));assert(impl.configure_task_groups());
 impl.host_bridge_=std::make_shared<core::SystemHostBridge>(std::make_shared<rt::RuntimeFunctionBridge>(),impl.task_scheduler_);
 impl.host_bridge_->register_app_manifest(7,manifest());Result pending;
 auto admitted=impl.run_task_sync<std::expected<void,std::string>>(core::SYSTEM_APP_TASK_GROUP,[&]{acquire(*impl.host_bridge_,"Device",pending);return std::expected<void,std::string>{};},std::unexpected("Owner admission rejected"));assert(admitted);device->entered.wait();
 auto before=std::chrono::steady_clock::now();system.deinit();auto elapsed=std::chrono::steady_clock::now()-before;
 assert(elapsed>=90ms&&elapsed<500ms&&!impl.host_bridge_&&!impl.task_scheduler_&&pending.calls==0&&device->stops==0&&manager.is_running());
 std::cout<<"OBSERVE actual System::deinit returned with cleanup ownership retained; ServiceManager still running; callback revoked\n";
 device->leave.signal();until([&]{return device->stops==1&&!device->is_running();});assert(pending.calls==0&&device->start_thread==device->stop_thread&&manager.is_running());
 system.process_timers();assert(pending.calls==0);manager.remove_service("Device");
 std::cout<<"PASS actual System deinit late lane cleanup before ServiceManager deinit; no captured Impl\n";
}
int main(int argc,char **argv){assert(argc==2);auto &manager=svc::ServiceManager::get_instance();assert(manager.init()&&manager.start());lifecycle_controls();real_providers();actual_owner_and_js(std::filesystem::canonical(argv[1]));actual_core_deinit();manager.deinit();rt::RuntimeBackendRegistry::remove_all_plugins();std::cout<<"PASS async service binding lifecycle native\n";}
