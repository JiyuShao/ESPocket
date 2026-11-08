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

enum Boundary { Scheduler, GuiRuntime, HostBridge, FunctionBridge, RuntimeOwner, SystemService, GuiService, TimerService, BoundaryCount };
struct Site {const char *name,*type;bool shared;};
static constexpr Site sites[] = {
 {"task_scheduler","N13esp_brookesia9lib_utils13TaskSchedulerE",true},
 {"gui_runtime","N13esp_brookesia3gui7RuntimeE",false},
 {"host_bridge","N13esp_brookesia6system4core16SystemHostBridgeE",true},
 {"function_bridge","N13esp_brookesia7runtime21RuntimeFunctionBridgeE",true},
 {"runtime","N13esp_brookesia7runtime7RuntimeE",false},
 {"system_service","N13esp_brookesia6system4core13SystemServiceE",true},
 {"gui_service","N13esp_brookesia6system4core10GuiServiceE",true},
 {"timer_service","N13esp_brookesia6system4core12TimerServiceE",true},
};
struct Allocation {std::atomic<void*> address{nullptr};std::atomic<unsigned> hits{0},allocated{0},freed{0};};
static Allocation allocations[BoundaryCount];
static std::atomic<bool> armed{false};
static bool inject=false;
static unsigned selected=FunctionBridge;
static core::System *active_system=nullptr;
static std::weak_ptr<utils::TaskScheduler> scheduler;
static std::recursive_mutex backend_mutex;
static thread_local unsigned guard_depth=0;
static std::atomic<unsigned> backend_destroy_count{0};
static unsigned allocation_count=0,product_init_count=0,product_deinit_count=0;
static bool gui_acquired=false,cleanup_on_gui_worker=false;
static std::thread::id init_thread;

void allocation_backend_destroyed(){
 ++backend_destroy_count;
 auto &impl=*active_system->impl_;
 if(inject && selected<=GuiRuntime){
  // The input backend was not acquired by a GUI Runtime. FunctionGuard resets
  // Config's still-owned backend before deinit, on the original init thread.
  assert(!impl.gui_runtime_ && std::this_thread::get_id()==init_thread && guard_depth==0);
  assert(bool(impl.task_scheduler_)==(selected==GuiRuntime));
  std::fprintf(stderr,"OBSERVE unacquired input backend released before GUI ownership\n");
 }else{
  assert(guard_depth>0);
  assert(impl.task_scheduler_ && impl.task_scheduler_->is_running());
  cleanup_on_gui_worker=impl.task_scheduler_->is_current_thread_in_group(core::SYSTEM_GUI_TASK_GROUP);
  assert(cleanup_on_gui_worker);
  std::fprintf(stderr,"OBSERVE real GUI backend destruction under guard on actual GUI worker before scheduler stop\n");
 }
}
std::optional<gui::IBackend::ThreadGuard> allocation_thread_guard(){
 return gui::IBackend::ThreadGuard{
  []{backend_mutex.lock();++guard_depth;},
  []{assert(guard_depth);--guard_depth;backend_mutex.unlock();}};
}
#include "mock_backend.hpp"

