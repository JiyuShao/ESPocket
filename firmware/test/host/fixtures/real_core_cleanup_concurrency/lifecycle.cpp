// SPDX-License-Identifier: Apache-2.0
// Whole real Core/Scheduler/GUI TUs; only hardware and host storage are seams.
#include <atomic>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <dlfcn.h>
#include <execinfo.h>
#include <filesystem>
#include <iostream>
#include <mutex>
#include <new>
#include <thread>
#include "private/system/impl.hpp"
#include "brookesia/service_manager.hpp"
#include "brookesia/runtime_js.hpp"
#include "brookesia/service_device/service_device.hpp"
namespace core=esp_brookesia::system::core;
namespace utils=esp_brookesia::lib_utils;
namespace svc=esp_brookesia::service;
namespace gui=esp_brookesia::gui;
using namespace std::chrono_literals;
struct Gate {
 std::mutex mutex;std::condition_variable cv;bool value=false;
 void signal(){std::lock_guard lock(mutex);value=true;cv.notify_all();}
 void wait(){std::unique_lock lock(mutex);assert(cv.wait_for(lock,10s,[&]{return value;}));}
};
static core::System *active_system=nullptr;
static std::weak_ptr<utils::TaskScheduler> scheduler;
static std::recursive_mutex backend_mutex;
static thread_local unsigned depth=0;
static std::atomic<unsigned> locks{0},unlocks{0},destroyed{0},hits{0},sequence{0};
static std::atomic<bool> armed{false},throw_lock{false},observe_contention{false},done{false};
static Gate lock_attempt,stop_hook;
static std::thread::id caller;
static std::string mode;
static unsigned product_init=0,product_deinit=0;
static bool worker_cleanup=false;
void allocation_backend_destroyed(){
 ++destroyed;auto &impl=*active_system->impl_;
 if(mode=="guard_throw_init"){
  assert(std::this_thread::get_id()==caller && depth==0 && !impl.gui_runtime_);
  assert(impl.task_scheduler_ && impl.task_scheduler_->is_running());
  std::fprintf(stderr,"OBSERVE input backend unacquired; init FunctionGuard releases on caller\n");
 }else if(mode=="post_reject"){
  assert(depth>0 && !impl.task_scheduler_);
  // SystemHostBridge retains its shared Scheduler until later in deinit. The
  // safety boundary here is stopped workers, not premature control-block expiry.
  auto stopped=scheduler.lock();assert(stopped && !stopped->is_running());
  std::fprintf(stderr,"OBSERVE fallback guard depth=%u Core_scheduler=0 retained_scheduler_running=0 caller=1\n",depth);
  assert(std::this_thread::get_id()==caller && hits==1);
  std::fprintf(stderr,"OBSERVE guarded caller fallback after Scheduler stop\n");
 }else{
  assert(depth>0 && impl.task_scheduler_ && impl.task_scheduler_->is_running());
  worker_cleanup=impl.task_scheduler_->is_current_thread_in_group(core::SYSTEM_GUI_TASK_GROUP);
  assert(worker_cleanup);
  std::fprintf(stderr,"OBSERVE guarded real GUI worker destruction before Scheduler stop\n");
 }
}
std::optional<gui::IBackend::ThreadGuard> allocation_thread_guard(){
 scheduler=active_system->impl_->task_scheduler_;
 return gui::IBackend::ThreadGuard{[]{
  if(throw_lock.exchange(false)){std::fprintf(stderr,"OBSERVE acquisition throws before ownership\n");throw std::runtime_error("hardware acquisition control");}
  if(observe_contention.load())lock_attempt.signal();
  backend_mutex.lock();++depth;++locks;
 },[]{assert(depth);--depth;++unlocks;backend_mutex.unlock();}};
}
#include "mock_backend.hpp"
#include "host_storage.hpp"
static bool allocation_site(){
 void *frames[64];int count=backtrace(frames,64);bool deinit=false,sync=false,create=false;
 for(int i=0;i<count;++i){Dl_info info{};if(dladdr(frames[i],&info)&&info.dli_sname){
  deinit=deinit||std::strstr(info.dli_sname,"System6deinit");
  sync=sync||std::strstr(info.dli_sname,"run_task_sync");
  create=create||std::strstr(info.dli_sname,"create_handle");
 }}
 Dl_info caller_info{};if(count<3||!dladdr(frames[2],&caller_info)||!caller_info.dli_sname)return false;
 const char *symbol=caller_info.dli_sname;
 bool exact=std::strstr(symbol,"__shared_ptr_emplaceIN13esp_brookesia9lib_utils13TaskScheduler4Impl10TaskHandleE")||
            std::strstr(symbol,"_Sp_counted_ptr_inplaceIN13esp_brookesia9lib_utils13TaskScheduler4Impl10TaskHandleE");
 if(!(exact&&std::strstr(symbol,"allocate")&&deinit&&sync&&create))return false;
 assert(std::this_thread::get_id()==caller && ++hits==1);
 auto &impl=*active_system->impl_;
 assert(impl.task_scheduler_->is_running() && impl.gui_runtime_ && impl.apps_.empty() && !impl.started_);
 std::fprintf(stderr,"SITE exact TaskHandle allocation; actual create_handle/run_task_sync/System::deinit; running=1 hits=1\n");
 backtrace_symbols_fd(frames,count,2);return true;
}
void *operator new(std::size_t n){
 static thread_local bool observing=false;bool reject=false;
 if(armed&&!observing){observing=true;reject=allocation_site();observing=false;}
 if(reject){armed=false;throw std::bad_alloc();}
 if(void*p=std::malloc(n?n:1))return p;throw std::bad_alloc();
}
void operator delete(void*p)noexcept{std::free(p);}
void operator delete(void*p,std::size_t)noexcept{std::free(p);}
class Product final:public core::System {
 std::expected<void,std::string> on_init()override{++product_init;return {};}
 void on_stop()override{stop_hook.signal();}
 void on_deinit()override{++product_deinit;assert(!impl_->task_scheduler_&&!impl_->gui_runtime_);}
};
int main(int argc,char**argv){
 assert(argc==3);auto root=std::filesystem::canonical(argv[1]);mode=argv[2];caller=std::this_thread::get_id();
 auto &backend=esp_brookesia::runtime::js::Backend::get_instance();
 assert(backend.get_type()==esp_brookesia::runtime::BackendType::JavaScript);
 auto &services=svc::ServiceManager::get_instance();assert(services.init());
 auto storage=std::make_shared<HostStorage>(root);assert(services.add_service(storage));
 auto device=std::shared_ptr<svc::ServiceBase>(&svc::Device::get_instance(),[](svc::ServiceBase*){});assert(services.add_service(device));
 Product system;active_system=&system;
 core::System::Config config;config.gui_backend=std::make_unique<MockBackend>();
 config.install_registered_apps=false;config.install_package_apps=false;
 config.storage.internal_override=core::StorageVolume{.id="internal",.root_path=(root/"storage").string(),.available=true};
 throw_lock=mode=="guard_throw_init";bool threw=false;
 try{auto result=system.init(std::move(config));if(!result)std::cerr<<result.error()<<'\n';assert(result);}
 catch(const std::runtime_error&e){assert(mode=="guard_throw_init" && std::string(e.what())=="hardware acquisition control");threw=true;}
 auto &impl=*system.impl_;
 if(mode=="guard_throw_init")assert(threw && product_init==0 && product_deinit==0);
 else{
  assert(impl.initialized_ && impl.task_scheduler_->is_running());scheduler=impl.task_scheduler_;
  if(mode=="callback_stop"){
   assert(system.start());Gate entered,release;std::atomic<unsigned>first{0},late{0},returned{0},delayed{0};
   assert(impl.post_task(core::SYSTEM_APP_TASK_GROUP,[&]{entered.signal();release.wait();first=++sequence;}));entered.wait();
   assert(impl.post_task(core::SYSTEM_APP_TASK_GROUP,[&]{assert(first==1);late=++sequence;}));
   auto resource=std::make_shared<int>(7);std::weak_ptr<int>pending=resource;
   assert(impl.task_scheduler_->post_delayed([resource,&delayed]{++delayed;},600000,nullptr,core::SYSTEM_APP_TASK_GROUP));resource.reset();
   std::thread stopper([&]{system.stop();returned=++sequence;done=true;});stop_hook.wait();
   // Actual strand queue admission proves stop's drain is behind both held callbacks.
   const auto deadline=std::chrono::steady_clock::now()+10s;
   while(impl.task_scheduler_->get_group_task_count(core::SYSTEM_APP_TASK_GROUP)<4){assert(std::chrono::steady_clock::now()<deadline);std::this_thread::yield();}
   assert(!done && first==0 && late==0 && returned==0 && !pending.expired());
   std::fprintf(stderr,"OBSERVE held callback + queued callback + pending timer + real stop drain admitted; stop blocked\n");
   release.signal();stopper.join();assert(first==1 && late==2 && returned==3 && !impl.started_ && !impl.stop_cleanup_failed_);
   system.deinit();assert(pending.expired() && delayed==0);
   std::fprintf(stderr,"OBSERVE bounded FIFO drain first=1 queued=2 stop=3; delayed capture canceled/released; no resurrection\n");
  }else if(mode=="gui_contention"){
   backend_mutex.lock();observe_contention=true;
   std::thread cleaner([&]{system.deinit();done=true;});lock_attempt.wait();
   assert(!done && destroyed==0);std::fprintf(stderr,"OBSERVE real GUI guard acquisition waiting on externally held backend mutex\n");
   backend_mutex.unlock();cleaner.join();observe_contention=false;assert(done);
  }else if(mode=="post_reject"){
   // No Apps, no start, no overlay: final GUI runtime cleanup is the only sync post.
   assert(impl.apps_.empty() && !impl.started_);armed=true;system.deinit();armed=false;assert(hits==1);
  }else{assert(mode=="positive");system.deinit();}
 }
 assert(!impl.initialized_&&!impl.initializing_&&!impl.task_scheduler_&&!impl.gui_runtime_);
 assert(!impl.runtime_&&!impl.host_bridge_&&!impl.runtime_function_bridge_);
 assert(!impl.system_service_&&!impl.gui_service_&&!impl.timer_service_);
 assert(destroyed==1 && scheduler.expired() && locks==unlocks);
 assert(product_init==(threw?0:1) && product_deinit==(threw?0:1));
 system.deinit();assert(destroyed==1);
 assert(services.get_service("Storage")==storage && services.get_service("Device")==device);
 assert(!services.get_service(BROOKESIA_SYSTEM_CORE_SERVICE_NAME));
 assert(!services.get_service(BROOKESIA_SYSTEM_CORE_GUI_SERVICE_NAME));
 assert(!services.get_service(BROOKESIA_SYSTEM_CORE_TIMER_SERVICE_NAME));
 services.deinit();esp_brookesia::runtime::RuntimeBackendRegistry::remove_all_plugins();
 std::cout<<"PASS real Core cleanup mode="<<mode<<" backend_destroyed="<<destroyed<<" balanced_locks="<<locks<<" worker_cleanup="<<worker_cleanup<<" rejection_hits="<<hits<<" live_owner=1\n";
}
