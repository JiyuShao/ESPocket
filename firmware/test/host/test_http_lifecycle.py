"""Run real HTTP/ServiceBase lifecycle methods on the pinned native scheduler.

TaskScheduler, its facade, Boost.Asio and Boost.Thread pthread implementation are
compiled intact. HAL transactions, signal delivery and the HTTP state machine
are boundary ports; no substitute scheduler or reset-that-joins is involved.
Private and shared active teardown, queued cancellation and real Manager
unbind/remove/readd/restart are covered with 1/2 shared workers and actual
Base event post/state-lock handling through thin signal/schema registries.
The cancellation/completion observer only chooses an interleaving; it neither
replaces production methods nor mutates their state.
This is not ESP/FreeRTOS, real TLS timing or Store/device acceptance.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/firmware'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare_patched_component import prepare
from test_audio_output_reservation import method


def sources(folder):
    components = ROOT / 'firmware/managed_components'
    utils = prepare(components / 'espressif__brookesia_lib_utils',
                    ROOT / 'firmware/patches/espressif__brookesia_lib_utils/0.8.2/manifest.json', folder / 'utils')
    boost = prepare(components / 'espressif__esp-boost',
                    ROOT / 'firmware/patches/espressif__esp-boost/0.6.0/manifest.json', folder / 'boost')
    http = components / 'espressif__brookesia_service_http'
    manifest = ROOT / 'firmware/patches/espressif__brookesia_service_http/0.8.2/manifest.json'
    http = prepare(http, manifest, folder / 'http')
    manager = prepare(components / 'espressif__brookesia_service_manager',
                      ROOT / 'firmware/patches/espressif__brookesia_service_manager/0.8.2/manifest.json', folder / 'manager')
    return utils, boost, http, manager


def lifecycle_methods(http, manager):
    text = (http / 'src/service_http.cpp').read_text()
    signatures = (
        'bool Http::on_init()', 'bool Http::on_start()', 'void Http::on_stop()', 'void Http::on_deinit()',
        'std::expected<std::shared_ptr<Http::RequestContext>, std::string> Http::submit_request(',
        'void Http::execute_request(', 'Http::HttpResponse Http::perform_request(',
        'Http::ErrorCode Http::perform_once(', 'void Http::finish_context(',
        'void Http::cleanup_finished_requests()', 'void Http::set_context_state(',
        'void Http::set_context_transaction(', 'void Http::clear_context_transaction(',
        'void Http::cancel_all_requests()', 'void Http::close_context_transaction(',
    )
    result = ''.join(method(text, signature) for signature in signatures)
    # A scheduling-only observer pauses cancellation after its queued snapshot.
    # It changes no production state and lets the real worker win completion.
    boundary = '        close_context_transaction(*context);'
    assert result.count(boundary) == 1
    result = result.replace(boundary, boundary + '\n        if (after_cancel_snapshot) after_cancel_snapshot();')
    result = result.replace('    cleanup_finished_requests();', '    if (before_finish_cleanup) before_finish_cleanup();\n    cleanup_finished_requests();')
    # The same before-execute and after-Running observation points exist in
    # checkpoint1c and the repair; observers only select scheduling interleavings.
    result = result.replace('execute_request(context);',
                            'if (after_dispatch_claim) after_dispatch_claim();\n            execute_request(context);', 1)
    boundary = '        context->state = RequestState::Running;\n    }\n    publish_request_started(*context);'
    result = result.replace(boundary, boundary.replace('    publish_request_started',
                            '    if (after_running_transition) after_running_transition();\n    publish_request_started'))
    result = result.replace('    set_context_state(context, RequestState::Running);',
                            '    set_context_state(context, RequestState::Running);\n    if (after_running_transition) after_running_transition();')
    result = result.replace('    auto task = [this, context]() {\n',
                            '    auto task = [this, context]() {\n        if (before_dispatch_gate) before_dispatch_gate();\n', 1)

    # Observe private admission/stop boundaries without mutating product state.
    result = result.replace('    };\n    {\n        std::lock_guard<std::mutex> lock(contexts_mutex_);\n        if (!accepting_requests_',
                            '    };\n    if (before_request_admission) before_request_admission();\n    {\n        std::lock_guard<std::mutex> lock(contexts_mutex_);\n        if (!accepting_requests_')
    result = result.replace('        contexts_[context->request_id] = context;\n        // Both native post',
                            '        contexts_[context->request_id] = context;\n        if (after_request_registration) after_request_registration();\n        // Both native post')
    result = result.replace('    set_general_state(GeneralState::Stopping);\n    cancel_all_requests();',
                            '    if (after_stop_snapshot) after_stop_snapshot();\n    set_general_state(GeneralState::Stopping);\n    cancel_all_requests();')
    drain = '    for (const auto &completion : completions) {\n        completion.wait();\n    }'
    result = result.replace(drain, drain + '\n    if (after_owner_drain) after_owner_drain();')
    base = (manager / 'src/service/base.cpp').read_text()
    result += ''.join(method(base, signature) for signature in (
        'bool ServiceBase::init(', 'bool ServiceBase::init_internal(',
        'bool ServiceBase::start()', 'bool ServiceBase::start_internal()', 'void ServiceBase::stop()',
        'void ServiceBase::Impl::stop_internal(', 'void ServiceBase::deinit()',
        'void ServiceBase::Impl::deinit_internal_locked(',
        'bool ServiceBase::publish_event(const std::string &event_name, EventItemMap event_items, bool use_dispatch)',
    ))
    event_start = result.index('    auto emit_signal_task = ')
    event_body = result.index('() {\n', event_start) + len('() {\n')
    result = result[:event_body] + '        if (before_event_lock) before_event_lock();\n' + result[event_body:]
    return result


PRELUDE = r'''
#include "brookesia/lib_utils/task_scheduler.hpp"
#include "brookesia/lib_utils/function_guard.hpp"
#include "brookesia/lib_utils/check.hpp"
#include "brookesia/lib_utils/log.hpp"
#include <boost/thread/shared_mutex.hpp>
#include <boost/thread/condition_variable.hpp>
#include <atomic>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <expected>
#include <future>
#include <functional>
#include <iostream>
#include <map>
#include <list>
#include <mutex>
#include <optional>
#include <semaphore>
#include <string>
#include <thread>
#include <vector>
using namespace std::chrono_literals;
namespace lib_utils = esp_brookesia::lib_utils;
#define BROOKESIA_DESCRIBE_TO_STR(...) std::string("fixture")
#define BROOKESIA_SERVICE_HTTP_PROGRESS_PUBLISH_INTERVAL_MS 1000
#define BROOKESIA_SERVICE_HTTP_MAX_CONCURRENT_REQUESTS 1
#define BROOKESIA_SERVICE_HTTP_VER_MAJOR 0
#define BROOKESIA_SERVICE_HTTP_VER_MINOR 8
#define BROOKESIA_SERVICE_HTTP_VER_PATCH 2
#define BROOKESIA_SERVICE_HTTP_BUFFER_SIZE 64
#define BROOKESIA_SERVICE_HTTP_MAX_MEMORY_BODY_SIZE 64
std::function<void()> before_event_lock,after_cancel_snapshot,before_finish_cleanup,after_dispatch_claim,after_running_transition,before_dispatch_gate,before_request_admission,after_request_registration,after_stop_snapshot,after_owner_drain;
struct Control {
 int stage=0;
 std::atomic<int> open_calls=0,read_calls=0,cancel_calls=0,destroyed=0,active=0;
 std::atomic<bool> entered_once=false,cancelled=false;
 std::promise<void> entered_promise,cancel_promise,release_promise;
 std::shared_future<void> entered=entered_promise.get_future().share();
 std::shared_future<void> cancel_seen=cancel_promise.get_future().share();
 std::shared_future<void> release=release_promise.get_future().share();
 void block(int where){if(stage!=where)return;++active;
  if(!entered_once.exchange(true))entered_promise.set_value();
  release.wait();--active;
 }
};
struct Helper {enum class HttpMethod {Get,Head};};
enum class ErrorCode {Ok,Canceled,RequestFailed,ClientInitFailed,BodyTooLarge};
struct HttpRequest {unsigned timeout_ms=100,retry_count=2;Helper::HttpMethod method=Helper::HttpMethod::Get;
 std::string download_path,url="https://fixture.invalid";size_t max_response_size=64;};
struct HttpResponse {uint64_t request_id=0;ErrorCode error=ErrorCode::Ok;int status_code=0;std::string error_message,body;};
struct Transaction {
 std::shared_ptr<Control> c;
 explicit Transaction(std::shared_ptr<Control> value):c(std::move(value)){}
 ~Transaction(){assert(c->active==0);++c->destroyed;}
 ErrorCode open(const HttpRequest&,HttpResponse&r,uint32_t&n){++c->open_calls;c->block(1);r.status_code=200;n=0;return c->cancelled?ErrorCode::Canceled:ErrorCode::Ok;}
 int read(char*,size_t,std::string&){++c->read_calls;c->block(2);return 0;}
 bool is_complete(){return !c->cancelled;}
 void cancel(){++c->cancel_calls;if(!c->cancelled.exchange(true))c->cancel_promise.set_value();}
};
struct HttpPort {std::shared_ptr<Control> c;std::shared_ptr<Transaction>create_transaction(){return std::make_shared<Transaction>(c);}};
template<class T>struct PortHandle {
 std::shared_ptr<T> p;T*operator->(){return p.get();}explicit operator bool()const{return bool(p);}void reset(){p.reset();}
};
namespace hal {namespace network {using HttpClientIface=HttpPort;}
 inline std::shared_ptr<Control> next;
 template<class T>PortHandle<T> acquire_first_interface(){return {std::make_shared<T>(T{next})};}
}
struct StateMachine {
 bool running=false;bool init(){return true;}
 template<class T>void set_time_sync_checker(T){}
 template<class T>void set_state_changed_callback(T){}
 bool start(std::shared_ptr<lib_utils::TaskScheduler>,const std::string&){running=true;return true;}
 void stop(){running=false;}
};
struct Binding {void release(){}};
using FunctionRegistry=int;
using EventItemMap=std::map<std::string,int>;
struct Signal {
 int slots=0;std::atomic<int>delivered=0;
 int num_slots()const{return slots;}
 void operator()(const std::string&,const EventItemMap&){++delivered;}
};
struct EventRegistry {
 struct Schema{bool require_scheduler=true;}schema;
 std::shared_ptr<Signal>signal=std::make_shared<Signal>();
 auto get_signal(const std::string&){return signal;}
 auto get_schema(const std::string&){return &schema;}
 bool validate_items(const std::string&,const EventItemMap&){return true;}
};
struct ServiceBase {
 enum class SchedulerType{Main,Secondary};
 struct Attributes {std::string name="Http",description="fixture",version="0.8.2";
 bool bindable=true;std::vector<std::string>dependencies;SchedulerType scheduler_type=SchedulerType::Main;
 std::optional<lib_utils::TaskScheduler::StartConfig>task_scheduler_config=[] {lib_utils::TaskScheduler::StartConfig c;c.worker_poll_interval_ms=1;c.worker_configs.resize(2);return c;}();bool own=true;bool has_scheduler()const{return own;}
  lib_utils::TaskScheduler::StartConfig get_scheduler_config()const{
   return task_scheduler_config.value_or(lib_utils::TaskScheduler::StartConfig{});}}
 attributes;
 struct Impl {
  Attributes &attributes;explicit Impl(Attributes&a):attributes(a){}
  struct EventState{boost::shared_mutex state_mutex;std::atomic<bool>is_running=false;std::atomic<size_t>epoch=0;};
  std::shared_ptr<EventState>event_state=std::make_shared<EventState>();
  std::atomic<bool>&is_running=event_state->is_running;std::atomic<bool>is_initialized=true;
  boost::shared_mutex&state_mutex=event_state->state_mutex;boost::shared_mutex resources_mutex;
  std::shared_ptr<lib_utils::TaskScheduler>task_scheduler;
  std::shared_ptr<FunctionRegistry>function_registry=std::make_shared<FunctionRegistry>();
  std::shared_ptr<EventRegistry>event_registry=std::make_shared<EventRegistry>();
  void stop_internal(ServiceBase&,boost::unique_lock<boost::shared_mutex>*);
  void deinit_internal_locked(ServiceBase&,boost::unique_lock<boost::shared_mutex>*);
 };
 std::unique_ptr<Impl>impl_=std::make_unique<Impl>(attributes);
 virtual ~ServiceBase()=default;
 virtual bool on_init()=0;virtual bool on_start()=0;virtual void on_stop()=0;virtual void on_deinit()=0;
 bool is_running()const{return impl_->is_running;}bool is_initialized()const{return impl_->is_initialized;}
 const Attributes&get_attributes()const{return attributes;}
 auto get_task_scheduler(){return impl_->task_scheduler;}
 std::string get_call_task_group()const{return "Http_call";}std::string get_event_task_group()const{return "Http_event";}
 std::string get_request_task_group()const{return "Http_request";}
 auto get_function_schemas(){return std::vector<int>{};}auto get_function_handlers(){return std::vector<int>{};}
 auto get_event_schemas(){return std::vector<int>{};}
 bool register_functions(std::vector<int>,std::vector<int>){return true;}bool register_events(std::vector<int>){return true;}
 bool init(std::shared_ptr<lib_utils::TaskScheduler>);bool init_internal(std::shared_ptr<lib_utils::TaskScheduler>);
 void deinit_internal(){impl_->deinit_internal_locked(*this,nullptr);}
 bool publish_event(const std::string&,EventItemMap,bool use_dispatch=false);
 bool start();bool start_internal();void stop();void deinit();void stop_internal(){impl_->stop_internal(*this,nullptr);}
};
struct Http:ServiceBase {
 using ErrorCode=::ErrorCode;using HttpResponse=::HttpResponse;using HttpRequest=::HttpRequest;using HttpTransaction=Transaction;
 enum class RequestState {Queued,Running,Completed,Canceled,Failed};
 enum class GeneralState {Idle,Inited,Started,TimeSyncing,Stopping,Stopped};
 struct RequestContext {
  uint64_t request_id=0;HttpRequest request;HttpResponse response;RequestState state=RequestState::Queued;
  std::atomic<uint32_t>downloaded=0,total=0;lib_utils::TaskSchedulerTaskId task_id=0;
  std::mutex transaction_mutex;std::shared_ptr<Transaction>transaction;std::atomic<bool>cancel_requested=false;
  std::shared_ptr<std::promise<HttpResponse>>response_promise;bool retain_after_finish=true;
  std::mutex dispatch_mutex;bool dispatch_started=false,dispatch_abandoned=false;
  std::promise<void>completion_promise;std::shared_future<void>completion_future=completion_promise.get_future().share();
 };
 struct Statistics {unsigned submitted_count=0,completed_count=0,canceled_count=0,failed_count=0;}statistics_;
 std::shared_ptr<lib_utils::TaskScheduler>scheduler_;PortHandle<HttpPort>http_iface_;Binding sntp_binding_;
 std::unique_ptr<StateMachine>state_machine_=std::make_unique<StateMachine>();
 GeneralState general_state_=GeneralState::Idle;std::mutex contexts_mutex_,pending_progress_mutex_;
 std::optional<int>pending_progress_;lib_utils::TaskSchedulerTaskId progress_emitter_task_id_=0;
 std::map<uint64_t,std::shared_ptr<RequestContext>>contexts_;unsigned running_request_count_=0;
 std::map<uint64_t,std::shared_future<void>>request_completions_;bool accepting_requests_=false;
 bool throw_terminal_publication=false;std::atomic<uint64_t>next_request_id_=1;std::atomic<int>started=0,finished=0;
 std::map<uint64_t,int>terminals;
 bool on_init()override;bool on_start()override;void on_stop()override;void on_deinit()override;
 bool is_time_synced(){return true;}void set_general_state_from_state_machine(GeneralState s){set_general_state(s);}
 std::string get_state_task_group(){return get_call_task_group();}
 bool start_time_sync_if_available(bool&started){started=false;return true;}
 void set_general_state(GeneralState s){general_state_=s;}void emit_pending_progress(){}
 bool validate_request(HttpRequest&,std::string&){return true;}
 void publish_request_started(const RequestContext&){++started;publish_event("RequestStarted",{});}
 void publish_request_finished(const RequestContext&c){{std::lock_guard lock(contexts_mutex_);++terminals[c.request_id];++finished;}if(throw_terminal_publication)throw std::runtime_error("injected publication failure");publish_event("RequestFinished",{});}
 void publish_request_progress(const RequestContext&){}
 std::expected<std::shared_ptr<RequestContext>,std::string>submit_request(HttpRequest,std::shared_ptr<std::promise<HttpResponse>> = nullptr);
 void execute_request(std::shared_ptr<RequestContext>);HttpResponse perform_request(std::shared_ptr<RequestContext>);
 ErrorCode perform_once(std::shared_ptr<RequestContext>,HttpResponse&);
 ErrorCode perform_file_response_body_with_safe_stack(std::shared_ptr<RequestContext>,HttpResponse&,std::shared_ptr<Transaction>){assert(false);return ErrorCode::RequestFailed;}
 void finish_context(std::shared_ptr<RequestContext>,HttpResponse,bool queued_only=false);void cleanup_finished_requests();
 void set_context_state(std::shared_ptr<RequestContext>,RequestState);
 void set_context_transaction(RequestContext&,std::shared_ptr<Transaction>);void clear_context_transaction(RequestContext&);
 void cancel_all_requests();void close_context_transaction(RequestContext&);
};
bool should_retry_status(const HttpRequest&,int s){return s==503;}
size_t get_effective_limit(size_t value,size_t fallback){return value?value:fallback;}
'''

MANAGER_PORTS = r"""
struct ServiceBinding {
 using UnbindCallback=std::function<void(const std::string&)>;
 UnbindCallback unbind_callback_;std::shared_ptr<ServiceBase>service_;std::vector<ServiceBinding>dependencies_;
 ServiceBinding()=default;
 ServiceBinding(UnbindCallback cb,std::shared_ptr<ServiceBase>s,std::vector<ServiceBinding>d):unbind_callback_(std::move(cb)),service_(std::move(s)),dependencies_(std::move(d)){}
 ServiceBinding(const ServiceBinding&)=delete;ServiceBinding&operator=(const ServiceBinding&)=delete;
 ServiceBinding(ServiceBinding&&)noexcept;ServiceBinding&operator=(ServiceBinding&&)noexcept;
 ~ServiceBinding(){release();}void release();bool is_valid()const{return service_&&service_->is_running();}
 explicit operator bool()const{return is_valid();}
};
struct ServiceManager {
 enum class ServiceState{Stopped,Starting,Running,Stopping};
 struct RuntimeServiceInfo{size_t ref_count=0;std::shared_ptr<ServiceBase>service;ServiceState state=ServiceState::Stopped;boost::condition_variable_any transition_cv;};
 boost::shared_mutex service_mutex_;std::map<std::string,RuntimeServiceInfo>services_;std::list<std::string>service_init_order_;
 std::shared_ptr<lib_utils::TaskScheduler>task_scheduler_;
 bool is_initialized()const{return true;}
 bool add_service(std::shared_ptr<ServiceBase>);bool remove_service(const std::string&);
 std::shared_ptr<lib_utils::TaskScheduler>get_service_task_scheduler(const ServiceBase::Attributes&);
 ServiceBinding bind(const std::string&);void unbind(const std::string&);
};
"""


def manager_methods(manager):
    text = (manager / 'src/service/manager.cpp').read_text()
    return ''.join(method(text, signature) for signature in (
        'ServiceBinding::ServiceBinding(ServiceBinding &&',
        'ServiceBinding &ServiceBinding::operator=(', 'void ServiceBinding::release()',
        'bool ServiceManager::add_service(',
        'std::shared_ptr<lib_utils::TaskScheduler> ServiceManager::get_service_task_scheduler(',
        'bool ServiceManager::remove_service(', 'ServiceBinding ServiceManager::bind(',
        'void ServiceManager::unbind(',
    ))


MAIN = r'''
void start(Http&h,const std::shared_ptr<Control>&c){
 hal::next=c;
 // Reinitialization must rebuild registries through the real Base lifecycle;
 // simply flipping is_initialized after deinit is not a legal restart.
 if(!h.is_initialized())assert(h.init(h.impl_->task_scheduler));
 h.state_machine_=std::make_unique<StateMachine>();
 if(!h.impl_->task_scheduler)h.impl_->task_scheduler=std::make_shared<lib_utils::TaskScheduler>();
 assert(h.start_internal());
}
void require_ready(const std::shared_future<void>&f){assert(f.wait_for(3s)==std::future_status::ready);}
void active_case(int stage,bool deinit){
 Http h;auto c=std::make_shared<Control>();c->stage=stage;start(h,c);
 auto p=std::make_shared<std::promise<HttpResponse>>();auto future=p->get_future();auto ctx=h.submit_request({},p);assert(ctx);
 require_ready(c->entered);auto scheduler=h.impl_->task_scheduler;
 auto stop=std::async(std::launch::async,[&]{if(deinit)h.deinit();else h.stop();});
 require_ready(c->cancel_seen);
 // Cancellation is not a join: an active native worker is still in the HAL port.
 assert(c->active==1&&c->destroyed==0);assert(stop.wait_for(20ms)==std::future_status::timeout);
 c->release_promise.set_value();assert(stop.wait_for(3s)==std::future_status::ready);stop.get();
 assert(future.wait_for(0s)==std::future_status::ready);assert(future.get().error==ErrorCode::Canceled);
 assert(c->destroyed==1&&c->active==0&&h.finished==1&&h.terminals[(*ctx)->request_id]==1);
 assert(!scheduler->is_running()&&!h.is_running()&&h.running_request_count_==0);
 if(deinit){assert(!h.is_initialized()&&h.contexts_.empty());h.deinit();}
 else {h.stop();h.deinit();}
 // A new cycle must not inherit contexts or a stopped scheduler projection.
 auto next=std::make_shared<Control>();start(h,next);
 auto again=std::make_shared<std::promise<HttpResponse>>();auto result=again->get_future();assert(h.submit_request({},again));
 assert(result.wait_for(3s)==std::future_status::ready&&result.get().error==ErrorCode::Ok);
 h.deinit();assert(h.contexts_.empty()&&h.running_request_count_==0);
}
void queued_case(bool deinit,bool shared,bool retained){
 Http h;auto c=std::make_shared<Control>();
 if(shared){
  h.attributes.own=false;h.impl_->task_scheduler=std::make_shared<lib_utils::TaskScheduler>();
  assert(h.impl_->task_scheduler->start(h.attributes.get_scheduler_config()));
 }
 start(h,c);auto scheduler=h.impl_->task_scheduler;
 std::promise<void> entered1,entered2,release;
 auto released=release.get_future().share();
 assert(scheduler->post([&]{entered1.set_value();released.wait();}));
 assert(scheduler->post([&]{entered2.set_value();released.wait();}));
 assert(entered1.get_future().wait_for(3s)==std::future_status::ready);
 assert(entered2.get_future().wait_for(3s)==std::future_status::ready);
 auto p=std::make_shared<std::promise<HttpResponse>>();auto future=p->get_future();
 auto ctx=h.submit_request({},retained?nullptr:p);assert(ctx&&h.started==0);
 auto stop=std::async(std::launch::async,[&]{if(deinit)h.deinit();else h.stop();});
 // The queued terminal must complete without either worker being available.
 if(!retained)assert((future.wait_for(3s)==std::future_status::ready) && "queued request requires terminal before worker dispatch");
 if(shared){assert(stop.wait_for(3s)==std::future_status::ready);}
 else {assert(stop.wait_for(20ms)==std::future_status::timeout);}
 release.set_value();assert(stop.wait_for(3s)==std::future_status::ready);stop.get();
 if(shared){
  // Default-group HTTP callbacks survive ServiceBase's named-group cancellation.
  // A fence in that same group proves their deferred dispatch has unwound.
  std::promise<void> fence;assert(scheduler->post([&]{fence.set_value();}));
  assert(fence.get_future().wait_for(3s)==std::future_status::ready);
  scheduler->stop();
 }
 if(!retained)assert(future.get().error==ErrorCode::Canceled);
 assert((h.started==0&&h.finished==1&&h.terminals[(*ctx)->request_id]==1) && "canceled queued callback must not restart");
 assert(h.running_request_count_==0&&c->open_calls==0&&c->destroyed==0);
 assert((*ctx)->state==Http::RequestState::Canceled);
 assert(h.statistics_.canceled_count==1&&h.statistics_.completed_count==0&&h.statistics_.failed_count==0);
 if(!deinit){assert(h.contexts_.size()==(retained?1u:0u));h.stop();h.deinit();}
 assert(h.contexts_.empty());
}
void completed_case(bool retained){
 Http h;auto c=std::make_shared<Control>();start(h,c);
 auto p=std::make_shared<std::promise<HttpResponse>>();auto future=p->get_future();
 auto ctx=h.submit_request({},retained?nullptr:p);assert(ctx);
 // The worker fence plus scheduler join makes terminal projection inspection safe.
 if(!retained)assert(future.wait_for(3s)==std::future_status::ready);
 else {
  auto deadline=std::chrono::steady_clock::now()+3s;
  while(h.finished==0&&std::chrono::steady_clock::now()<deadline)std::this_thread::yield();
  assert(h.finished==1);
 }
 h.stop();assert(h.finished==1&&h.running_request_count_==0);
 assert((*ctx)->state==Http::RequestState::Completed&&h.statistics_.completed_count==1);
 assert(h.contexts_.size()==(retained?1u:0u));
 h.stop();assert(h.finished==1);h.deinit();h.deinit();assert(h.contexts_.empty());
}
void cancel_completion_race(){
 Http h;auto c=std::make_shared<Control>();start(h,c);
 std::promise<void>entered_p,release_p;auto entered=entered_p.get_future().share(),released=release_p.get_future().share();
 // Pending callbacks can now be abandoned without owner entry. Select the
 // actual Running-before-perform boundary so cancellation/completion still race.
 after_running_transition=[&]{entered_p.set_value();released.wait();};
 auto p=std::make_shared<std::promise<HttpResponse>>();auto future=p->get_future();
 auto ctx=h.submit_request({},p);assert(ctx);require_ready(entered);
 after_cancel_snapshot=[&]{release_p.set_value();assert(future.wait_for(3s)==std::future_status::ready);};
 h.cancel_all_requests();after_cancel_snapshot={};after_running_transition={};
 h.stop();
 assert(future.get().error==ErrorCode::Canceled);
 assert((h.started==1&&h.finished==1&&h.terminals[(*ctx)->request_id]==1) && "cancel completion race requires one terminal");
 assert(h.running_request_count_==0&&h.statistics_.canceled_count==1&&c->open_calls==0);
 h.deinit();assert(h.contexts_.empty());
}
void admission_failures(){
 Http h;assert(!h.submit_request({}));assert(h.contexts_.empty()&&h.running_request_count_==0);
 auto c=std::make_shared<Control>();start(h,c);auto scheduler=h.impl_->task_scheduler;scheduler->stop();
 assert(!h.submit_request({}));assert(h.contexts_.empty()&&h.running_request_count_==0&&h.statistics_.submitted_count==0);
 assert(h.request_completions_.empty());
 h.deinit();assert(h.request_completions_.empty());
}
void publication_failure(){
 Http h;auto c=std::make_shared<Control>();start(h,c);h.throw_terminal_publication=true;
 auto p=std::make_shared<std::promise<HttpResponse>>();auto future=p->get_future();auto ctx=h.submit_request({},p);assert(ctx);
 assert(future.wait_for(3s)==std::future_status::ready&&future.get().error==ErrorCode::Ok);
 h.stop();assert(h.finished==1&&h.running_request_count_==0&&h.contexts_.empty());h.deinit();
}
int main(){
 admission_failures();publication_failure();
 cancel_completion_race();
 for(int stage:{1,2})for(bool deinit:{false,true})active_case(stage,deinit);
 for(bool deinit:{false,true})for(bool shared:{false,true})for(bool retained:{false,true})queued_case(deinit,shared,retained);
 for(bool retained:{false,true})completed_case(retained);
 std::cout<<"active/queued/retained terminal/repeated stop/deinit/restart PASS\n";
}
'''



SHARED_MAIN = r"""
void ready(const std::shared_future<void>&f){assert(f.wait_for(3s)==std::future_status::ready);}
void other_owner(const std::shared_ptr<lib_utils::TaskScheduler>&scheduler){
 std::promise<void>done;assert((scheduler->post([&]{done.set_value();},nullptr,"OtherOwner"))&&"other owner task must still be accepted");
 assert((done.get_future().wait_for(3s)==std::future_status::ready)&&"shared scheduler must keep serving other owners");
}
void shared_active(int stage,int workers,bool subscribers,bool remove){
 ServiceManager manager;manager.task_scheduler_=std::make_shared<lib_utils::TaskScheduler>();
 lib_utils::TaskScheduler::StartConfig cfg;cfg.worker_configs.resize(workers);cfg.worker_poll_interval_ms=1;
 assert(manager.task_scheduler_->start(cfg));
 auto h=std::make_shared<Http>();h->attributes.own=false;h->attributes.task_scheduler_config.reset();h->impl_->is_initialized=false;
 auto c=std::make_shared<Control>();c->stage=stage;hal::next=c;
 assert(manager.add_service(h));h->impl_->event_registry->signal->slots=subscribers?1:0;
 auto binding=manager.bind("Http");assert(binding);
 auto p=std::make_shared<std::promise<HttpResponse>>();auto response=p->get_future();auto ctx=h->submit_request({},p);assert(ctx);ready(c->entered);
 // Legal final binding release, including real Manager's Stopping exclusion.
 auto stopped=std::async(std::launch::async,[&]{binding.release();});ready(c->cancel_seen);
 assert((stopped.wait_for(20ms)==std::future_status::timeout)&&"shared stop must drain active owner before returning");
 assert(c->active==1&&c->destroyed==0&&manager.task_scheduler_->is_running());
 // One real worker is deliberately occupied. With two workers, no event
 // subscribers, another owner's task must still run while HTTP drains.
 if(workers==2&&!subscribers)other_owner(manager.task_scheduler_);
 c->release_promise.set_value();assert(stopped.wait_for(3s)==std::future_status::ready);stopped.get();
 assert(response.wait_for(0s)==std::future_status::ready&&response.get().error==ErrorCode::Canceled);
 assert(c->active==0&&c->destroyed==1&&h->running_request_count_==0&&h->finished==1);
 assert(h->statistics_.canceled_count==1&&(*ctx)->state==Http::RequestState::Canceled);
 other_owner(manager.task_scheduler_);
 if(remove){assert(manager.remove_service("Http"));assert(!h->is_initialized()&&h->contexts_.empty());}
 auto next=std::make_shared<Control>();hal::next=next;
 if(remove)assert(manager.add_service(h));
 auto rebound=manager.bind("Http");assert(rebound);
 auto p2=std::make_shared<std::promise<HttpResponse>>();auto response2=p2->get_future();auto ctx2=h->submit_request({},p2);assert(ctx2);
 assert(response2.wait_for(3s)==std::future_status::ready&&response2.get().error==ErrorCode::Ok);
 rebound.release();assert(h->running_request_count_==0&&h->statistics_.completed_count==1&&h->statistics_.canceled_count==1);
 assert(h->terminals[(*ctx)->request_id]==1&&h->terminals[(*ctx2)->request_id]==1);
 assert((*ctx2)->request_id>(*ctx)->request_id&&h->finished==2);
 assert(manager.remove_service("Http"));assert(manager.remove_service("Http"));
 other_owner(manager.task_scheduler_);manager.task_scheduler_->stop();
}
void completed_tail(){
 ServiceManager manager;manager.task_scheduler_=std::make_shared<lib_utils::TaskScheduler>();
 lib_utils::TaskScheduler::StartConfig cfg;cfg.worker_configs.resize(2);cfg.worker_poll_interval_ms=1;assert(manager.task_scheduler_->start(cfg));
 auto h=std::make_shared<Http>();h->attributes.own=false;h->attributes.task_scheduler_config.reset();h->impl_->is_initialized=false;
 hal::next=std::make_shared<Control>();assert(manager.add_service(h));auto binding=manager.bind("Http");assert(binding);
 std::promise<void>entered,release;auto released=release.get_future().share();
 before_finish_cleanup=[&]{entered.set_value();released.wait();};
 auto p=std::make_shared<std::promise<HttpResponse>>();auto response=p->get_future();assert(h->submit_request({},p));
 assert(entered.get_future().wait_for(3s)==std::future_status::ready&&response.wait_for(0s)==std::future_status::ready);
 auto stopped=std::async(std::launch::async,[&]{binding.release();});
 assert((stopped.wait_for(50ms)==std::future_status::timeout)&&"completion must include terminal cleanup tail");
 release.set_value();assert(stopped.wait_for(3s)==std::future_status::ready);stopped.get();before_finish_cleanup={};
 assert(h->contexts_.empty()&&h->running_request_count_==0);assert(manager.remove_service("Http"));other_owner(manager.task_scheduler_);manager.task_scheduler_->stop();
}
int main(){
 completed_tail();
 for(int mode:{0,1})for(int workers:{1,2})for(bool subscribers:{false,true})dispatch_boundary_case(mode,workers,subscribers);
 for(int workers:{1,2})for(bool subscribers:{false,true})abandoned_before_gate(workers,subscribers);
 callback_exception_tail();callback_exception_before_execute();
 for(bool own:{false,true})for(int workers:{1,2})for(bool subscribers:{false,true}){
  completion_cleanup_case(own,workers,subscribers,2);
  if(workers==2)completion_cleanup_case(own,workers,subscribers,3);
 }
 completion_record_reclamation();admission_stop_boundary(false);admission_stop_boundary(true);
 for(int stage:{1,2})for(int workers:{1,2})for(bool subscribers:{false,true})for(bool remove:{false,true})shared_active(stage,workers,subscribers,remove);
 std::cout<<"real Manager shared active open/read/1-2workers/subscriber/unbind/remove/readd/restart PASS\n";
}
"""



DISPATCH_CASES = r"""
void dispatch_ready(const std::shared_future<void>&f){assert(f.wait_for(3s)==std::future_status::ready);}
void dispatch_other(const std::shared_ptr<lib_utils::TaskScheduler>&s){std::promise<void>done;assert(s->post([&]{done.set_value();},nullptr,"OtherOwner"));assert(done.get_future().wait_for(3s)==std::future_status::ready);}
void dispatch_boundary_case(int mode,int workers,bool subscribers){
 ServiceManager manager;manager.task_scheduler_=std::make_shared<lib_utils::TaskScheduler>();lib_utils::TaskScheduler::StartConfig cfg;cfg.worker_configs.resize(workers);cfg.worker_poll_interval_ms=1;assert(manager.task_scheduler_->start(cfg));
 auto h=std::make_shared<Http>();h->attributes.own=false;h->attributes.task_scheduler_config.reset();h->impl_->is_initialized=false;hal::next=std::make_shared<Control>();assert(manager.add_service(h));h->impl_->event_registry->signal->slots=subscribers?1:0;auto binding=manager.bind("Http");assert(binding);
 std::promise<void>claimed_p,running_p,snapshot_p,release_claim_p,release_running_p;
 auto claimed=claimed_p.get_future().share(),running=running_p.get_future().share(),snapshot=snapshot_p.get_future().share(),release_claim=release_claim_p.get_future().share(),release_running=release_running_p.get_future().share();
 after_dispatch_claim=[&]{claimed_p.set_value();release_claim.wait();};
 if(mode==1)after_running_transition=[&]{running_p.set_value();release_running.wait();};else after_running_transition={};
 auto p=std::make_shared<std::promise<HttpResponse>>();auto response=p->get_future();auto ctx=h->submit_request({},p);assert(ctx);dispatch_ready(claimed);
 // The actual callback is already out of the scheduler and has not yet
 // entered execute_request. HTTP state is still Queued in both versions.
 after_cancel_snapshot=[&]{snapshot_p.set_value();if(mode==1){release_claim_p.set_value();dispatch_ready(running);}};
 auto stop=std::async(std::launch::async,[&]{binding.release();});dispatch_ready(snapshot);
 if(mode==1){dispatch_ready(running);assert((response.wait_for(0s)==std::future_status::timeout)&&"running request cannot finish from stale queued snapshot");}
 else {assert(response.wait_for(3s)==std::future_status::ready);}
 assert((stop.wait_for(50ms)==std::future_status::timeout)&&"dispatched callback tail must drain before stop returns");
 if(workers==2&&!subscribers)dispatch_other(manager.task_scheduler_);
 if(mode==0)release_claim_p.set_value();else release_running_p.set_value();
 assert(stop.wait_for(3s)==std::future_status::ready);stop.get();
 assert(response.wait_for(0s)==std::future_status::ready&&response.get().error==ErrorCode::Canceled);
 assert((h->started==(mode==1?1:0)&&h->finished==1&&h->running_request_count_==0)&&"canceled queued callback must not restart");
 assert(h->terminals[(*ctx)->request_id]==1&&h->statistics_.canceled_count==1);
 after_cancel_snapshot={};after_dispatch_claim={};after_running_transition={};
 assert(manager.remove_service("Http"));dispatch_other(manager.task_scheduler_);manager.task_scheduler_->stop();
}
void abandoned_before_gate(int workers,bool subscribers){
 ServiceManager manager;manager.task_scheduler_=std::make_shared<lib_utils::TaskScheduler>();lib_utils::TaskScheduler::StartConfig cfg;cfg.worker_configs.resize(workers);cfg.worker_poll_interval_ms=1;assert(manager.task_scheduler_->start(cfg));
 auto h=std::make_shared<Http>();h->attributes.own=false;h->attributes.task_scheduler_config.reset();h->impl_->is_initialized=false;hal::next=std::make_shared<Control>();assert(manager.add_service(h));h->impl_->event_registry->signal->slots=subscribers?1:0;auto binding=manager.bind("Http");assert(binding);
 std::promise<void>dequeued_p,release_p;auto dequeued=dequeued_p.get_future().share(),released=release_p.get_future().share();std::atomic<int>owner_entries=0;std::atomic<bool>owner_retired=false;
 before_dispatch_gate=[&]{dequeued_p.set_value();released.wait();};after_dispatch_claim=[&]{assert((!owner_retired)&&"abandoned callback must never reenter owner");++owner_entries;};
 auto p=std::make_shared<std::promise<HttpResponse>>();auto response=p->get_future();auto ctx=h->submit_request({},p);assert(ctx);dispatch_ready(dequeued);
 // The callback is out of the scheduler but still before its context-only gate.
 binding.release();assert(response.wait_for(0s)==std::future_status::ready&&response.get().error==ErrorCode::Canceled);
 assert(h->started==0&&h->finished==1&&h->running_request_count_==0);assert(manager.remove_service("Http"));
 std::weak_ptr<Http>owner=h;owner_retired=true;h.reset();assert(owner.expired());
 release_p.set_value();manager.task_scheduler_->stop();
 assert((owner_entries==0)&&"abandoned callback must never reenter owner");
 before_dispatch_gate={};after_dispatch_claim={};
}
void callback_exception_tail(){
 ServiceManager manager;manager.task_scheduler_=std::make_shared<lib_utils::TaskScheduler>();lib_utils::TaskScheduler::StartConfig cfg;cfg.worker_configs.resize(2);assert(manager.task_scheduler_->start(cfg));
 auto h=std::make_shared<Http>();h->attributes.own=false;h->attributes.task_scheduler_config.reset();h->impl_->is_initialized=false;hal::next=std::make_shared<Control>();assert(manager.add_service(h));auto binding=manager.bind("Http");assert(binding);
 // A throw at the cleanup boundary occurs after response delivery. The posted
 // callback's error fallback must not publish/decrement a second terminal.
 before_finish_cleanup=[] {throw std::runtime_error("cleanup boundary exception");};
 auto p=std::make_shared<std::promise<HttpResponse>>();auto response=p->get_future();auto ctx=h->submit_request({},p);assert(ctx);assert(response.wait_for(3s)==std::future_status::ready);
 binding.release();before_finish_cleanup={};
 assert((h->finished==1&&h->running_request_count_==0&&h->statistics_.completed_count==1)&&"callback exception requires one terminal");
 assert(manager.remove_service("Http"));manager.task_scheduler_->stop();
}

