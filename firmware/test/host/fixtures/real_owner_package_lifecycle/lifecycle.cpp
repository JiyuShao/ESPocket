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
namespace core=esp_brookesia::system::core;
namespace rt=esp_brookesia::runtime;
using namespace std::chrono_literals;
template<class T>T require(std::expected<T,std::string> r){if(!r){std::cerr<<r.error()<<std::endl;std::abort();}return std::move(*r);}
void require(std::expected<void,std::string> r){if(!r){std::cerr<<r.error()<<std::endl;std::abort();}}
template<class F>void eventually(F f){auto deadline=std::chrono::steady_clock::now()+3s;while(!f()){assert(std::chrono::steady_clock::now()<deadline);std::this_thread::sleep_for(1ms);}}

int main(int argc,char **argv){
 assert(argc==4);auto root=fs::canonical(argv[1]);bool preload=std::string(argv[2])=="1",fault=std::string(argv[3])=="fault";
 auto &services=svc::ServiceManager::get_instance();assert(services.init());
 auto storage=std::make_shared<HostStorage>(root);assert(services.add_service(storage));
 assert(rt::js::Backend::get_instance().get_type()==rt::BackendType::JavaScript);
 core::System system;auto &impl=*system.impl_;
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
 auto &policy=impl.package_policy_;policy.enforce=true;policy.reuse_verified_installations=true;policy.developer_enabled=[]{return true;};policy.platform_baseline="live-runtime-update-proof";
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
 auto emit=[&](core::AppId id){require(system.gui_subscribe_action(id,"proof"));gui([&]{auto h=mock->handle_for_path("/screen/title");assert(h.is_valid());mock->emit_event({.handle=h,.type=EventType::Clicked,.action="proof",.payload={}});});gui([]{});};
 core::PackageInstallOptions options{.replace_existing=true,.developer_confirmed=true};
 auto old=require(system.install_runtime_app_package((root/"v1.bpk").string(),options));
 assert(impl.apps_.at(old).preload_dom==preload);assert(bool(impl.apps_.at(old).document_id)==preload);
 // Both ordinary private writes and denied protected/KV access traverse real dispatch/guards.
 require(svc::helper::Storage::fs_write_text((current/"data/private").string(),"preserved-private",0));
 assert(!svc::helper::Storage::fs_write_text((current/"app/app.js").string(),"forbidden",0));
 assert(!svc::helper::Storage::call_function_sync<boost::json::object>(svc::helper::Storage::FunctionId::KVGet,std::string("core.pkg.v2"),boost::json::array{"seal_key"},svc::helper::Timeout(0)));
 require(system.start_app(old));auto old_state=system.app_execution_state(old);assert(old_state&&old_state->instance);
 auto old_token=std::get<int64_t>(call(old,"token"));
 assert(snap(old).at("version").as_string()=="1.0.0");
 // Positive controls: same owner GUI, timer and Promise routes really execute.
 emit(old);app([]{});assert(snap(old).at("actions").as_int64()==1);
 auto first_timer=require(system.timer_start_delayed(old,"positive",1));(void)first_timer;
 eventually([&]{app([]{});return snap(old).at("timers").as_int64()==1;});
 call(old,"begin");assert(callbacks.size()==1);callbacks[0](rt::NativeValue(int64_t(1)));assert(snap(old).at("completed").as_int64()==1);
 call(old,"begin");assert(callbacks.size()==2);unsigned before=marks;
 std::cout<<"CONTROL preload="<<preload<<" mode="<<(fault?"fault":"success")<<" same-instance GUI/timer/Promise positive marks="<<marks<<std::endl;
 if(fault)storage->fail_promotion_to=current;
 unsigned precommit=0,promotions=0,restorations=0;core::AppId next=0;
 storage->before_rename=[&](const fs::path&from,const fs::path&to){
  if(from==current&&to==root/"apps/.rollback/test.game"){
   ++precommit;assert(!system.app_execution_state(old));assert(!impl.runtime_function_bridge_->attach_context(old_token));
   auto &r=impl.apps_.at(old);assert(!r.runtime_started&&r.timers.empty()&&r.action_connections.empty());
   callbacks[1](rt::NativeValue(int64_t(2)));assert(marks==before);
   assert(HostStorage::read(current/"data/private")=="preserved-private");
   std::cout<<"BOUNDARY before-directory-commit old-instance/token/Promise/timer revoked GUI-subscriptions=0 preload="<<preload<<std::endl;
  }
  if(to==current&&from.string().find("/.installing/")!=std::string::npos&&fs::is_directory(from)){
   ++promotions;assert(!impl.apps_.contains(old));assert(!system.app_execution_state(old));assert(!impl.runtime_function_bridge_->attach_context(old_token));
  }
  if(from==root/"apps/.rollback/test.game"&&to==current)++restorations;
 };
 app([&]{
  // Hold the real App strand. GUIInput and timer task post their real callbacks
  // behind this owner operation; bounded gates inspect actual scheduler queues.
  emit(old);assert(impl.task_scheduler_->get_group_task_count(core::SYSTEM_APP_INPUT_TASK_GROUP)>0);
  auto queued=require(system.timer_start_delayed(old,"stale",1));(void)queued;
  eventually([&]{return impl.task_scheduler_->get_group_task_count(core::SYSTEM_APP_TASK_GROUP)>1;});
  std::cout<<"QUEUE gate preload="<<preload<<" old_app="<<old<<" old_instance="<<old_state->instance<<" pending_AppInput="<<impl.task_scheduler_->get_group_task_count(core::SYSTEM_APP_INPUT_TASK_GROUP)<<" pending_App="<<impl.task_scheduler_->get_group_task_count(core::SYSTEM_APP_TASK_GROUP)<<" stale_timer="<<queued<<std::endl;
  auto result=system.install_runtime_app_package((root/"v2.bpk").string(),options);
  assert(precommit==1&&promotions==1);
  if(fault){assert(!result&&result.error().find("injected staging promotion rename failure")!=std::string::npos);assert(storage->injected==1&&restorations==1);next=impl.manifest_id_to_app_.at("test.game");}
  else {next=require(std::move(result));assert(storage->injected==0&&restorations==0);}
  assert(next!=old&&!impl.apps_.contains(old));assert(!system.app_execution_state(next));assert(marks==before);
  assert(HostStorage::read(current/"data/private")=="preserved-private");
  assert(impl.apps_.at(next).info.manifest.version==(fault?"1.0.0":"2.0.0"));
  auto admitted=require(core::validate_installed_runtime_package(current.string(),system.get_system_type(),policy,false));assert(admitted.manifest.version==(fault?"1.0.0":"2.0.0"));
  require(system.start_app(next));auto fresh=system.app_execution_state(next);assert(fresh&&fresh->instance!=old_state->instance);
  assert(std::get<int64_t>(call(next,"token"))!=old_token);assert(snap(next).at("entries").as_int64()==1);
  assert(snap(next).at("version").as_string()==(fault?"1.0.0":"2.0.0"));
  assert(snap(next).at("actions").as_int64()==0&&snap(next).at("timers").as_int64()==0&&snap(next).at("completed").as_int64()==0);
 });
 // Drain the queued old GUI event/timer after a new execution is live.
 assert(impl.task_scheduler_->wait_group(core::SYSTEM_APP_INPUT_TASK_GROUP,3000));app([]{});
 callbacks[1](rt::NativeValue(int64_t(3)));app([]{});assert(marks==before);
 assert(snap(next).at("actions").as_int64()==0&&snap(next).at("timers").as_int64()==0&&snap(next).at("completed").as_int64()==0);
 emit(next);app([]{});assert(snap(next).at("actions").as_int64()==1);
 call(next,"begin");assert(callbacks.size()==3);callbacks[2](rt::NativeValue(int64_t(4)));assert(snap(next).at("completed").as_int64()==1);
 require(system.timer_start_delayed(next,"fresh",1));eventually([&]{app([]{});return snap(next).at("timers").as_int64()==1;});
 assert(marks==before+3);
 std::cout<<"PASS actual live package update preload="<<preload<<" mode="<<(fault?"fault":"success")<<" old_app="<<old<<" new_app="<<next<<" old_instance="<<old_state->instance<<" new_instance="<<system.app_execution_state(next)->instance<<" runtime_version="<<snap(next).at("version").as_string()<<" old-token/Promise/timer/GUI-isolated private-data-preserved fresh-positive-controls=3"<<std::endl;
 storage->before_rename={};callbacks.clear();system.deinit();assert(!impl.task_scheduler_||!impl.task_scheduler_->is_running());
 svc::Storage::get_instance().set_file_system_mutation_guard({});svc::Storage::get_instance().set_key_value_access_guard({});services.deinit();rt::RuntimeBackendRegistry::remove_all_plugins();
}
