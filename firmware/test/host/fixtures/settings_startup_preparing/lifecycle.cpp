#include <thread>
#include <future>
// Whole production Product/Core/Settings/CircularShell/GUI/display; named Host hardware only.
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
#include "private/settings_app_internal.hpp"
#undef context_
namespace settings=esp_brookesia::app::settings;
namespace host_hardware {
void register_display_device();void register_storage_device(std::string);void join_tasks();
extern std::string fault;extern std::atomic<unsigned> tasks_live,queues_live,semaphores_live;
extern std::atomic<unsigned> settings_reads,settings_lists,settings_writes;
extern std::atomic<int> gpio_level;extern std::atomic<int64_t> recognized_us;
 extern std::atomic<unsigned> storage_gate_ms,storage_gate_hits;extern std::atomic<bool> storage_gate_entered,storage_fail;
}
namespace core=esp_brookesia::system::core;
namespace service=esp_brookesia::service;
static int64_t now(){return esp_timer_get_time();}
template<class F>bool until(F f,int ms){auto end=now()+ms*1000;while(now()<end){if(f())return true;std::this_thread::sleep_for(std::chrono::milliseconds(1));}return f();}
int main(int argc,char **argv){
 assert(argc==4);const std::string mode=argv[2];const unsigned delay=std::stoul(argv[3]);
 assert(mode=="exit"||mode=="success"||mode=="timeout"||mode=="restart"||mode=="uninstall"||mode=="missing"||mode=="baseline"||mode=="top"||mode=="power"||mode=="failure"||mode=="stop");
 host_hardware::fault="normal";
 host_hardware::register_display_device();host_hardware::register_storage_device(std::filesystem::canonical(argv[1]).string());
 auto &runtime=esp_brookesia::runtime::js::Backend::get_instance();assert(runtime.get_type()==esp_brookesia::runtime::BackendType::JavaScript);
 auto &services=service::ServiceManager::get_instance();assert(services.init());
 auto add=[&](auto &owner){assert(services.add_service(std::shared_ptr<service::ServiceBase>(&owner,[](auto*){})));};
 add(service::Storage::get_instance());add(service::Display::get_instance());add(service::Device::get_instance());
 bool passed=true;int64_t elapsed=0,recognized=0;
 {
 espocket::System product;assert(product.init());assert(product.start());
 assert(product.shell_ && product.shell_->context_ && product.shell_->pointer_click_filters_);
 std::cerr<<"SEAM actual Product initialized; real Settings and CircularShell/input/LVGL present\n";
 auto shell=product.shell_;
 auto app=std::dynamic_pointer_cast<settings::SettingsApp>(product.settings_adapter_->app_);assert(app);
 auto owner=[&](auto fn){std::promise<void> done;auto future=done.get_future();assert(product.impl_->post_task(core::SYSTEM_APP_TASK_GROUP,[&]{fn();done.set_value();}));assert(future.wait_for(std::chrono::seconds(4))==std::future_status::ready);future.get();};
 bool preparing=true,failed=false,enabled=false;int interval=0;core::MessageDialogRequestId dialog=core::INVALID_MESSAGE_DIALOG_REQUEST_ID;
 auto state=[&]{owner([&]{preparing=app->impl_->settings_preparing;failed=app->impl_->settings_preparation_failed;enabled=app->impl_->wifi_ui_state.enabled;interval=app->impl_->debug_ui_state.memory_sample_interval_ms;dialog=app->impl_->message_dialog_request_id;});};
 auto settled=[&]{state();return !preparing;};
 using Storage=settings::detail::StorageHelper;
 // Seed through the real Storage service and its authoritative key normalization.
 if(mode!="missing") {
   auto ns=Storage::make_kv_namespace({"app.settings"});auto wifi=Storage::make_kv_key({"WifiEnabled"});auto debug=Storage::make_kv_key({settings::detail::DEBUG_KEY_MEMORY_SAMPLE_INTERVAL_MS});assert(ns&&wifi&&debug);
   assert(Storage::save_key_value(ns->name,wifi->name,true));assert(Storage::save_key_value(ns->name,debug->name,2345));
 }
 const auto writes_before=host_hardware::settings_writes.load();const auto lists_before=host_hardware::settings_lists.load();

 assert(product.launch_app("brookesia.general.settings",espocket::ShellSurface::WatchFace));
 // First establish the whole real Settings lifecycle and GUI flow before timing.
 assert(until([&]{auto a=product.get_app(product.settings_id_);return a && a->state==core::AppState::Running;},4000));
 assert(product.get_active_app()->app_id==product.settings_id_);
 std::cerr<<"SEAM actual Settings Running; GUI active source="<<product.get_active_app()->manifest.id<<"\n";
 assert(until(settled,4000));assert(!failed);
 if(mode=="missing"||mode=="success") {
   assert(enabled==(mode=="success"));if(mode=="success")assert(interval==2345);
   std::cerr<<"PREFERENCE settled=1 failed=0 wifi="<<enabled<<" debug_interval="<<interval<<"\n";
 }else if(mode=="baseline"){
 assert(shell->inject_synthetic_touch(233,10,true,true));assert(shell->inject_synthetic_touch(233,150,true,false));
 const auto start=now();assert(shell->inject_synthetic_touch(233,150,false,false));assert(shell->finish_synthetic_touch(false));
 assert(until([&]{return shell->quick_settings_open();},1500));const auto top_flow=shell->context_->gui().get_screen_flow_state("quick_settings_flow");assert(top_flow && *top_flow=="quick_settings");elapsed=now()-start;passed=elapsed<=250000;
 std::cerr<<"MEASURE actual_top_release_to_ShellQuickSettings_us="<<elapsed<<" threshold_us=250000\n";
 assert(shell->dismiss_quick_settings(true));
 }else{
 // Stop via actual Product Home, then cold lifecycle restart; no fake IApp callback.
 assert(product.request_home());assert(until([&]{auto a=product.get_app(product.settings_id_);return shell->is_watch_face() && !product.foreground_token_->load() && a && a->state==core::AppState::Stopped;},3000));
 host_hardware::storage_gate_entered=false;host_hardware::storage_gate_ms=delay;
 host_hardware::storage_fail=(mode=="failure"||mode=="exit");
 assert(product.launch_app("brookesia.general.settings",espocket::ShellSurface::WatchFace));
 if(delay){assert(until([]{return host_hardware::storage_gate_entered.load();},3000));
 std::cerr<<"SEAM KV entered actual_Settings_state="<<int(product.get_app(product.settings_id_)->state)<<"\n";
 state();assert(preparing);assert(product.get_app(product.settings_id_)->state==core::AppState::Running);
 }
 owner([&]{
   const auto summary=app->impl_->context->gui().get_binding_value(settings::detail::HOME_WIFI_VALUE_PATH,"labelProps.text");assert(summary&&*summary=="Preparing...");
   assert(app->on_action(*app->impl_->context,"settings.open.wifi"));assert(app->impl_->current_page==settings::detail::PAGE_HOME);
 });
 if(mode=="failure"||mode=="timeout"||mode=="exit") {
   if(mode=="timeout")owner([&]{app->impl_->settings_preparation_deadline=settings::detail::SteadyClock::now();});
   assert(until(settled,4000));assert(failed);assert(dialog!=core::INVALID_MESSAGE_DIALOG_REQUEST_ID);
   owner([&]{assert(app->impl_->settings_preparation_dialog_active);assert(!app->impl_->settings_preparation_error.empty());});
   std::cerr<<"RECOVERY actual_failure_dialog=1 timeout="<<(mode=="timeout")<<"\n";
   if(mode=="exit") {
     assert(product.complete_app_message_dialog(product.settings_id_,dialog,1,core::MessageDialogCloseReason::Button));
     assert(until([&]{auto a=product.get_app(product.settings_id_);return a&&a->state==core::AppState::Stopped;},3000));
     std::cerr<<"RECOVERY actual_Core_Exit=1 stopped=1\n";
   }else {
   assert(product.complete_app_message_dialog(product.settings_id_,dialog,0,core::MessageDialogCloseReason::Button));
   assert(until(settled,4000));assert(!failed&&enabled&&interval==2345);
   std::cerr<<"RECOVERY actual_Core_Retry=1 saved_preferences_restored=1\n";
   }
 }else if(mode=="stop"||mode=="restart"||mode=="uninstall") {
   std::shared_ptr<settings::SettingsApp::Impl::SettingsPreparationResult> old;
   owner([&]{old=app->impl_->settings_preparation;});assert(old);

   assert(product.request_home());
   assert(until([&]{auto a=product.get_app(product.settings_id_);return a && a->state==core::AppState::Stopped;},3000));
   {std::lock_guard lock(old->mutex);assert(!old->live);assert(!old->result);}
   if(mode=="restart") {
     assert(product.launch_app("brookesia.general.settings",espocket::ShellSurface::WatchFace));
     assert(until([&]{auto a=product.get_app(product.settings_id_);return a&&a->state==core::AppState::Running;},3000));
     owner([&]{assert(app->impl_->settings_preparation!=old);});
     assert(until(settled,4000));assert(!failed&&enabled&&interval==2345);
   }else if(mode=="uninstall")assert(product.uninstall_app(product.settings_id_));
   std::this_thread::sleep_for(std::chrono::milliseconds(delay+100));
   {std::lock_guard lock(old->mutex);assert(!old->live);assert(!old->result);}
   if(mode!="restart")owner([&]{assert(!app->impl_->settings_preparing);assert(!app->impl_->settings_preparation);assert(app->impl_->context==nullptr);});
   std::cerr<<"CANCEL actual_"<<mode<<" old_mailbox_revoked=1 late_result_ignored=1\n";
   passed=true;
 } else {
 std::atomic<int64_t> gui_lock_wait{-1},app_marker{-1},input_marker{-1};const auto marker_start=now();
 std::thread gui_probe([&]{const auto t=now();esp_brookesia::gui::lvgl::lock_thread();gui_lock_wait=now()-t;esp_brookesia::gui::lvgl::unlock_thread();});
 assert(product.impl_->post_task(core::SYSTEM_APP_TASK_GROUP,[&]{app_marker=now()-marker_start;}));
 assert(product.impl_->post_task(core::SYSTEM_GUI_INPUT_TASK_GROUP,[&]{input_marker=now()-marker_start;}));
 if(mode=="top"){
 assert(shell->inject_synthetic_touch(233,10,true,true));assert(shell->inject_synthetic_touch(233,150,true,false));
 const auto start=now();assert(shell->inject_synthetic_touch(233,150,false,false));const auto release_return=now();assert(shell->finish_synthetic_touch(false));const auto finish_return=now();
 std::cerr<<"PROBE release_call_us="<<(release_return-start)<<" finish_call_us="<<(finish_return-release_return)<<" pending_intent="<<int(shell->home_gesture_state_->pending_gesture.load())<<"\n";
 assert(until([&]{return shell->quick_settings_open();},2000));const auto top_flow=shell->context_->gui().get_screen_flow_state("quick_settings_flow");assert(top_flow && *top_flow=="quick_settings");elapsed=now()-start;passed=elapsed<=250000;
 std::cerr<<"MEASURE during_actual_Settings_KV actual_top_release_to_ShellQuickSettings_us="<<elapsed<<" threshold_us=250000\n";
 }else{
 host_hardware::recognized_us=0;host_hardware::gpio_level=1;
 std::this_thread::sleep_for(std::chrono::milliseconds(100));const auto released=now();host_hardware::gpio_level=0;
 assert(until([]{return host_hardware::recognized_us.load()!=0;},500));recognized=host_hardware::recognized_us.load();
 assert(until([&]{return shell->is_watch_face() && !product.foreground_token_->load() && !std::ranges::any_of(product.list_apps(),[](auto &a){return a.state==core::AppState::Starting;});},2500));
 const auto state_elapsed=now()-recognized;
 const auto flow=shell->context_->gui().get_screen_flow_state("shell_pages");assert(flow && *flow=="watch_face");
 elapsed=now()-recognized;passed=elapsed<=250000;
 std::cerr<<"PROBE shallow_ShellWatchFace_state_us="<<state_elapsed<<" actual_GuiFlowWatchFace_receipt_us="<<elapsed<<"\n";
 std::cerr<<"MEASURE actual_GPIO_short_recognition_us="<<(recognized-released)<<" recognized_to_actual_ShellWatchFace_state_us="<<elapsed<<" threshold_us=250000\n";
 }
 gui_probe.join();assert(until([&]{return app_marker.load()>=0 && input_marker.load()>=0;},2500));
 assert(gui_lock_wait<=250000&&app_marker<=250000&&input_marker<=250000);
 std::cerr<<"PROBE gui_lock_wait_us="<<gui_lock_wait.load()<<" actual_SystemApp_marker_us="<<app_marker.load()<<" actual_SystemGuiInput_marker_us="<<input_marker.load()<<"\n";
 }
 }
 assert(host_hardware::settings_writes==writes_before);assert(host_hardware::settings_lists==lists_before);
 std::cerr<<"PREFERENCE settings_reads="<<host_hardware::settings_reads<<" startup_settings_writes=0 startup_settings_lists=0\n";
 product.stop();product.deinit();
 }
 services.deinit();host_hardware::join_tasks();
 assert(!host_hardware::tasks_live && !host_hardware::queues_live && !host_hardware::semaphores_live);
 esp_brookesia::runtime::RuntimeBackendRegistry::remove_all_plugins();
 std::cout<<"RESULT mode="<<mode<<" delay_ms="<<delay<<" elapsed_us="<<elapsed<<" verdict="<<(passed?"PASS":"FAIL")<<" actual_Settings=1 actual_CircularShell=1 actual_GUI_LVGL=1 Host_GPIO_KV_fonts_panel=1 physical=0\n";
 return passed?0:1;
}
