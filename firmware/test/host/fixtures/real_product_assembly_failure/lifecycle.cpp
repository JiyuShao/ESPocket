// Complete actual Product/Core/Shell/App translation units; only hardware is controlled.
#include "system_internal.hpp"
#include "shell_internal.hpp"
#include "private/system/impl.hpp"
#include "brookesia/runtime_js.hpp"
#include "brookesia/service_manager.hpp"
#include "brookesia/service_display/service_display.hpp"
#include "brookesia/service_storage/service_storage.hpp"
#include "brookesia/service_device/service_device.hpp"
#include <cassert>
#include <filesystem>
#include <iostream>
namespace core=esp_brookesia::system::core;
namespace service=esp_brookesia::service;
namespace lvport=esp_brookesia::gui::lvgl;
namespace host_hardware {
void register_display_device();void register_storage_device(std::string);void join_tasks();
extern std::string fault,logs;
extern unsigned fonts_acquired,fonts_released,shell_lock_refusals;
extern std::atomic<unsigned> tasks_live,queues_live,semaphores_live;
extern void (*observe_shell_acquired)();
}
static espocket::System *active_product=nullptr;
static std::weak_ptr<espocket::CircularShell> retired_shell;
static std::weak_ptr<espocket::CircularShell::HomeGestureState> retired_gesture;
static std::shared_ptr<espocket::CircularShell::CallbackState> retired_callback;
static std::weak_ptr<esp_brookesia::lib_utils::TaskScheduler> scheduler;
static esp_brookesia::lib_utils::connection retired_connection;
static unsigned acquired_observations=0;
#ifdef ESPOCKET_BLE_CHAIN
void register_ble_chain_hardware();
void exercise_ble_complete_chain(espocket::System &product);
#endif
static void observe_shell_acquired(){
 assert(active_product && active_product->impl_->task_scheduler_->is_running());
 auto &shell=*active_product->shell_;
 assert(shell.context_ && shell.home_gesture_state_ && shell.callback_state_);
 assert(shell.home_intent_timer_id_!=core::INVALID_TIMER_ID);
 assert(shell.display_binding_.is_valid() && shell.gesture_connection_.connected());
 assert(!shell.pointer_click_filters_);
 retired_connection=shell.gesture_connection_;
 retired_shell=active_product->shell_;retired_gesture=shell.home_gesture_state_;retired_callback=shell.callback_state_;
 {std::lock_guard lock(retired_callback->mutex);assert(retired_callback->owner==&shell);}
 ++acquired_observations;
 std::cerr<<"OBSERVE actual Shell timer, gesture subscription, display binding and callback acquired before low-level failure\n";
}
static void assert_core_clean(espocket::System &product){
 auto &impl=*product.impl_;
 assert(!impl.initialized_ && !impl.initializing_ && !impl.started_);
 assert(!impl.task_scheduler_ && !impl.gui_runtime_ && !impl.host_bridge_ && !impl.runtime_ && !impl.runtime_function_bridge_);
 assert(!impl.system_service_ && !impl.gui_service_ && !impl.timer_service_);
 assert(!impl.system_service_added_ && !impl.gui_service_added_ && !impl.timer_service_added_);
 assert(scheduler.expired() && product.list_apps().empty());
 assert(!product.shell_ && !product.power_key_monitor_ && !product.test_adapter_ && !product.product_initialized_);
 assert(!product.product_fonts_ && !product.display_started_ && !product.display_binding_.is_valid());
 assert(!lvport::DisplaySource::get_instance().is_started());
}
static bool has_fatal_label(lv_obj_t *object){
 if(lv_obj_check_type(object,&lv_label_class) && std::string(lv_label_get_text(object))=="Startup failed\nRestart device")return true;
 for(uint32_t i=0;i<lv_obj_get_child_count(object);++i)if(has_fatal_label(lv_obj_get_child(object,i)))return true;
 return false;
}
int main(int argc,char **argv){
 assert(argc==3);const std::string mode=argv[2];assert(mode=="normal"||mode=="fonts_before"||mode=="fonts_after"||mode=="shell_lock"||mode=="display_unavailable");
 host_hardware::fault=mode;host_hardware::observe_shell_acquired=observe_shell_acquired;
 const auto root=std::filesystem::canonical(argv[1]);
 host_hardware::register_display_device();host_hardware::register_storage_device(root.string());
#ifdef ESPOCKET_BLE_CHAIN
 register_ble_chain_hardware();
#endif
 auto &runtime=esp_brookesia::runtime::js::Backend::get_instance();assert(runtime.get_type()==esp_brookesia::runtime::BackendType::JavaScript);
 auto &services=service::ServiceManager::get_instance();assert(services.init());
 auto add=[&](auto &owner){assert(services.add_service(std::shared_ptr<service::ServiceBase>(&owner,[](auto*){})));};
 add(service::Storage::get_instance());add(service::Display::get_instance());add(service::Device::get_instance());
 {
  espocket::System product;active_product=&product;
  auto initialized=product.init();
  std::cerr<<"OBSERVE actual Product init="<<bool(initialized)<<" error="<<(initialized?"":initialized.error())<<"\n";
  std::expected<void,std::string> outcome=initialized;
  if(mode=="normal"||mode=="shell_lock"){
   assert(initialized && product.impl_->initialized_ && product.shell_ && product.product_initialized_);
   assert(product.list_apps().size()>=12);
   assert(product.product_fonts_ && host_hardware::fonts_acquired==1 && !host_hardware::fonts_released);
   scheduler=product.impl_->task_scheduler_;
   outcome=product.start();
   std::cerr<<"OBSERVE actual Product start="<<bool(outcome)<<" error="<<(outcome?"":outcome.error())<<"\n";
  }else assert(!initialized);
  if(mode=="normal"){
   assert(outcome && product.impl_->started_ && product.shell_->context_);
   assert(product.shell_->pointer_click_filters_ && product.shell_->gesture_connection_.connected());
   assert(host_hardware::shell_lock_refusals==0 && !acquired_observations);
#ifdef ESPOCKET_BLE_CHAIN
   exercise_ble_complete_chain(product);
#endif
   product.stop();product.deinit();assert_core_clean(product);
  }else{
   assert(!outcome);std::string expected;
   if(mode=="fonts_before")expected="host-font-before-acquisition";
   if(mode=="fonts_after")expected="host-font-after-acquisition";
   if(mode=="display_unavailable")expected="No display output with touch support is available";
   if(mode=="shell_lock"){
    expected="Failed to start Circular Shell: Failed to install pointer click filter";
    assert(host_hardware::shell_lock_refusals==1 && acquired_observations==1);
    std::cerr<<"OBSERVE retired shell refs="<<retired_shell.use_count()<<" gesture refs="<<retired_gesture.use_count()<<" callback retained="<<bool(retired_callback)<<" product shell="<<bool(product.shell_)<<"\n";
    // Real signal::disconnect revokes admission; disconnected slots retain their
    // captures until emission prunes them or the real Display deinitializes.
    assert(retired_shell.expired() && retired_callback && !retired_connection.connected());
    {std::lock_guard lock(retired_callback->mutex);assert(!retired_callback->owner);}
   }
   assert(outcome.error()==expected);assert_core_clean(product);
   assert(host_hardware::fonts_acquired==(mode=="fonts_after"||mode=="shell_lock"?1u:0u));
   assert(host_hardware::fonts_acquired==host_hardware::fonts_released);
   std::cerr<<"OBSERVE actual Product/Core failure fully unwound while Product is alive before deinit/destruction\n";
   product.report_startup_failure(outcome.error());
   assert(product.startup_failed_ && product.stopping_.load());
   assert(host_hardware::logs.find(expected)!=std::string::npos);
   assert(host_hardware::logs.find("explicit device restart required")!=std::string::npos);
   const bool retained=mode!="display_unavailable";
   assert(product.display_started_==retained && product.display_binding_.is_valid()==retained && lvport::DisplaySource::get_instance().is_started()==retained);
   if(retained){lvport::lock_thread();assert(lv_screen_active() && has_fatal_label(lv_screen_active()));lvport::unlock_thread();}
   else assert(host_hardware::logs.find("Fatal diagnostic display unavailable")!=std::string::npos);
   auto retry=product.init();assert(!retry && retry.error()=="Critical startup failure requires explicit device restart");
   auto restart=product.start();assert(!restart && restart.error()=="System is not initialized");
   assert(!product.shell_ && product.list_apps().empty());
   product.stop_display();product.stop_display();assert(!product.display_started_ && !product.display_binding_.is_valid());
   product.deinit();assert_core_clean(product);
  }
  assert(host_hardware::fonts_acquired==host_hardware::fonts_released);
  active_product=nullptr;
 }
 services.deinit();host_hardware::join_tasks();
 assert(retired_gesture.expired());
 assert(!host_hardware::tasks_live && !host_hardware::queues_live && !host_hardware::semaphores_live);
 assert(host_hardware::fonts_acquired==host_hardware::fonts_released);
 esp_brookesia::runtime::RuntimeBackendRegistry::remove_all_plugins();
 std::cout<<"PASS actual Product assembly mode="<<mode<<" actual_product_hooks=1 actual_native_shell="<<(mode=="normal"||mode=="shell_lock")<<" owners_unwound_before_destructor=1 fonts="<<host_hardware::fonts_acquired<<"/"<<host_hardware::fonts_released<<" explicit_restart_only=1\n";
}
