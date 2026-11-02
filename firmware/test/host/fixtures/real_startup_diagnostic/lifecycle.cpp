// Real Core lifecycle plus explicitly controlled product assembly / hardware boundaries.
#include <atomic>
#include <cassert>
#include <filesystem>
#include <iostream>
#include <mutex>
#include "private/system/impl.hpp"
#include "brookesia/service_manager.hpp"
#include "brookesia/runtime_js.hpp"
#include "brookesia/service_device/service_device.hpp"
namespace core=esp_brookesia::system::core;
namespace utils=esp_brookesia::lib_utils;
namespace svc=esp_brookesia::service;
namespace gui=esp_brookesia::gui;
static core::System* active_system=nullptr;
static unsigned backend_destroyed=0,guard_locks=0,guard_unlocks=0,guard_depth=0;
static std::recursive_mutex backend_mutex;
static std::weak_ptr<utils::TaskScheduler> scheduler;
void allocation_backend_destroyed(){assert(active_system && guard_depth && active_system->impl_->task_scheduler_->is_running());++backend_destroyed;}
std::optional<gui::IBackend::ThreadGuard> allocation_thread_guard(){return gui::IBackend::ThreadGuard{[]{backend_mutex.lock();++guard_depth;++guard_locks;},[]{assert(guard_depth);--guard_depth;++guard_unlocks;backend_mutex.unlock();}};}
#include "mock_backend.hpp"
#include "host_storage.hpp"
#include "boundary.hpp"
static std::filesystem::path case_root;
static unsigned init_calls=0,start_calls=0,hook_init=0,hook_start=0,hook_stop=0;
static bool fail_init=true,healthy=false;
static std::string requested_mode;
static void assert_core_clean(core::System& s){auto& i=*s.impl_;assert(!i.initialized_ && !i.initializing_ && !i.started_);assert(!i.task_scheduler_ && !i.gui_runtime_ && !i.host_bridge_ && !i.runtime_ && !i.runtime_function_bridge_);assert(!i.system_service_ && !i.gui_service_ && !i.timer_service_);assert(!i.system_service_added_ && !i.gui_service_added_ && !i.timer_service_added_);assert(scheduler.expired());assert(guard_locks==guard_unlocks && backend_destroyed==1);}
namespace espocket {
class System final: public core::System {
public:
 bool startup_failed_=false,display_started_=false;
 std::atomic_bool stopping_{false};
 uint32_t display_width_=0,display_height_=0,display_output_id_=0;
 svc::DiagnosticBinding display_binding_;
 std::unique_ptr<semantic::Brightness> brightness_;
 System(){assert(!active_system);active_system=this;}
 ~System(){core::System::deinit();stop_display();active_system=nullptr;}
 // Controlled assembly adapter: bypass HAL/fonts/package/bootstrap only. The fatal
 // init admission guard is an exact, separately hashed source fragment.
 std::expected<void,std::string> init(){
#include "fatal_guard.inc"
  ++init_calls;
  auto display=start_display();if(!display)return display;
  utils::FunctionGuard cleanup([this]{stop_display();});
  core::System::Config c;c.gui_backend=std::make_unique<MockBackend>();c.install_registered_apps=false;c.install_package_apps=false;
  c.storage.internal_override=core::StorageVolume{.id="internal",.root_path=(case_root/"storage").string(),.available=true};
  auto result=core::System::init(std::move(c));if(!result)return result;
  cleanup.release();return {};
 }
 std::expected<void,std::string> start(){++start_calls;return core::System::start();}
 std::expected<void,std::string> on_init()override{++hook_init;scheduler=impl_->task_scheduler_;assert(impl_->gui_runtime_ && impl_->runtime_ && impl_->host_bridge_);mode=requested_mode;if(fail_init)return std::unexpected("causal-core-on_init-error");return {};}
 std::expected<void,std::string> on_start()override{++hook_start;mode=requested_mode;if(healthy)return {};return std::unexpected("causal-core-on_start-error");}
 void on_stop()override{++hook_stop;if(mode!="retained")stop_display();}
 void report_startup_failure(std::string_view);
 std::expected<void,std::string> start_display();
 void stop_display();
};
#define ServiceManager DiagnosticServiceManager
#include "display_methods.inc"
#undef ServiceManager
}
// app_main's complete body is retained, including its actual static System lifetime.
static void log_heap(const char*){}
#include "app_main.inc"
int main(int argc,char** argv){
 assert(argc==4);case_root=std::filesystem::canonical(argv[1]);mode=argv[2];std::string phase=argv[3];fail_init=phase=="init";healthy=phase=="normal";
 auto& b=esp_brookesia::runtime::js::Backend::get_instance();assert(b.get_type()==esp_brookesia::runtime::BackendType::JavaScript);
 auto& services=svc::ServiceManager::get_instance();assert(services.init());auto storage=std::make_shared<HostStorage>(case_root);assert(services.add_service(storage));
 auto device=std::shared_ptr<svc::ServiceBase>(&svc::Device::get_instance(),[](svc::ServiceBase*){});assert(services.add_service(device));
 // Initial display acquisition succeeds. Injection applies only when fatal report
 // reacquires after actual Core failure cleanup, or to the retained start source.
 const std::string requested=mode;requested_mode=mode;mode="initial";
 // on_init/on_start hook switches this controlled boundary before app_main reports.
 app_main();
 if(healthy){
  auto* product=static_cast<espocket::System*>(active_system);
  assert(!product->startup_failed_ && !product->stopping_ && product->impl_->initialized_ && product->impl_->started_);
  assert(hook_init==1 && hook_start==1 && source_live && binding_live);
  assert(log_text.find("ESPocket started")!=std::string::npos && log_text.find("Critical startup failure")==std::string::npos);
  product->core::System::deinit();product->stop_display();assert_core_clean(*product);
  assert(!source_live && !binding_live && binds==releases && source_starts==source_stops);
  services.deinit();esp_brookesia::runtime::RuntimeBackendRegistry::remove_all_plugins();
  std::cout<<"PASS healthy fresh-process startup normal init=1 start=1\n";return 0;
 }
 assert(active_system && static_cast<espocket::System*>(active_system)->startup_failed_ && static_cast<espocket::System*>(active_system)->stopping_);
 const bool retained=(requested=="visible" || requested=="retained" || requested=="no_backlight");
 assert_core_clean(*active_system);
 assert(hook_init==1 && active_system->list_apps().empty());
 auto blocked_start=active_system->core::System::start();assert(!blocked_start && hook_start==(fail_init?0:1));
 assert(start_calls==(fail_init?0:1) && hook_start==(fail_init?0:1));
 const std::string reason=fail_init?"causal-core-on_init-error":"causal-core-on_start-error";
 assert(log_text.find(reason)!=std::string::npos && log_text.find("explicit device restart required")!=std::string::npos);
 assert(source_live==retained && binding_live==retained && static_cast<espocket::System*>(active_system)->display_started_==retained);
 // Exact counts are checked before teardown while a successful fatal page is held.
 if(requested=="retained"){assert(binds==1 && releases==0 && source_starts==1 && source_stops==0);}
 else {
  const bool no_binding=requested=="service" || requested=="binding";
  const bool source_attempt=retained || requested=="source" || requested=="role" || requested=="gui_lock" || requested=="screen" || requested=="label";
  assert(binds==(no_binding?1u:2u) && releases==(retained?1u:binds));
  assert(source_starts==(source_attempt?2u:1u));
  assert(source_stops==(source_attempt && requested!="source" && !retained?2u:1u));
 }
 const bool gui_attempt=retained || requested=="gui_lock" || requested=="screen" || requested=="label";
 assert(locks==unsigned(gui_attempt) && unlocks==unsigned(gui_attempt && requested!="gui_lock"));
 if(!retained){
  std::string expected;
  if(requested=="service")expected="Display service is unavailable";
  if(requested=="binding")expected="Failed to bind Display service";
  if(requested=="outputs")expected="Failed to get Display outputs: controlled-outputs";
  if(requested=="parse")expected="Failed to parse Display outputs";
  if(requested=="output_absent")expected="No display output with touch support is available";
  if(requested=="backlight")expected="Failed to turn on Display backlight: controlled-backlight";
  if(requested=="source")expected="Failed to start LVGL Display source";
  if(requested=="role")expected="Failed to activate LVGL Display source: controlled-role";
  if(requested=="gui_lock")expected="Fatal diagnostic GUI lock unavailable";
  if(requested=="screen" || requested=="label")expected="Fatal diagnostic GUI allocation unavailable";
  assert(!expected.empty() && log_text.find(expected)!=std::string::npos);
 }
 if(retained)assert(label_text=="Startup failed\nRestart device");else assert(label_text.empty());
 auto retry=static_cast<espocket::System*>(active_system)->init();assert(!retry && retry.error()=="Critical startup failure requires explicit device restart");assert(init_calls==1 && hook_init==1);
 // Re-entering the actual static app_main cannot produce a fresh object.
 auto* identity=active_system;app_main();assert(active_system==identity && init_calls==1 && hook_init==1 && start_calls==(fail_init?0:1));
 auto* product=static_cast<espocket::System*>(active_system);product->stop_display();product->stop_display();assert(!source_live && !binding_live && binds==releases);assert(source_starts==source_stops+(requested=="source"?2:0));
 assert(locks==unlocks+(requested=="gui_lock"?2:0));assert_core_clean(*active_system);
 product->core::System::deinit();
 services.deinit();esp_brookesia::runtime::RuntimeBackendRegistry::remove_all_plugins();
 std::cout<<"PASS causal startup mode="<<requested<<" phase="<<phase<<" init="<<init_calls<<" start="<<start_calls<<" binds="<<binds<<" releases="<<releases<<" source_starts="<<source_starts<<" source_stops="<<source_stops<<" backend_destroyed="<<backend_destroyed<<" guard="<<guard_locks<<"/"<<guard_unlocks<<" fresh_process=1\n";
}
