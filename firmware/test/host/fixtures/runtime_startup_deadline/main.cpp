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

#include <thread>
#include <chrono>
namespace deadline_fixture {
bool timed_out(rt::AppId); bool armed(rt::AppId); size_t pending(rt::AppId);
bool same_id_epoch(const std::string&);rt::NativeResult nested(rt::AppId);rt::NativeResult nested_start(rt::AppId);void observe(rt::AppId);
}
static int entered=0,caught=0,finally_reached=0,stop_entered=0,stop_completed=0,committed=0;
static int64_t last_token=0;
static bool service_bound=false;
static std::vector<rt::NativeAsyncCallback> held;
int main(int argc,char **argv)
{
 assert(argc==4);
 const bool missing_controls=std::string(argv[3])=="controls";
 const bool probe_running=std::string(argv[3])=="probe";
 const bool restart_slow=std::string(argv[3])=="restart";
 const auto root=std::filesystem::canonical(argv[1]);
 const auto script=std::filesystem::canonical(argv[2]);
 auto&services=svc::ServiceManager::get_instance();
 assert(services.init()); assert(services.add_service(std::make_shared<HostStorage>(root)));
 auto&backend=rt::js::Backend::get_instance();
 core::System system;auto&impl=*system.impl_;
 impl.task_scheduler_=std::make_shared<esp_brookesia::lib_utils::TaskScheduler>();
 esp_brookesia::lib_utils::TaskScheduler::StartConfig sc;sc.worker_configs.resize(2);
 assert(impl.task_scheduler_->start(sc));assert(impl.configure_task_groups());
 impl.gui_runtime_=std::make_unique<esp_brookesia::gui::Runtime>(std::make_unique<MockBackend>(),esp_brookesia::gui::RuntimeTaskConfig{.task_scheduler=impl.task_scheduler_,.gui_group=core::SYSTEM_GUI_TASK_GROUP,.event_group=core::SYSTEM_GUI_INPUT_TASK_GROUP});
 impl.host_bridge_=std::make_shared<core::SystemHostBridge>(std::make_shared<rt::RuntimeFunctionBridge>(),impl.task_scheduler_);
 impl.runtime_function_bridge_=impl.host_bridge_->get_function_bridge();impl.runtime_=std::make_unique<rt::Runtime>(impl.host_bridge_);
 constexpr core::AppId id=1;auto&record=impl.apps_[id];
 impl.host_bridge_->add_module(rt::NativeModule{.name="probe",.functions={
 {.name="entered",.function=[](const rt::NativeArgs&a)->rt::NativeResult{++entered;if(!a.empty())last_token=std::get<int64_t>(a[0]);return rt::NativeValue(true);}},
 {.name="caught",.function=[](const rt::NativeArgs&)->rt::NativeResult{++caught;return rt::NativeValue(true);}},
 {.name="finally",.function=[](const rt::NativeArgs&)->rt::NativeResult{++finally_reached;return rt::NativeValue(true);}},
 {.name="stopEntered",.function=[](const rt::NativeArgs&)->rt::NativeResult{++stop_entered;return rt::NativeValue(true);}},
 {.name="stopCompleted",.function=[](const rt::NativeArgs&)->rt::NativeResult{++stop_completed;return rt::NativeValue(true);}},
 {.name="commit",.function=[](const rt::NativeArgs&)->rt::NativeResult{++committed;return rt::NativeValue(true);}},
 {.name="native400",.function=[](const rt::NativeArgs&)->rt::NativeResult{std::this_thread::sleep_for(400ms);return rt::NativeValue(true);}},
 {.name="serviceBound",.function=[&](const rt::NativeArgs&)->rt::NativeResult{service_bound=services.get_service_info("Storage")->reference_count>0;return rt::NativeValue(service_bound);}},
 {.name="nestedStart",.function=[&](const rt::NativeArgs&)->rt::NativeResult{return deadline_fixture::nested_start(*record.runtime_app_id);}},
 {.name="nested",.function=[&](const rt::NativeArgs&)->rt::NativeResult{return deadline_fixture::nested(*record.runtime_app_id);}},
 {.name="defer",.async_function=[](const rt::NativeArgs&,rt::NativeAsyncCallback cb){held.push_back(std::move(cb));}}
 }});
 const auto path=root/"app";std::filesystem::create_directory(path);std::filesystem::copy_file(script,path/"main.js",std::filesystem::copy_options::overwrite_existing);
 const std::string document=R"JSON({"version":"0.1.1","assets":[{"type":"viewScreen","id":"screen","children":[{"type":"label","id":"title","labelProps":{"text":"preparing"}}]},{"type":"screenFlow","id":"main","screens":["screen"],"initial":"screen","transitions":[]}]})JSON";
 record.info.app_id=id;record.info.manifest={.id="host.shared-deadline",.name="Shared deadline",.kind=core::AppKind::Runtime,.preload_dom=false,.runtime_type=rt::BackendType::JavaScript,.app_path=path.string(),.entry="main.js",.resource_dir=path.string()};
 record.info.manifest.services.push_back({.name="Storage",.version="0.0.0"});
 record.gui_descriptor={.root_kind=core::GuiRootKind::JsonString,.root=document,.screen_flows={{.screen_flow="main"}}};record.context=std::make_unique<core::AppContext>(system,id);
 auto app=[&](auto fn){require(impl.run_task_sync<std::expected<void,std::string>>(core::SYSTEM_APP_TASK_GROUP,[&](){fn();return std::expected<void,std::string>{};},std::unexpected("App rejected")));};
 bool cause=false;int phases=0;
 auto drive=[&]{for(int i=0;i<5000&&record.pending_start;++i){app([&]{if(record.runtime_app_id)deadline_fixture::observe(*record.runtime_app_id);system.process_timers();++phases;cause=cause||deadline_fixture::timed_out(record.runtime_app_id.value_or(rt::INVALID_APP_ID));});std::this_thread::sleep_for(1ms);}assert(!record.pending_start);};
 require(system.request_app_start(id));const auto first_instance=record.execution.instance;
 const auto begun=std::chrono::steady_clock::now();drive();
 const auto elapsed=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-begun).count();
 const bool clean=!record.runtime_app_id&&!record.runtime_loaded&&!record.runtime_started&&!record.document_id&&record.action_connections.empty();
 const bool old_token_revoked=last_token==0||!impl.runtime_function_bridge_->attach_context(last_token);
 const bool active=record.runtime_app_id&&deadline_fixture::armed(*record.runtime_app_id);
 std::cout<<"RESULT elapsed_ms="<<elapsed<<" state="<<int(record.info.state)<<" cause="<<cause<<" clean="<<clean<<" old_token_revoked="<<old_token_revoked<<" armed="<<active<<" entered="<<entered<<" caught="<<caught<<" finally="<<finally_reached<<" stop_entered="<<stop_entered<<" stop_completed="<<stop_completed<<" committed="<<committed<<" storage_refs="<<services.get_service_info("Storage")->reference_count<<" service_bound="<<service_bound<<" held="<<held.size()<<" phases="<<phases<<" error="<<record.info.last_error<<"\n";
 // Complete unresolved Promise after successful commit and after D would have
 // elapsed: existing Running semantics must still allow this continuation.
 if(!restart_slow&&!clean&&!held.empty()){
  std::this_thread::sleep_for(230ms);held.front()(rt::NativeValue(true));
  for(int i=0;i<500&&committed==0;++i)std::this_thread::sleep_for(1ms);
  std::cout<<"LATE_RUNNING committed="<<committed<<" state="<<int(record.info.state)<<"\n";
 }
 if(probe_running&&record.runtime_app_id) {
  std::this_thread::sleep_for(230ms);
  bool callback_ok=false,fresh_async_ok=false;
  app([&]{callback_ok=impl.runtime_->call_function(*record.runtime_app_id,"post_start","callback",{}).has_value();fresh_async_ok=impl.runtime_->call_function(*record.runtime_app_id,"post_start","fresh",{}).has_value();});
  if(fresh_async_ok&&!held.empty()){held.back()(rt::NativeValue(true));for(int i=0;i<500&&committed<2;++i)std::this_thread::sleep_for(1ms);}
  std::cout<<"POST_DEADLINE callback_ok="<<callback_ok<<" fresh_async_ok="<<fresh_async_ok<<" state="<<int(record.info.state)<<" armed="<<deadline_fixture::armed(*record.runtime_app_id)<<" held="<<held.size()<<" committed="<<committed<<"\n";
 }
 if(missing_controls) {
  assert(record.runtime_app_id);
  bool hooks_ok=true,ordinary_failed=false,module_failed=false,alias_failed=false;
  app([&]{require(impl.runtime_->call_function(*record.runtime_app_id,"post_start","clear",{}));
   for(const auto *name:{"on_install","on_start","on_stop","on_pause","on_resume","on_uninstall","on_action","on_event","on_timer"})hooks_ok=impl.call_runtime_lifecycle(record,name).has_value()&&hooks_ok;
   ordinary_failed=!impl.runtime_->call_function(*record.runtime_app_id,"brookesia_app","not_standard",{});
   module_failed=!impl.runtime_->call_function(*record.runtime_app_id,"absent_module","on_start",{});
   alias_failed=!impl.runtime_->call_function(*record.runtime_app_id,"brookesia_app","on_pause_reasons_changed",{});
  });
  std::cout<<"MISSING standard9_noop="<<hooks_ok<<" ordinary_failed="<<ordinary_failed<<" module_failed="<<module_failed<<" alias_failed="<<alias_failed<<"\n";
  assert(hooks_ok&&ordinary_failed&&module_failed&&alias_failed);
 }
 if(restart_slow) {
  assert(record.info.state==core::AppState::Running);
  const auto retained_id=record.runtime_app_id;const auto old_instance=record.execution.instance;
  app([&]{require(system.stop_app(id));});
  const bool retained=record.runtime_app_id==retained_id&&record.runtime_loaded;
  std::this_thread::sleep_for(230ms);
  std::ofstream(path/"main.js")<<"globalThis.brookesia_app={on_start(){probe.entered(brookesia.current_app_context());while(true){}},on_stop(){probe.stopEntered();return true;}};";
  require(system.request_app_start(id));const auto restart_begun=std::chrono::steady_clock::now();drive();
  const double restart_ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-restart_begun).count();
  for(auto&cb:held)cb(rt::NativeValue(true));std::this_thread::sleep_for(10ms);
  const bool restart_clean=!record.runtime_app_id&&!record.runtime_loaded&&!record.document_id&&record.action_connections.empty();
  std::cout<<"RESTART retained="<<retained<<" fresh_instance="<<(record.execution.instance!=old_instance)<<" elapsed_ms="<<restart_ms<<" cause="<<cause<<" clean="<<restart_clean<<" old_async_committed="<<committed<<" state="<<int(record.info.state)<<"\n";
  assert(retained&&cause&&restart_clean&&committed==0&&record.info.state==core::AppState::Error);
 }
 // Failed startup's old callback and token must remain revoked after reopen.
 if(clean){
  auto old_callbacks=std::move(held);held.clear();const auto token_before=last_token;
  std::ofstream(path/"main.js")<<"globalThis.brookesia_app={on_start(){probe.entered(brookesia.current_app_context());return true;},on_stop(){return true;}};";
  require(system.request_app_start(id));drive();
  for(auto&cb:old_callbacks)cb(rt::NativeValue(true));std::this_thread::sleep_for(10ms);
  const bool fresh=record.info.state==core::AppState::Running&&record.execution.instance!=first_instance&&last_token!=token_before&&(token_before==0||!impl.runtime_function_bridge_->attach_context(token_before));
  std::cout<<"REOPEN fresh="<<fresh<<" old_async_committed="<<committed<<"\n";assert(fresh&&committed==0);
 }
 system.deinit();const bool epoch=deadline_fixture::same_id_epoch(root.string());std::cout<<"EPOCH same_id_isolation="<<epoch<<"\n";assert(epoch);services.deinit();rt::RuntimeBackendRegistry::remove_all_plugins();
 return 0;
}
