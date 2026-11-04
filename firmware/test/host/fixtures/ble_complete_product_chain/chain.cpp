// Whole Product/Core/Shell/App bodies execute; transport/store is the HAL boundary.
#include "system_internal.hpp"
#include "shell_internal.hpp"
#include "private/system/impl.hpp"
#include "espocket/ble_remote_app.hpp"
#include "brookesia/hal_interface/device.hpp"
#include "mouse_profile.hpp"
#include "nimble_fake.hpp"
#include <cassert>
#include <chrono>
#include <iostream>
#include <thread>

namespace hal=esp_brookesia::hal;
namespace core=esp_brookesia::system::core;
using namespace std::chrono_literals;
namespace {
std::shared_ptr<hal::MouseProfile> profile;
std::atomic<unsigned> callbacks=0, failed_callbacks=0, closes=0;
class Mouse final:public hal::bluetooth::ble::MouseIface {
public:
 bool open()override{assert(profile->register_services());profile->begin();return true;}
 bool close()override{profile->end();++closes;return true;}
 auto status()const->hal::bluetooth::ble::MouseStatus override{return profile->status();}
 bool send(uint64_t session,const std::array<uint8_t,4>&report)override{return profile->send(session,report);}
 bool release()override{return profile->release();}
 bool advertise(bool pairing,const std::string &peer)override{if(!profile->prepare_advertising(pairing,peer))return false;profile->set_advertising(true);return true;}
 bool stop_advertising_only()override{profile->set_advertising(false);return true;}
 bool disconnect()override{return profile->disconnect();}
 auto peers()const->std::vector<hal::bluetooth::ble::MousePeer>override{return profile->peers();}
 bool forget(const std::string &peer)override{return profile->forget(peer);}
};
class Device final:public hal::Device {
public:
 Device():hal::Device("HostBLE"){}
 ~Device()=default;
 bool probe()override{return true;}
 std::vector<hal::InterfaceSpec>get_interface_specs()const override{return {{Mouse::NAME,"Host:Mouse"}};}
 bool on_init()override{return publish_interface("Host:Mouse",std::make_shared<Mouse>());}
 void on_deinit()override{}
};
template<class F>void until(F predicate,const char*stage){
 const auto deadline=std::chrono::steady_clock::now()+5s;
 while(!predicate()){
  if(std::chrono::steady_clock::now()>=deadline){std::cerr<<"FAIL timeout "<<stage<<'\n';std::abort();}
  std::this_thread::sleep_for(5ms);
 }
}
template<class F>auto owner(espocket::System &p,F fn){
 using Result=decltype(fn());
 return p.impl_->run_task_sync<Result>(core::SYSTEM_APP_TASK_GROUP,fn,
     Result(std::unexpected("Host owner enqueue failed")));
}
void connect_peer(){
 connection.sec_state={false,false};
 ble_gap_event event{};event.type=BLE_GAP_EVENT_CONNECT;event.connect={0,7};profile->gap(&event);
 assert(profile->status().connected&&!profile->status().ready());
 connection.sec_state={true,true};event.type=BLE_GAP_EVENT_ENC_CHANGE;event.enc_change={0,7};profile->gap(&event);
 assert(!profile->status().ready());
 event.type=BLE_GAP_EVENT_SUBSCRIBE;event.subscribe={7,42,1};profile->gap(&event);
 assert(profile->status().ready());
}
}
void register_ble_chain_hardware(){
 profile=std::make_shared<hal::MouseProfile>();
 bonds.push_back(connection.peer_id_addr);
 notify_callback=[](ble_gap_event*event){++callbacks;if(event->notify_tx.status)++failed_callbacks;profile->gap(event);};
 esp_brookesia::lib_utils::PluginRegistry<hal::Device>::register_plugin<Device>("HostBLE",[]{return std::make_shared<Device>();});
}
void exercise_ble_complete_chain(espocket::System &p){
 std::cout<<std::unitbuf;
 core::AppId id=0;
 for(const auto &app:p.list_apps())if(app.manifest.id=="espocket.app.ble_remote")id=app.app_id;
 assert(id);
 auto app=std::dynamic_pointer_cast<espocket::BleRemoteApp>(p.impl_->apps_.at(id).native_app);
 assert(app);
 auto start=[&]{
  assert(owner(p,[&]{return p.shell_->show_launcher();}));
  assert(owner(p,[&]{return p.launch_app("espocket.app.ble_remote",espocket::ShellSurface::Launcher);}));
  until([&]{auto info=p.get_app(id);return info&&info->state==core::AppState::Running;},"running");
  until([&]{return app->endpoint_->snapshot().phase==espocket::hid::Phase::advertising;},"advertising");
  connect_peer();until([&]{return app->endpoint_->snapshot().ready;},"ready");
 };
 start();
 const auto first=p.app_execution_state(id);assert(first&&first->instance);
 const auto old_session=app->endpoint_->snapshot().session;
 const auto old_timer=app->timer_;
 // The real App timer must deliver touch reports through the native pointer seam.
 assert(owner(p,[&]{return p.developer_mode_->set_enabled(true);}));
 assert(p.start_test_touch({{233,233,0,true},{233,233,650,true},{233,233,1200,false}}));
 until([&]{assert(p.tick_test_touch());return *owner(p,[&]()->std::expected<bool,std::string>{return app->model_.state().button_down;});},"real App held report");
 assert(owner(p,[&]()->std::expected<void,std::string>{assert(!notifications.empty()&&notifications.back()[0]==1&&callbacks>0);return {};}));
 std::cout<<"BLE_CHAIN connected_security_subscribed real_app_held_report\n";
 assert(owner(p,[&]()->std::expected<void,std::string>{
  fail_notify=true;assert(!app->endpoint_->send({1,1,0,0},old_session));
  assert(failed_callbacks>0);fail_notify=false;
  assert(app->endpoint_->clear_buttons()==espocket::hid::ReleaseResult::queued);
  assert(notifications.back()[0]==0);return {};
 }));
 assert(p.release_test_input());
 // Actual Home ingress is consumed by the Product Owner and calls real Core stop.
 assert(owner(p,[&]()->std::expected<void,std::string>{
  // Re-arm a held HID report immediately before the actual serialized Home
  // ingress, so a timer cannot release it before on_stop is exercised.
  assert(app->endpoint_->send({1,0,0,0},app->endpoint_->snapshot().session));
  assert(notifications.back()[0]==1);
  assert(p.test_power_input_->enqueue(esp_timer_get_time()/1000,p.foreground_token_->load()));
  p.poll_system_input();return {};
 }));
 until([&]{auto info=p.get_app(id);return info&&info->state==core::AppState::Stopped;},"Home stop");
 until([&]{return p.shell_->current_surface()==espocket::ShellSurface::WatchFace&&p.foreground_token_->load()==0;},"Home WatchFace");
 assert(closes>0&&!profile->status().connected&&!app->running_&&!app->content_&&!app->timer_);
 assert(notifications.back()[0]==0);
 auto home=owner(p,[&]{return p.read_test_snapshot();});assert(home&&home->surface=="watch_face"&&home->foreground_app_id.empty());
 std::cout<<"BLE_CHAIN Home_watch_face stopped_neutral_gui_timer_revoked\n";
 assert(owner(p,[&]{return p.shell_->show_launcher();}));
 auto launcher=owner(p,[&]{return p.read_test_snapshot();});assert(launcher&&launcher->surface=="launcher"&&launcher->foreground_app_id.empty());
 std::cout<<"BLE_CHAIN distinct_Launcher\n";
 start();const auto fresh=p.app_execution_state(id);assert(fresh&&fresh->instance!=first->instance);
 assert(owner(p,[&]()->std::expected<void,std::string>{
  assert(app->timer_!=old_timer);
  const auto count=notifications.size();const auto tick=app->last_tick_us_;
  assert(p.impl_->dispatch_timer(id,old_timer,"late old timer"));
  assert(app->on_timer(*p.impl_->apps_.at(id).context,old_timer,"late old callback"));
  assert(notifications.size()==count&&app->last_tick_us_==tick);
  assert(app->running_&&app->content_);
  assert(!app->endpoint_->send({1,0,0,0},old_session));return {};
 }));
 assert(!p.report_app_user_activity(id,first->instance,first->activity_epoch.value_or(0)));
 ble_gap_event late{};late.type=BLE_GAP_EVENT_SUBSCRIBE;late.subscribe={8,42,1};profile->gap(&late);
 assert(profile->status().ready());
 assert(owner(p,[&]{return p.request_home();}));
 until([&]{return p.get_app(id)->state==core::AppState::Stopped&&p.foreground_token_->load()==0;},"second Home");
 std::cout<<"PASS BLE complete Product chain real_core_shell_app_endpoint_profile=1 Home_watch_face=1 distinct_launcher=1 restart=1 stale_session=1 stale_timer=1\n";
}
