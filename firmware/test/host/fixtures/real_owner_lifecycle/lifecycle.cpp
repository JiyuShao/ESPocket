// SPDX-License-Identifier: Apache-2.0
#include <cassert>
#include <filesystem>
#include <fstream>
#include <future>
#include <iostream>
#include <sstream>
#include "mock_backend.hpp"
#include "brookesia/runtime_js.hpp"
#include "brookesia/service_helper/system/storage.hpp"
#include "brookesia/service_manager.hpp"
#include "private/system/impl.hpp"
namespace core=esp_brookesia::system::core;
namespace rt=esp_brookesia::runtime;
namespace svc=esp_brookesia::service;
using namespace std::chrono_literals;

// Only the file transport is replaced. Actual ServiceManager/Helper dispatch,
// Core lifecycle, host bridge, Runtime, QuickJS and GUI owners remain intact.
class HostStorage final: public svc::ServiceBase {
public:
 explicit HostStorage(std::filesystem::path root):ServiceBase({.name="Storage",.description="Native fixture file transport",.version="0.0.0"}),root_(std::move(root)){}
 std::vector<svc::FunctionSchema> get_function_schemas() override {
  using namespace svc;
  return {{.name="FSStat",.parameters={{.name="Path",.type=FunctionValueType::String}},.require_scheduler=false,.return_value=FunctionReturnSchema{.type=FunctionValueType::Object}},
  {.name="FSRead",.parameters={{.name="Path",.type=FunctionValueType::String},{.name="Buffer",.type=FunctionValueType::RawBuffer}},.require_scheduler=false,.return_value=FunctionReturnSchema{.type=FunctionValueType::Number}},
  {.name="FSReadText",.parameters={{.name="Path",.type=FunctionValueType::String}},.require_scheduler=false,.return_value=FunctionReturnSchema{.type=FunctionValueType::String}}};
 }
 FunctionHandlerList get_function_handlers() override {
  return {[this](svc::FunctionParameterMap&&p){auto path=checked(p);bool exists=std::filesystem::is_regular_file(path);return svc::FunctionResult{.success=true,.data=boost::json::object{{"type",exists?"File":"Missing"},{"exists",exists},{"size",exists?std::filesystem::file_size(path):0},{"mtime_ms",0}}};},
  [this](svc::FunctionParameterMap&&p){auto path=checked(p);auto buffer=std::get<svc::RawBuffer>(p.at("Buffer"));std::ifstream f(path,std::ios::binary);f.read(buffer.to_ptr<char>(),buffer.data_size);return svc::FunctionResult{.success=true,.data=double(f.gcount())};},
  [this](svc::FunctionParameterMap&&p){std::ifstream f(checked(p));std::ostringstream out;out<<f.rdbuf();return svc::FunctionResult{.success=true,.data=out.str()};}};
 }
private:
 std::filesystem::path checked(const svc::FunctionParameterMap&p){auto path=std::filesystem::weakly_canonical(std::get<std::string>(p.at("Path")));auto relative=path.lexically_relative(root_);if(relative.empty()||*relative.begin()=="..")throw std::runtime_error("outside fixture root");return path;}
 std::filesystem::path root_;
};
template<class T> T require(std::expected<T,std::string> value){if(!value){std::cerr<<value.error()<<"\n";std::abort();}return std::move(*value);}
void require(std::expected<void,std::string> value){if(!value){std::cerr<<value.error()<<"\n";std::abort();}}

