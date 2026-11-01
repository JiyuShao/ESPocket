// SPDX-License-Identifier: Apache-2.0
// A test-only allocator observer; every Core/GUI/Scheduler body is unedited.
#include <atomic>
#include <cassert>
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

static std::atomic<bool> armed{false};
static bool inject=false;
static core::System *active_system=nullptr;
static std::weak_ptr<utils::TaskScheduler> scheduler;
static std::recursive_mutex backend_mutex;
static thread_local unsigned guard_depth=0;
static unsigned backend_destroy_count=0,allocation_count=0,product_init_count=0,product_deinit_count=0;
static bool gui_acquired=false,cleanup_on_gui_worker=false;
static std::thread::id init_thread;

void allocation_backend_destroyed(){
 ++backend_destroy_count;
 auto &impl=*active_system->impl_;
 assert(guard_depth>0);
 assert(impl.task_scheduler_ && impl.task_scheduler_->is_running());
 cleanup_on_gui_worker=impl.task_scheduler_->is_current_thread_in_group(core::SYSTEM_GUI_TASK_GROUP);
 assert(cleanup_on_gui_worker);
 std::fprintf(stderr,"OBSERVE real GUI backend destruction under guard on actual GUI worker before scheduler stop\n");
}
std::optional<gui::IBackend::ThreadGuard> allocation_thread_guard(){
 return gui::IBackend::ThreadGuard{
  []{backend_mutex.lock();++guard_depth;},
  []{assert(guard_depth);--guard_depth;backend_mutex.unlock();}};
}
#include "mock_backend.hpp"

// No allocating demangler, constructor throw, guessed ordinal or source edit.
// The allocator must see both the RuntimeFunctionBridge shared allocation and
// the complete real System::init caller. Retain the actual symbolized stack.
static bool target_allocation(){
 void *frames[48];int count=backtrace(frames,48);
 bool target=false,init=false;
 for(int i=0;i<count;++i){Dl_info info{};if(dladdr(frames[i],&info) && info.dli_sname){
  target=target || std::strstr(info.dli_sname,"__shared_ptr_emplaceIN13esp_brookesia7runtime21RuntimeFunctionBridgeE") ||
                    std::strstr(info.dli_sname,"_Sp_counted_ptr_inplaceIN13esp_brookesia7runtime21RuntimeFunctionBridgeE");
  init=init || std::strstr(info.dli_sname,"System4init");
 }}
 if(!target || !init)return false;
 armed=false;++allocation_count;
 assert(std::this_thread::get_id()==init_thread);
 auto &impl=*active_system->impl_;
 assert(impl.initializing_ && !impl.initialized_);
 assert(impl.task_scheduler_ && impl.task_scheduler_->is_running());
 assert(impl.gui_runtime_ && !impl.host_bridge_ && !impl.runtime_);
 gui_acquired=true;scheduler=impl.task_scheduler_;
 std::fprintf(stderr,"TARGET actual RuntimeFunctionBridge make_shared allocation; GUI acquired; real scheduler running; mode=%s\n",inject?"bad_alloc":"positive");
 backtrace_symbols_fd(frames,count,2);
 return true;
}
void *operator new(std::size_t size){
 static thread_local bool observing=false;
 if(armed.load() && !observing){
  observing=true;bool target=target_allocation();observing=false;
  if(target && inject)throw std::bad_alloc();
 }
 if(void *p=std::malloc(size?size:1))return p;
 throw std::bad_alloc();
}
void operator delete(void*p)noexcept{std::free(p);}
void operator delete(void*p,std::size_t)noexcept{std::free(p);}

