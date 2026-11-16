// SPDX-License-Identifier: Apache-2.0
#include <cassert>
#include <chrono>
#include <iostream>
#include <thread>
#include "mock_backend.hpp"
#include "host_storage.hpp"
#include "brookesia/runtime_js.hpp"
#include "brookesia/service_manager.hpp"
#include "private/system/impl.hpp"
#include "private/app/package_validation.hpp"
#include "chain.hpp"
namespace core=esp_brookesia::system::core;
namespace rt=esp_brookesia::runtime;
using namespace std::chrono_literals;
template<class T>T require(std::expected<T,std::string> r){if(!r){std::cerr<<r.error()<<std::endl;std::abort();}return std::move(*r);}
void require(std::expected<void,std::string> r){if(!r){std::cerr<<r.error()<<std::endl;std::abort();}}
template<class F>void eventually(F f){auto deadline=std::chrono::steady_clock::now()+3s;while(!f()){assert(std::chrono::steady_clock::now()<deadline);std::this_thread::sleep_for(1ms);}}

int main(int argc,char **argv){
 assert(argc==5);auto root=fs::canonical(argv[1]);bool preload=std::string(argv[2])=="1",paused=std::string(argv[3])=="paused",fault=std::string(argv[4])=="stop-fault";
 auto &services=svc::ServiceManager::get_instance();assert(services.init());
 auto storage=std::make_shared<HostStorage>(root);assert(services.add_service(storage));assert(services.start());
 assert(rt::js::Backend::get_instance().get_type()==rt::BackendType::JavaScript);
 espocket::System system;auto &impl=*system.impl_;
 // Accepted real-owner bootstrap: install/update/start/stop are actual owners.
 impl.task_scheduler_=std::make_shared<esp_brookesia::lib_utils::TaskScheduler>();
 esp_brookesia::lib_utils::TaskScheduler::StartConfig sc;sc.worker_configs.resize(2);assert(impl.task_scheduler_->start(sc));assert(impl.configure_task_groups());
 auto backend=std::make_unique<MockBackend>();auto *mock=backend.get();
 impl.gui_runtime_=std::make_unique<esp_brookesia::gui::Runtime>(std::move(backend),esp_brookesia::gui::RuntimeTaskConfig{.task_scheduler=impl.task_scheduler_,.gui_group=core::SYSTEM_GUI_TASK_GROUP,.event_group=core::SYSTEM_GUI_INPUT_TASK_GROUP});
 impl.host_bridge_=std::make_shared<core::SystemHostBridge>(std::make_shared<rt::RuntimeFunctionBridge>(),impl.task_scheduler_);
 impl.runtime_function_bridge_=impl.host_bridge_->get_function_bridge();impl.runtime_=std::make_unique<rt::Runtime>(impl.host_bridge_);
 impl.system_type_="espocket";
 impl.storage_layout_.internal={.id="host",.partition=core::StoragePartition::Internal,.root_path=root.string(),.available=true};
 impl.storage_layout_.default_install_target=core::StorageInstallTarget::Internal;
 fs::create_directory(root/"apps");auto current=root/"apps/test.game";
 auto &policy=impl.package_policy_;policy.enforce=true;policy.reuse_verified_installations=true;system.developer_mode_=espocket::make_device_developer_mode();require(system.developer_mode_->restore());assert(!system.developer_mode_->enabled());
 policy.developer_enabled=[&]{return system.developer_mode_->enabled();};policy.platform_baseline="settings-live-enforcement-proof";
 auto builtin=boost::json::parse(HostStorage::read(root/"builtin-members.json")).as_object();for(auto &v:builtin)policy.built_in_members["test.allowed"][std::string(v.key())]=std::string(v.value().as_string());
 require(core::initialize_runtime_package_validation(policy,{(root/"apps").string()}));
 unsigned marks=0;std::vector<rt::NativeAsyncCallback> callbacks;
 impl.host_bridge_->add_module(rt::NativeModule{.name="probe",.functions={
  {.name="mark",.function=[&](const rt::NativeArgs&)->rt::NativeResult{++marks;return int64_t(marks);}},
  {.name="wait",.function=nullptr,.async_function=[&](const rt::NativeArgs&,rt::NativeAsyncCallback cb){callbacks.push_back(std::move(cb));}}
 }});
 auto gui=[&](auto f){require(impl.run_task_sync<std::expected<void,std::string>>(core::SYSTEM_GUI_TASK_GROUP,[&](){f();return std::expected<void,std::string>{};},std::unexpected("GUI rejected")));};
 auto app=[&](auto f){require(impl.run_task_sync<std::expected<void,std::string>>(core::SYSTEM_APP_TASK_GROUP,[&](){f();return std::expected<void,std::string>{};},std::unexpected("App rejected")));};
 auto call=[&](core::AppId id,const char *fn){return require(impl.runtime_->call_function(*impl.apps_.at(id).runtime_app_id,"brookesia_app",fn));};
 auto snap=[&](core::AppId id){return boost::json::parse(std::get<std::string>(call(id,"snapshot"))).as_object();};
 auto emit=[&](core::AppId id){require(system.gui_subscribe_action(id,"proof"));gui([&]{auto h=mock->handle_for_path(impl.apps_.at(id).info.manifest.id=="test.allowed"?"/allowed_screen/title":"/screen/title");assert(h.is_valid());mock->emit_event({.handle=h,.type=EventType::Clicked,.action="proof",.payload={}});});gui([]{});};

 namespace settings=esp_brookesia::app::settings;
 settings::SettingsApp settings_app(system.selected_settings_bridge());
 auto subscriptions=settings_app.selected_subscriptions();assert(subscriptions.size()==1);
 assert(subscriptions[0].action=="settings.product.developer.toggle");
 auto toggle=[&](bool enabled){subscriptions[0].handler(esp_brookesia::gui::Event{.action=subscriptions[0].action,.payload={{"checked",enabled}}});};
 app([&]{toggle(true);});assert(system.developer_mode_->enabled());
 assert(settings_app.product_ui_state_.developer_mode);
 auto persisted=[&]{return boost::json::parse(HostStorage::read(root/"kv-6573706f636b6574.json")).as_object().at("dev_mode").as_bool();};
 assert(persisted());
 core::PackageInstallOptions options{.replace_existing=true,.developer_confirmed=true};
 auto old=require(system.install_runtime_app_package((root/"v1.bpk").string(),options));
 auto allowed_manifest=require(core::read_unpacked_app_manifest((root/"apps/test.allowed").string(),{}));
 auto allowed=require(system.install_runtime_app(allowed_manifest));
 assert(impl.apps_.at(old).preload_dom==preload);
 require(svc::helper::Storage::fs_write_text((current/"data/private").string(),"preserved-private",0));
 require(system.start_app(old));auto old_state=system.app_execution_state(old);assert(old_state&&old_state->instance);
 auto old_token=std::get<int64_t>(call(old,"token"));
 emit(old);app([]{});assert(snap(old).at("actions").as_int64()==1);
 require(system.timer_start_delayed(old,"positive",1));eventually([&]{app([]{});return snap(old).at("timers").as_int64()==1;});
 call(old,"begin");assert(callbacks.size()==1);callbacks[0](rt::NativeValue(int64_t(1)));assert(snap(old).at("completed").as_int64()==1);
 call(old,"begin");assert(callbacks.size()==2);
 // Failed actual Storage persistence returns before DeveloperMode release-store.
 storage->fail_mode_persist=true;
 app([&]{toggle(false);controlled_now_us=1000000;system.poll_system_input();});
 assert(storage->mode_persist_failures==1&&persisted()&&system.developer_mode_->enabled());
 assert(settings_app.product_ui_state_.developer_mode&&system.app_execution_state(old));
 assert(system.package_developer_was_enabled_&&system.package_policy_retry_at_ms_==0);
 std::cout<<"CONTROL failed-persist retained enabled policy and Running Instance="<<old_state->instance<<std::endl;
 storage->fail_mode_persist=false;
 unsigned before=marks;auto reads=storage->reads.size();
 app([&]{
  // Real queues hold exactly one old GUI event and a timer behind this Owner.
  emit(old);assert(impl.task_scheduler_->get_group_task_count(core::SYSTEM_APP_INPUT_TASK_GROUP)==1);
  require(system.timer_start_delayed(old,"stale",1));
  eventually([&]{return impl.task_scheduler_->get_group_task_count(core::SYSTEM_APP_TASK_GROUP)>1;});
  if(paused){require(system.pause_app(old));assert(impl.apps_.at(old).info.state==core::AppState::Paused);}
  toggle(false);assert(!persisted()&&!system.developer_mode_->enabled()&&!settings_app.product_ui_state_.developer_mode);
  // Setter never directly stops the app; enforcement belongs to the real poll.
  assert(system.app_execution_state(old));
  system.stopping_=true;system.poll_system_input();assert(system.app_execution_state(old));system.stopping_=false;
  controlled_now_us=2000000;system.poll_system_input();
  assert(!system.app_execution_state(old));assert(!impl.runtime_function_bridge_->attach_context(old_token));
  auto &r=impl.apps_.at(old);assert(!r.runtime_started&&r.timers.empty()&&r.action_connections.empty());
  assert(r.info.state==(fault?core::AppState::Error:core::AppState::Stopped));
  if(fault)assert(r.info.last_error.find("controlled real Runtime stop failure")!=std::string::npos);assert(fs::is_directory(current));
  assert(HostStorage::read(current/"data/private")=="preserved-private");
  assert(storage->reads.size()==reads); // No content/integrity scan on policy change.
  callbacks[1](rt::NativeValue(int64_t(2)));assert(marks==before);
  if(fault){
   assert(system.package_developer_was_enabled_&&system.package_policy_retry_at_ms_==3000&&system.package_policy_retry_delay_ms_==2000);
   controlled_now_us=2999000;system.poll_system_input();assert(system.package_developer_was_enabled_);
   controlled_now_us=3000000;system.poll_system_input();assert(!system.package_developer_was_enabled_&&system.package_policy_retry_at_ms_==0);
  }else assert(!system.package_developer_was_enabled_&&system.package_policy_retry_at_ms_==0);
  assert(!system.start_app(old));assert(storage->reads.size()==reads);
  require(system.start_app(allowed));
  assert(!impl.runtime_function_bridge_->attach_context(old_token));
  assert(snap(allowed).at("actions").as_int64()==0&&snap(allowed).at("timers").as_int64()==0&&snap(allowed).at("completed").as_int64()==0);
 });
 assert(impl.task_scheduler_->wait_group(core::SYSTEM_APP_INPUT_TASK_GROUP,3000));app([]{});
 callbacks[1](rt::NativeValue(int64_t(3)));app([]{});assert(marks==before);
 assert(snap(allowed).at("actions").as_int64()==0&&snap(allowed).at("timers").as_int64()==0&&snap(allowed).at("completed").as_int64()==0);
 emit(allowed);app([]{});assert(snap(allowed).at("actions").as_int64()==1);
 call(allowed,"begin");assert(callbacks.size()==3);callbacks[2](rt::NativeValue(int64_t(4)));assert(snap(allowed).at("completed").as_int64()==1);
 require(system.timer_start_delayed(allowed,"fresh",1));eventually([&]{app([]{});return snap(allowed).at("timers").as_int64()==1;});assert(marks==before+3);
 assert(!system.developer_mode_->enabled()&&!persisted());
 assert(fs::exists(current/".brookesia-receipt.json")||fs::exists(current/"manifest.json"));
 std::cout<<"PASS actual Settings/save/poll/Core enforcement preload="<<preload<<" state="<<(paused?"paused":"running")<<" mode="<<(fault?"stop-fault":"normal")<<" old-instance="<<old_state->instance<<" old-token/Promise/timer/once-GUI revoked no-integrity-rescan fresh-allowed-controls=3 installed-private-data-preserved"<<std::endl;
 subscriptions.clear();callbacks.clear();system.deinit();assert(!impl.task_scheduler_||!impl.task_scheduler_->is_running());
 svc::Storage::get_instance().set_file_system_mutation_guard({});svc::Storage::get_instance().set_key_value_access_guard({});services.deinit();rt::RuntimeBackendRegistry::remove_all_plugins();
}