bool exercise(const std::filesystem::path &root, bool preload){

 auto &backend=rt::js::Backend::get_instance();assert(backend.get_type()==rt::BackendType::JavaScript);
 core::System system;auto &impl=*system.impl_;
 impl.task_scheduler_=std::make_shared<esp_brookesia::lib_utils::TaskScheduler>();
 esp_brookesia::lib_utils::TaskScheduler::StartConfig sc;sc.worker_configs.resize(2);assert(impl.task_scheduler_->start(sc));assert(impl.configure_task_groups());
 auto mock=std::make_unique<MockBackend>();auto *mock_ptr=mock.get();
 impl.gui_runtime_=std::make_unique<esp_brookesia::gui::Runtime>(std::move(mock),esp_brookesia::gui::RuntimeTaskConfig{.task_scheduler=impl.task_scheduler_,.gui_group=core::SYSTEM_GUI_TASK_GROUP,.event_group=core::SYSTEM_GUI_INPUT_TASK_GROUP});
 impl.host_bridge_=std::make_shared<core::SystemHostBridge>(std::make_shared<rt::RuntimeFunctionBridge>(),impl.task_scheduler_);
 impl.runtime_function_bridge_=impl.host_bridge_->get_function_bridge();impl.runtime_=std::make_unique<rt::Runtime>(impl.host_bridge_);

 uint64_t epoch=41;unsigned accepted_activity=0;
 impl.config_.native_pointer_access=[&](core::AppId){return std::optional<uint64_t>(epoch);};
 impl.config_.user_activity=[&](core::AppId){++accepted_activity;};
 std::vector<rt::NativeAsyncCallback> callbacks;
 impl.host_bridge_->add_module(rt::NativeModule{.name="delay",.functions={{.name="wait",.function=nullptr,.async_function=[&](const rt::NativeArgs&,rt::NativeAsyncCallback cb){callbacks.push_back(std::move(cb));}}}});
 const auto path=root/(preload?"retained":"unloaded");std::filesystem::create_directory(path);
 std::ofstream(path/"main.js")<<R"JS(
 globalThis.entries=(globalThis.entries||0)+1;
 globalThis.starts=globalThis.starts||0;globalThis.stops=globalThis.stops||0;
 globalThis.actions=globalThis.actions||0;globalThis.completed=globalThis.completed||0;
 globalThis.throwStop=false;
 globalThis.brookesia_app={
 on_start(){starts++;return true;},on_stop(){stops++;if(throwStop)throw Error("intentional-stop-failure");return true;},
 on_action(){actions++;return true;},
 snapshot(){return JSON.stringify({entries,starts,stops,actions,completed});},
 token(){return brookesia.current_app_context();},begin(){delay.wait().then(()=>completed++).catch(()=>{});return true;},
 resetActions(){actions=0;return true;},
 failStop(){throwStop=true;return true;}};
 )JS";
 const std::string document=R"JSON({"version":"0.1.1","assets":[
 {"type":"viewScreen","id":"screen","children":[{"type":"label","id":"title","bindings":{"labelProps.text":"text"},"labelProps":{"text":"initial"},"events":[{"type":"clicked","action":"proof"}]}]},
 {"type":"screenFlow","id":"main","screens":["screen"],"initial":"screen","transitions":[]}]})JSON";
 constexpr core::AppId id=1;
 auto &record=impl.apps_[id];record.info.app_id=id;
 record.info.manifest={.id="host.real-owner",.name="Real Owner",.kind=core::AppKind::Runtime,.preload_dom=preload,.runtime_type=rt::BackendType::JavaScript,.app_path=path.string(),.entry="main.js",.resource_dir=path.string()};
 record.preload_dom=preload;record.gui_descriptor={.root_kind=core::GuiRootKind::JsonString,.root=document,.screen_flows={{.screen_flow="main"}}};
 record.context=std::make_unique<core::AppContext>(system,id);
 auto gui=[&](auto fn){require(impl.run_task_sync<std::expected<void,std::string>>(core::SYSTEM_GUI_TASK_GROUP,[&](){fn();return std::expected<void,std::string>{};},std::unexpected("GUI rejected")));};
 auto app=[&](auto fn){require(impl.run_task_sync<std::expected<void,std::string>>(core::SYSTEM_APP_TASK_GROUP,[&](){fn();return std::expected<void,std::string>{};},std::unexpected("App rejected")));};
 auto call=[&](const char*name){return require(impl.runtime_->call_function(*record.runtime_app_id,"brookesia_app",name));};
 auto snapshot=[&](){return boost::json::parse(std::get<std::string>(call("snapshot"))).as_object();};
 gui([&]{require(impl.prepare_installed_app_gui(record));});
 assert(bool(record.document_id)==preload);assert(!record.runtime_loaded);
 require(system.start_app(id));auto first=system.app_execution_state(id);assert(first&&first->instance&&first->activity_epoch==epoch);
 assert(snapshot().at("entries").as_int64()==1&&snapshot().at("starts").as_int64()==1);
 auto first_doc=*record.document_id;auto first_token=std::get<int64_t>(call("token"));call("begin");assert(callbacks.size()==1);
 require(system.gui_subscribe_action(id,"proof"));assert(record.action_connections.size()==1);
 gui([&]{impl.gui_runtime_->set_binding_value(first_doc,"/screen/title","text","retained");});
 require(system.stop_app(id));assert(!system.app_execution_state(id));assert(record.action_connections.empty());assert(!impl.runtime_function_bridge_->attach_context(first_token));
 assert(bool(record.document_id)==preload);if(preload)assert(*record.document_id==first_doc);
 ++epoch;require(system.start_app(id));auto second=system.app_execution_state(id);assert(second&&second->instance!=first->instance&&second->activity_epoch==epoch);
 assert(!system.report_app_user_activity(id,first->instance,*first->activity_epoch));assert(!system.report_app_user_activity(id,second->instance,*first->activity_epoch));assert(system.report_app_user_activity(id,second->instance,epoch)&&accepted_activity==1);
 assert(snapshot().at("entries").as_int64()==2&&snapshot().at("starts").as_int64()==2&&snapshot().at("stops").as_int64()==1);
 if(preload){assert(*record.document_id==first_doc);gui([&]{assert(impl.gui_runtime_->find_view(first_doc,"/screen/title").as_label().text()=="retained");});}
 else assert(*record.document_id!=first_doc);
 callbacks[0](rt::NativeValue(int64_t(7)));assert(snapshot().at("completed").as_int64()==0);
 call("begin");callbacks[1](rt::NativeValue(int64_t(8)));assert(snapshot().at("completed").as_int64()==1);
 auto second_token=std::get<int64_t>(call("token"));call("failStop");auto stop=system.stop_app(id);assert(!stop&&stop.error().find("intentional-stop-failure")!=std::string::npos);assert(record.info.state==core::AppState::Error&&!record.runtime_started);assert(!system.app_execution_state(id));
 assert(!impl.runtime_function_bridge_->attach_context(second_token));
 require(system.start_app(id));assert(snapshot().at("starts").as_int64()==3);
 std::cout<<"PASS actual Core lifecycle preload_dom="<<preload<<": Core hooks, fresh instance/activity epoch, stop/throw cleanup, retained versus unloaded DOM, real JS callbacks\n";
 // Queue an actual GUI->Core action while the SystemApp strand is occupied.
 // Reentrant public lifecycle calls use that same legitimate Owner task domain;
 // the queued SystemAppInput handler must not cross into the reopened instance.
 require(system.gui_subscribe_action(id,"proof"));
 // Control: the same backend route delivers once when drained in its original instance.
 gui([&]{auto handle=mock_ptr->handle_for_path("/screen/title");assert(handle.is_valid());mock_ptr->emit_event({.handle=handle,.type=EventType::Clicked,.action="proof",.payload={}});});
 gui([]{});app([]{});
 assert(snapshot().at("actions").as_int64()==1);call("resetActions");
 std::cout<<"PASS original-instance event drain control preload_dom="<<preload<<" actions=1\n";
 const auto queued_from=system.app_execution_state(id);assert(queued_from);
 assert(snapshot().at("actions").as_int64()==0);
 unsigned emitted=0;
 app([&]{
  gui([&]{auto handle=mock_ptr->handle_for_path("/screen/title");assert(handle.is_valid());++emitted;mock_ptr->emit_event({.handle=handle,.type=EventType::Clicked,.action="proof",.payload={}});});
  gui([]{}); // FIFO barrier: GUIInput posted Core AppInput while App strand remains held.
  const auto pending=impl.task_scheduler_->get_group_task_count(core::SYSTEM_APP_INPUT_TASK_GROUP);assert(pending>0);
  require(system.stop_app(id));assert(!system.app_execution_state(id));
  ++epoch;require(system.start_app(id));
  const auto reopened=system.app_execution_state(id);assert(reopened&&reopened->instance!=queued_from->instance&&reopened->activity_epoch==epoch);
  std::cout<<"QUEUE CONTROL preload_dom="<<preload<<" emitted="<<emitted<<" pending_SystemAppInput="<<pending<<" old_instance="<<queued_from->instance<<" old_activity_epoch="<<*queued_from->activity_epoch<<" new_instance="<<reopened->instance<<" new_activity_epoch="<<*reopened->activity_epoch<<"\n";
 });
 assert(impl.task_scheduler_->wait_group(core::SYSTEM_APP_INPUT_TASK_GROUP,3000));
 assert(emitted==1);
 auto observed=snapshot().at("actions").as_int64();bool isolated=observed==0;
 if(!isolated)std::cerr<<"FAIL stale GUI/Core action crossed Running Instance: preload_dom="<<preload<<" actions="<<observed<<" expected=0\n";
 else {
  std::cout<<"PASS stale callbacks isolated preload_dom="<<preload<<"\n";
  require(system.gui_subscribe_action(id,"proof"));
  gui([&]{auto handle=mock_ptr->handle_for_path("/screen/title");assert(handle.is_valid());mock_ptr->emit_event({.handle=handle,.type=EventType::Clicked,.action="proof",.payload={}});});
  gui([]{});app([]{});
  assert(snapshot().at("actions").as_int64()==1);
  std::cout<<"PASS reopened-instance event control preload_dom="<<preload<<" actions=1\n";
 }
 callbacks.clear();system.deinit();assert(!impl.task_scheduler_||!impl.task_scheduler_->is_running());
 return isolated;
}
int main(int argc,char**argv){assert(argc==2);auto root=std::filesystem::canonical(argv[1]);auto &services=svc::ServiceManager::get_instance();assert(services.init());assert(services.add_service(std::make_shared<HostStorage>(root)));
 bool a=exercise(root,false);bool b=exercise(root,true);services.deinit();rt::RuntimeBackendRegistry::remove_all_plugins();return a&&b?0:1;
}