// Explicit host file transport. ServiceManager, helper dispatch and Core storage
// remain real; no fake Scheduler/GUI/Core lifecycle implementation is present.
class HostStorage final:public svc::ServiceBase {
 std::filesystem::path root_;
 std::filesystem::path checked(const svc::FunctionParameterMap&p){
  auto path=std::filesystem::weakly_canonical(std::get<std::string>(p.at("Path")));
  auto relative=path.lexically_relative(root_);
  if(relative.empty() || *relative.begin()=="..")throw std::runtime_error("outside attempt");
  return path;
 }
public:
 explicit HostStorage(std::filesystem::path root):ServiceBase({.name="Storage",.description="Host POSIX transport",.version="0.0.0"}),root_(std::move(root)){}
 std::vector<svc::FunctionSchema> get_function_schemas()override{
  using namespace svc;
  return {{.name="FSStat",.parameters={{.name="Path",.type=FunctionValueType::String}},.require_scheduler=false,.return_value=FunctionReturnSchema{.type=FunctionValueType::Object}},
          {.name="FSMkdir",.parameters={{.name="Path",.type=FunctionValueType::String}},.require_scheduler=false}};
 }
 FunctionHandlerList get_function_handlers()override{
  return {[this](svc::FunctionParameterMap&&p){auto path=checked(p);bool exists=std::filesystem::exists(path);return svc::FunctionResult{.success=true,.data=boost::json::object{{"type",std::filesystem::is_directory(path)?"Directory":exists?"File":"Missing"},{"exists",exists},{"size",0},{"mtime_ms",0}}};},
          [this](svc::FunctionParameterMap&&p){std::filesystem::create_directories(checked(p));return svc::FunctionResult{.success=true};}};
 }
};
class Product final:public core::System {
 std::expected<void,std::string> on_init()override{++product_init_count;return {};}
 void on_deinit()override{++product_deinit_count;assert(!impl_->task_scheduler_ && !impl_->gui_runtime_);}
};
int main(int argc,char**argv){
 assert(argc==3);std::filesystem::path root=std::filesystem::canonical(argv[1]);inject=std::string(argv[2])=="bad_alloc";
 auto &backend=esp_brookesia::runtime::js::Backend::get_instance();
 assert(backend.get_type()==esp_brookesia::runtime::BackendType::JavaScript);
 auto &services=svc::ServiceManager::get_instance();assert(services.init());
 auto storage=std::make_shared<HostStorage>(root);assert(services.add_service(storage));
 // Actual pinned Device service, with no acquired HAL interfaces or polling.
 auto device=std::shared_ptr<svc::ServiceBase>(&svc::Device::get_instance(),[](svc::ServiceBase*){});
 assert(services.add_service(device));
 Product system;active_system=&system;init_thread=std::this_thread::get_id();
 core::System::Config config;config.gui_backend=std::make_unique<MockBackend>();
 config.install_registered_apps=false;config.install_package_apps=false;
 config.storage.internal_override=core::StorageVolume{.id="internal",.root_path=(root/"storage").string(),.available=true};
 bool allocation_failed=false;
 armed=true;
 try{auto result=system.init(std::move(config));if(!result)std::cerr<<"INIT ERROR "<<result.error()<<'\n';assert(result);}
 catch(const std::bad_alloc&){allocation_failed=true;std::fprintf(stderr,"OBSERVE bad_alloc propagated after actual FunctionGuard cleanup\n");}
 armed=false;
 assert(allocation_count==1 && gui_acquired);
 auto &impl=*system.impl_;
 if(inject){
  assert(allocation_failed && product_init_count==0 && product_deinit_count==0);
 }else{
  assert(!allocation_failed && product_init_count==1 && product_deinit_count==0);
  assert(impl.initialized_ && !impl.initializing_ && impl.gui_runtime_ && impl.task_scheduler_->is_running());
  assert(impl.host_bridge_ && impl.runtime_function_bridge_ && impl.runtime_);
  system.deinit();assert(product_deinit_count==1);
 }
 assert(!impl.initialized_ && !impl.initializing_ && !impl.task_scheduler_ && !impl.gui_runtime_);
 assert(!impl.host_bridge_ && !impl.runtime_function_bridge_ && !impl.runtime_);
 assert(!impl.system_service_ && !impl.gui_service_ && !impl.timer_service_);
 assert(!impl.system_service_added_ && !impl.gui_service_added_ && !impl.timer_service_added_);
 assert(backend_destroy_count==1 && cleanup_on_gui_worker && scheduler.expired());
 assert(services.get_service("Storage")==storage);
 assert(services.get_service("Device")==device);
 assert(!services.get_service(BROOKESIA_SYSTEM_CORE_SERVICE_NAME));
 assert(!services.get_service(BROOKESIA_SYSTEM_CORE_GUI_SERVICE_NAME));
 assert(!services.get_service(BROOKESIA_SYSTEM_CORE_TIMER_SERVICE_NAME));
 // Idempotent cleanup observation is not a same-object retry promise.
 system.deinit();assert(backend_destroy_count==1 && product_deinit_count==(inject?0:1));
 services.deinit();esp_brookesia::runtime::RuntimeBackendRegistry::remove_all_plugins();
 std::cout<<"PASS real Core init allocation mode="<<argv[2]<<" target_allocations="<<allocation_count<<" backend_destroyed="<<backend_destroy_count<<" scheduler_expired="<<scheduler.expired()<<" product_init="<<product_init_count<<" product_deinit="<<product_deinit_count<<'\n';
}