// Match the immediate allocator caller's exact allocated type, plus the real
// System::init stack. Looking only at an outer make_shared frame could mistake
// allocations inside the target constructor for the control block itself.
static bool matches(const char *symbol,const Site &site){
 char token[256];
 if(site.shared){
  std::snprintf(token,sizeof(token),"__shared_ptr_emplaceI%s",site.type);
  bool exact=std::strstr(symbol,token);
  std::snprintf(token,sizeof(token),"_Sp_counted_ptr_inplaceI%s",site.type);
  return (exact || std::strstr(symbol,token)) &&
         (std::strstr(symbol,"allocate") || std::strstr(symbol,"8allocate"));
 }
 auto unique=std::strstr(symbol,"make_unique");if(!unique)return false;
 auto first=std::strchr(unique,'I');if(!first)return false;
 return std::strncmp(first+1,site.type,std::strlen(site.type))==0;
}
static int observe_allocation(){
 void *frames[48];int count=backtrace(frames,48);bool init=false;
 for(int i=0;i<count;++i){Dl_info info{};if(dladdr(frames[i],&info) && info.dli_sname)
  init=init || std::strstr(info.dli_sname,"System4init");}
 Dl_info caller{};
 if(!init || count<3 || !dladdr(frames[2],&caller) || !caller.dli_sname)return -1;
 int index=-1;
 for(unsigned i=0;i<BoundaryCount;++i)if(matches(caller.dli_sname,sites[i])){assert(index<0);index=i;}
 if(index<0)return -1;
 auto &entry=allocations[index];assert(++entry.hits==1);
 assert(std::this_thread::get_id()==init_thread);
 auto &impl=*active_system->impl_;
 assert(impl.initializing_ && !impl.initialized_);
 assert(bool(impl.task_scheduler_)==(index!=Scheduler));
 if(impl.task_scheduler_){assert(impl.task_scheduler_->is_running());scheduler=impl.task_scheduler_;}
 assert(bool(impl.gui_runtime_)==(index>=HostBridge));
 assert(bool(impl.host_bridge_)==(index>=RuntimeOwner));
 assert(bool(impl.runtime_function_bridge_)==(index>=RuntimeOwner));
 assert(bool(impl.runtime_)==(index>=SystemService));
 assert(bool(impl.system_service_)==(index>=GuiService));
 assert(bool(impl.gui_service_)==(index>=TimerService));
 assert(!impl.timer_service_);
 if(index==HostBridge)assert(allocations[FunctionBridge].allocated==1);
 if(unsigned(index)==selected){++allocation_count;gui_acquired=bool(impl.gui_runtime_);}
 std::fprintf(stderr,"SITE exact allocation=%s scheduler=%d gui=%d host=%d runtime=%d services=%d%d0 selected=%d\n",
  sites[index].name,bool(impl.task_scheduler_),bool(impl.gui_runtime_),bool(impl.host_bridge_),bool(impl.runtime_),bool(impl.system_service_),bool(impl.gui_service_),unsigned(index)==selected);
 if(index==FunctionBridge)std::fprintf(stderr,"TARGET actual RuntimeFunctionBridge make_shared allocation; GUI acquired; real scheduler running; mode=%s\n",inject?"bad_alloc":"positive");
 backtrace_symbols_fd(frames,count,2);
 return index;
}
void *operator new(std::size_t size){
 static thread_local bool observing=false;int index=-1;
 if(armed.load() && !observing){observing=true;index=observe_allocation();observing=false;}
 if(index>=0 && unsigned(index)==selected && inject){armed=false;throw std::bad_alloc();}
 if(void *p=std::malloc(size?size:1)){
  if(index>=0){++allocations[index].allocated;allocations[index].address=p;}
  return p;
 }
 throw std::bad_alloc();
}
static void deallocate(void *p){
 if(p)for(auto &entry:allocations){void *expected=p;if(entry.address.compare_exchange_strong(expected,nullptr)){++entry.freed;break;}}
 std::free(p);
}
void operator delete(void*p)noexcept{deallocate(p);}
void operator delete(void*p,std::size_t)noexcept{deallocate(p);}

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
 assert(argc==3);std::filesystem::path root=std::filesystem::canonical(argv[1]);std::string mode=argv[2];
 inject=mode!="positive";
 if(mode!="positive" && mode!="bad_alloc"){
  bool found=false;for(unsigned i=0;i<BoundaryCount;++i)if(mode==std::string("bad_alloc_")+sites[i].name){selected=i;found=true;}
  assert(found);
 }
 auto &backend=esp_brookesia::runtime::js::Backend::get_instance();
 assert(backend.get_type()==esp_brookesia::runtime::BackendType::JavaScript);
 auto &services=svc::ServiceManager::get_instance();assert(services.init());
 auto storage=std::make_shared<HostStorage>(root);assert(services.add_service(storage));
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
 assert(allocation_count==1 && gui_acquired==(!inject || selected>=HostBridge));
 auto &impl=*system.impl_;
 if(inject){
  assert(allocation_failed && product_init_count==0 && product_deinit_count==0);
 }else{
  assert(!allocation_failed && product_init_count==1 && product_deinit_count==0);
  assert(impl.initialized_ && !impl.initializing_ && impl.gui_runtime_ && impl.task_scheduler_->is_running());
  assert(impl.host_bridge_ && impl.runtime_function_bridge_ && impl.runtime_);
  for(auto &entry:allocations)assert(entry.hits==1 && entry.allocated==1);
  system.deinit();assert(product_deinit_count==1);
 }
 // Same System/Impl still alive. A fault mode has not explicitly deinitialized
 // or destroyed it: these checks prove cleanup by the actual init FunctionGuard.
 assert(!impl.initialized_ && !impl.initializing_ && !impl.task_scheduler_ && !impl.gui_runtime_);
 assert(!impl.host_bridge_ && !impl.runtime_function_bridge_ && !impl.runtime_);
 assert(!impl.system_service_ && !impl.gui_service_ && !impl.timer_service_);
 assert(!impl.system_service_added_ && !impl.gui_service_added_ && !impl.timer_service_added_);
 assert(backend_destroy_count==1 && scheduler.expired());
 assert(cleanup_on_gui_worker==(!inject || selected>=HostBridge));
 // A weak observer keeps only the Scheduler control block, never its object.
 // Expiry above proves object destruction; release it before checking free.
 scheduler.reset();
 for(unsigned i=0;i<BoundaryCount;++i){
  assert(allocations[i].allocated==allocations[i].freed);
  if(inject && i==selected)assert(allocations[i].hits==1 && allocations[i].allocated==0);
  std::fprintf(stderr,"RESOURCE allocation=%s hits=%u allocated=%u freed=%u live_owner=1\n",sites[i].name,allocations[i].hits.load(),allocations[i].allocated.load(),allocations[i].freed.load());
 }
 assert(services.get_service("Storage")==storage && services.get_service("Device")==device);
 assert(!services.get_service(BROOKESIA_SYSTEM_CORE_SERVICE_NAME));
 assert(!services.get_service(BROOKESIA_SYSTEM_CORE_GUI_SERVICE_NAME));
 assert(!services.get_service(BROOKESIA_SYSTEM_CORE_TIMER_SERVICE_NAME));
 system.deinit();assert(backend_destroy_count==1 && product_deinit_count==(inject?0:1));
 services.deinit();esp_brookesia::runtime::RuntimeBackendRegistry::remove_all_plugins();
 std::cout<<"PASS real Core init allocation mode="<<argv[2]<<" target_allocations="<<allocation_count<<" backend_destroyed="<<backend_destroy_count<<" scheduler_expired="<<scheduler.expired()<<" product_init="<<product_init_count<<" product_deinit="<<product_deinit_count<<'\n';
}