void completion_cleanup_case(bool own,int workers,bool subscribers,int count){
 ServiceManager manager;manager.task_scheduler_=std::make_shared<lib_utils::TaskScheduler>();lib_utils::TaskScheduler::StartConfig cfg;cfg.worker_configs.resize(workers);cfg.worker_poll_interval_ms=1;assert(manager.task_scheduler_->start(cfg));
 auto h=std::make_shared<Http>();h->attributes.own=own;if(own)h->attributes.task_scheduler_config=cfg;else h->attributes.task_scheduler_config.reset();h->impl_->is_initialized=false;hal::next=std::make_shared<Control>();assert(manager.add_service(h));h->impl_->event_registry->signal->slots=subscribers?1:0;auto binding=manager.bind("Http");assert(binding);auto scheduler=h->impl_->task_scheduler;assert(scheduler->get_worker_count()==size_t(workers));
 std::promise<void>entered_p,release_p;auto entered=entered_p.get_future().share(),released=release_p.get_future().share();std::atomic<int>cleanups=0;std::atomic<bool>first_released=false;
 before_finish_cleanup=[&]{if(cleanups.fetch_add(1)==0){entered_p.set_value();released.wait();}};
 after_owner_drain=[&]{assert((first_released)&&"result cleanup must not hide an unfinished callback from owner drain");};
 auto p1=std::make_shared<std::promise<HttpResponse>>();auto response1=p1->get_future();auto c1=h->submit_request({},p1);assert(c1);dispatch_ready(entered);assert(response1.wait_for(0s)==std::future_status::ready&&response1.get().error==ErrorCode::Ok);
 std::vector<std::future<HttpResponse>>responses;
 for(int i=1;i<count;++i){auto p=std::make_shared<std::promise<HttpResponse>>();responses.push_back(p->get_future());assert(h->submit_request({},p));if(workers==2){assert(responses.back().wait_for(3s)==std::future_status::ready);dispatch_other(scheduler);}}
 if(workers==2){std::lock_guard lock(h->contexts_mutex_);assert(h->contexts_.empty());assert(h->request_completions_.size()==2);}
 auto stopped=std::async(std::launch::async,[&]{binding.release();});
 assert((stopped.wait_for(50ms)==std::future_status::timeout)&&"result cleanup must not hide an unfinished callback from owner drain");
 first_released=true;release_p.set_value();assert(stopped.wait_for(3s)==std::future_status::ready);stopped.get();
 for(auto &response:responses){assert(response.wait_for(0s)==std::future_status::ready);assert(response.get().error==(workers==1?ErrorCode::Canceled:ErrorCode::Ok));}
 assert(h->finished==count&&h->running_request_count_==0&&h->request_completions_.empty());assert((*c1)->completion_future.wait_for(0s)==std::future_status::ready);
 before_finish_cleanup={};after_owner_drain={};assert(!h->submit_request({}));h->stop();assert(manager.remove_service("Http"));
 // Re-add this actual owner through real Manager/Base initialization, then stop again.
 hal::next=std::make_shared<Control>();assert(manager.add_service(h));auto again=manager.bind("Http");assert(again);auto p=std::make_shared<std::promise<HttpResponse>>();auto response=p->get_future();assert(h->submit_request({},p));assert(response.wait_for(3s)==std::future_status::ready);again.release();assert(h->request_completions_.empty());assert(manager.remove_service("Http"));
 dispatch_other(manager.task_scheduler_);manager.task_scheduler_->stop();
}
void completion_record_reclamation(){
 ServiceManager manager;manager.task_scheduler_=std::make_shared<lib_utils::TaskScheduler>();lib_utils::TaskScheduler::StartConfig cfg;cfg.worker_configs.resize(1);assert(manager.task_scheduler_->start(cfg));
 auto h=std::make_shared<Http>();h->attributes.own=false;h->attributes.task_scheduler_config.reset();h->impl_->is_initialized=false;hal::next=std::make_shared<Control>();assert(manager.add_service(h));auto binding=manager.bind("Http");assert(binding);
 for(int i=0;i<12;++i){std::weak_ptr<Http::RequestContext>weak;{auto p=std::make_shared<std::promise<HttpResponse>>();auto response=p->get_future();auto c=h->submit_request({},p);assert(c);weak=*c;assert(response.wait_for(3s)==std::future_status::ready);assert((*c)->completion_future.wait_for(3s)==std::future_status::ready);}dispatch_other(manager.task_scheduler_);assert(weak.expired());std::lock_guard lock(h->contexts_mutex_);assert(h->contexts_.empty());assert(h->request_completions_.size()==1);}
 binding.release();assert(h->request_completions_.empty());assert(manager.remove_service("Http"));manager.task_scheduler_->stop();
}
void admission_stop_boundary(bool registered){
 ServiceManager manager;manager.task_scheduler_=std::make_shared<lib_utils::TaskScheduler>();lib_utils::TaskScheduler::StartConfig cfg;cfg.worker_configs.resize(2);assert(manager.task_scheduler_->start(cfg));
 auto h=std::make_shared<Http>();h->attributes.own=false;h->attributes.task_scheduler_config.reset();h->impl_->is_initialized=false;hal::next=std::make_shared<Control>();assert(manager.add_service(h));auto binding=manager.bind("Http");assert(binding);
 std::promise<void>entered_p,release_p,snapshot_p;auto entered=entered_p.get_future().share(),released=release_p.get_future().share(),snapshot=snapshot_p.get_future().share();
 auto pause=[&]{entered_p.set_value();released.wait();};if(registered)after_request_registration=pause;else before_request_admission=pause;
 after_stop_snapshot=[&]{snapshot_p.set_value();};auto p=std::make_shared<std::promise<HttpResponse>>();auto response=p->get_future();auto submitted=std::async(std::launch::async,[&]{return h->submit_request({},p);});dispatch_ready(entered);
 auto stopped=std::async(std::launch::async,[&]{binding.release();});
 if(registered){assert(snapshot.wait_for(50ms)==std::future_status::timeout);release_p.set_value();auto c=submitted.get();assert(c);assert(stopped.wait_for(3s)==std::future_status::ready);stopped.get();assert(response.wait_for(0s)==std::future_status::ready);}
 else {assert(stopped.wait_for(3s)==std::future_status::ready);stopped.get();release_p.set_value();assert(!submitted.get());assert(h->statistics_.submitted_count==0);}
 assert(h->request_completions_.empty()&&h->running_request_count_==0);after_request_registration={};before_request_admission={};after_stop_snapshot={};assert(manager.remove_service("Http"));manager.task_scheduler_->stop();
}
void callback_exception_before_execute(){
 ServiceManager manager;manager.task_scheduler_=std::make_shared<lib_utils::TaskScheduler>();lib_utils::TaskScheduler::StartConfig cfg;cfg.worker_configs.resize(1);assert(manager.task_scheduler_->start(cfg));
 auto h=std::make_shared<Http>();h->attributes.own=false;h->attributes.task_scheduler_config.reset();h->impl_->is_initialized=false;hal::next=std::make_shared<Control>();assert(manager.add_service(h));auto binding=manager.bind("Http");assert(binding);
 after_dispatch_claim=[] {throw std::runtime_error("before execute exception");};
 auto p=std::make_shared<std::promise<HttpResponse>>();auto response=p->get_future();assert(h->submit_request({},p));assert(response.wait_for(3s)==std::future_status::ready&&response.get().error==ErrorCode::RequestFailed);
 binding.release();after_dispatch_claim={};assert(h->finished==1&&h->running_request_count_==0&&h->statistics_.failed_count==1);assert(manager.remove_service("Http"));manager.task_scheduler_->stop();
}
"""


EVENT_MAIN = r"""
struct StartFailureHttp:Http{bool fail_start=false;bool on_start()override{return !fail_start&&Http::on_start();}};
void event_run_lifetime(int workers,bool dispatch,int retirement){
 ServiceManager manager;manager.task_scheduler_=std::make_shared<lib_utils::TaskScheduler>();
 auto scheduler=manager.task_scheduler_;lib_utils::TaskScheduler::StartConfig cfg;cfg.worker_configs.resize(workers);assert(scheduler->start(cfg));
 auto h=std::make_shared<StartFailureHttp>();h->attributes.own=false;h->attributes.task_scheduler_config.reset();h->impl_->is_initialized=false;
 hal::next=std::make_shared<Control>();assert(manager.add_service(h));auto binding=manager.bind("Http");assert(binding);
 auto signal=h->impl_->event_registry->signal;signal->slots=1;auto group=h->get_event_task_group();
 std::promise<void>entered_p,release_p;auto entered=entered_p.get_future();auto release=release_p.get_future().share();std::atomic<bool>first=true;
 before_event_lock=[&]{if(first.exchange(false)){entered_p.set_value();release.wait();}};
 assert(h->publish_event("old_run",{},dispatch));assert(entered.wait_for(3s)==std::future_status::ready);
 // This callback is already dispatched, so cancel_group cannot remove it.
 binding.release();assert(scheduler->is_running());
 if(retirement==1){auto restarted=manager.bind("Http");assert(restarted);binding=std::move(restarted);}
 if(retirement==2){assert(manager.remove_service("Http"));h.reset();}
 if(retirement==3){assert(manager.remove_service("Http"));assert(!h->is_initialized());assert(manager.add_service(h));auto restarted=manager.bind("Http");assert(restarted);binding=std::move(restarted);h->impl_->event_registry->signal->slots=1;}
 if(retirement==4){h->fail_start=true;assert(!h->start());assert(!h->is_running());}
 release_p.set_value();std::promise<void>fence;assert(scheduler->post([&]{fence.set_value();},nullptr,group));assert(fence.get_future().wait_for(3s)==std::future_status::ready);
 assert((signal->delivered==0)&&"retired run must not emit after stop/restart/destruction");before_event_lock={};
 if(h){
  if(retirement==1||retirement==3){auto current_signal=h->impl_->event_registry->signal;assert(h->publish_event("new_run",{}));std::promise<void>new_fence;assert(scheduler->post([&]{new_fence.set_value();},nullptr,group));assert(new_fence.get_future().wait_for(3s)==std::future_status::ready);assert(current_signal->delivered==1);if(retirement==3)assert(signal->delivered==0);binding.release();}
  // Non-scheduler schemas keep their original synchronous stopped behavior.
  signal=h->impl_->event_registry->signal;h->impl_->event_registry->schema.require_scheduler=false;int delivered=signal->delivered;assert(h->publish_event("sync_stopped",{}));assert(signal->delivered==delivered+1);
  assert(manager.remove_service("Http"));h.reset();
 }
 std::promise<void>other;assert(scheduler->post([&]{other.set_value();},nullptr,"OtherOwner"));assert(other.get_future().wait_for(3s)==std::future_status::ready);
 std::weak_ptr<lib_utils::TaskScheduler>weak=scheduler;scheduler->stop();scheduler.reset();manager.task_scheduler_.reset();assert((weak.expired())&&"event state must not retain its scheduler");
}
int main(){for(int workers:{1,2})for(bool dispatch:{false,true})for(int retirement:{0,1,2,3,4})event_run_lifetime(workers,dispatch,retirement);}
"""


def compile_harness(folder, utils, boost, text, name='lifecycle', main=MAIN):
    cpp, binary = folder / (name + '.cpp'), folder / name
    prelude = PRELUDE
    # Historical upstream has the original two-argument private finish method.
    if 'HttpResponse response, bool queued_only)' not in text:
        prelude = prelude.replace('void finish_context(std::shared_ptr<RequestContext>,HttpResponse,bool queued_only=false);',
                                  'void finish_context(std::shared_ptr<RequestContext>,HttpResponse);')
    cpp.write_text(prelude + MANAGER_PORTS + text + DISPATCH_CASES + main)
    b = boost / 'src'
    command = [os.environ.get('CXX', 'clang++'), '-std=c++23', '-pthread',
               '-DBOOST_NO_USER_CONFIG',
               # Use pinned Boost's native pthread once backend. Its default
               # atomic backend conflicts with EspBoost's std::atomic aliases.
               '-DBOOST_THREAD_DONT_USE_ATOMIC',
               '-I' + str(utils / 'include'), '-I' + str(utils / 'src'), '-I' + str(b), str(cpp)]
    command += [str(utils / 'src' / source) for source in
                ('task_scheduler.cpp', 'task_scheduler_facade.cpp', 'thread_config.cpp', 'log.cpp')]
    command += [str(b / 'boost' / source) for source in
                ('thread/src/pthread/thread.cpp', 'thread/src/pthread/once.cpp', 'thread/src/future.cpp', 'chrono/src/chrono.cpp')]
    subprocess.run(command + ['-o', str(binary)], check=True, timeout=120)
    return binary


class HttpLifecycleTest(unittest.TestCase):
    def test_dispatched_event_run_lifetime(self):
        with tempfile.TemporaryDirectory(prefix='espocket-event-lifetime-') as temporary:
            folder = Path(temporary)
            utils, boost, http, manager = sources(folder)
            actual = lifecycle_methods(http, manager) + manager_methods(manager)
            binary = compile_harness(folder, utils, boost, actual, 'event_lifetime', EVENT_MAIN)
            result = subprocess.run([str(binary)], text=True, capture_output=True, timeout=45)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            # Compile the real translation unit and real public header as well:
            # the thin runtime ports above cannot prove their declaration match.
            command = [os.environ.get('CXX', 'clang++'), '-std=c++23', '-pthread',
                       '-DBOOST_NO_USER_CONFIG', '-DBOOST_THREAD_DONT_USE_ATOMIC',
                       '-I' + str(utils / 'include'), '-I' + str(boost / 'src'),
                       '-I' + str(manager / 'include'), '-I' + str(manager / 'src'),
                       '-c', str(manager / 'src/service/base.cpp'), '-o', str(folder / 'base.o')]
            subprocess.run(command, check=True, timeout=120)

    def test_real_manager_shared_active_lifecycle(self):
        with tempfile.TemporaryDirectory(prefix='espocket-http-manager-') as temporary:
            folder = Path(temporary)
            utils, boost, http, manager = sources(folder)
            actual = lifecycle_methods(http, manager) + manager_methods(manager)
            binary = compile_harness(folder, utils, boost, actual, 'shared_manager', SHARED_MAIN)
            result = subprocess.run([str(binary)], text=True, capture_output=True, timeout=45)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            drain = """    for (const auto &completion : completions) {
        completion.wait();
    }"""
            completion = """        lib_utils::FunctionGuard completion_guard([context]() {
            context->completion_promise.set_value();
        });"""
            self.assertEqual(actual.count(drain), 1)
            self.assertEqual(actual.count(completion), 1)
            tracking = """        for (const auto &entry : request_completions_) {
            completions.push_back(entry.second);
        }"""
            self.assertEqual(actual.count(tracking), 1)
            stale_snapshot = actual.replace(tracking, """        for (const auto &entry : contexts_) {
            completions.push_back(entry.second->completion_future);
        }""")
            binary = compile_harness(folder, utils, boost, stale_snapshot, 'lose_completion_with_results',
                                     'int main(){completion_cleanup_case(false,2,false,3);}')
            result = subprocess.run([str(binary)], text=True, capture_output=True, timeout=45)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('result cleanup must not hide an unfinished callback from owner drain', result.stderr)
            print(f'lose_completion_with_results: rejected (exit {result.returncode})\n{result.stderr}')
            for name, variant, expected in (
                ('no_owner_drain', actual.replace(drain, ''), 'completion must include terminal cleanup tail'),
                ('early_completion', actual.replace(completion, '    context->completion_promise.set_value();'),
                 'completion must include terminal cleanup tail'),
                ('stop_shared_scheduler', actual.replace(drain, '    scheduler_->stop();'),
                 'other owner task must still be accepted'),
            ):
                with self.subTest(counterexample=name):
                    binary = compile_harness(folder, utils, boost, variant, name, SHARED_MAIN)
                    result = subprocess.run([str(binary)], text=True, capture_output=True, timeout=45)
                    self.assertNotEqual(result.returncode, 0, name)
                    self.assertIn(expected, result.stderr, result.stdout + result.stderr)
                    print(f'{name}: rejected (exit {result.returncode})\n{result.stderr}')

    def test_real_scheduler_drains_active_http_before_deinit_and_restart(self):
        with tempfile.TemporaryDirectory(prefix='espocket-http-lifecycle-') as temporary:
            folder = Path(temporary)
            utils, boost, http, manager = sources(folder)
            actual = lifecycle_methods(http, manager) + manager_methods(manager)
            binary = compile_harness(folder, utils, boost, actual)
            result = subprocess.run([str(binary)], text=True, capture_output=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

            # Semantic counterexamples must be detected by the same real scheduler
            # and observable terminal/promise outcomes, not source-text assertions.
            original = lifecycle_methods(
                ROOT / 'firmware/managed_components/espressif__brookesia_service_http', manager) + manager_methods(manager)
            variants = [('upstream', original, 'queued request requires terminal before worker dispatch')]
            queued = """        if (queued) {
            // Scheduler stop may discard this callback without ever dispatching it.
            HttpResponse response;
            response.request_id = context->request_id;
            response.error = ErrorCode::Canceled;
            finish_context(context, std::move(response), true);
        }"""
            dispatch = """        if (context->state != RequestState::Queued) {
            return;
        }"""
            terminal = """        if (context->state == RequestState::Completed || context->state == RequestState::Failed ||
                context->state == RequestState::Canceled) {
            return;
        }"""
            for name, removed, message in (
                ('drop_queued_terminal', queued, 'queued request requires terminal before worker dispatch'),
                ('restart_canceled_callback', dispatch, 'canceled queued callback must not restart'),
                ('double_terminal', terminal, 'callback exception requires one terminal'),
            ):
                self.assertEqual(actual.count(removed), 1, name)
                variants.append((name, actual.replace(removed, ''), message))
            for name, variant, message in variants:
                with self.subTest(counterexample=name):
                    main = MAIN.replace('admission_failures();publication_failure();', 'admission_failures();')
                    if name == 'restart_canceled_callback':
                        main = main.replace(' cancel_completion_race();', ' dispatch_boundary_case(0,2,false); cancel_completion_race();')
                    if name == 'double_terminal':
                        main = main.replace(' cancel_completion_race();', ' callback_exception_tail(); cancel_completion_race();')
                    binary = compile_harness(folder, utils, boost, variant, name, main)
                    result = subprocess.run([str(binary)], text=True, capture_output=True, timeout=30)
                    self.assertNotEqual(result.returncode, 0, name)
                    self.assertIn(message, result.stderr, result.stdout + result.stderr)
                    print(f'{name}: rejected (exit {result.returncode})\n{result.stderr}')


if __name__ == '__main__':
    unittest.main()
