"""Run real HTTP/ServiceBase lifecycle methods on the pinned native scheduler.

TaskScheduler, its facade, Boost.Asio and Boost.Thread pthread implementation are
compiled intact. HAL transactions, signal delivery and the HTTP state machine
are boundary ports; no substitute scheduler or reset-that-joins is involved.
Private-worker active teardown and both scheduler modes' queued cancellation
are covered. Shared-worker active teardown is not a production configuration
here and is not claimed: ServiceBase does not join an external scheduler.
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
        'bool Http::on_start()', 'void Http::on_stop()', 'void Http::on_deinit()',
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
    base = (manager / 'src/service/base.cpp').read_text()
    result += ''.join(method(base, signature) for signature in (
        'bool ServiceBase::start_internal()', 'void ServiceBase::stop()',
        'void ServiceBase::Impl::stop_internal(', 'void ServiceBase::deinit()',
        'void ServiceBase::Impl::deinit_internal_locked(',
    ))
    return result


PRELUDE = r'''
#include "brookesia/lib_utils/task_scheduler.hpp"
#include "brookesia/lib_utils/function_guard.hpp"
#include "brookesia/lib_utils/check.hpp"
#include "brookesia/lib_utils/log.hpp"
#include <boost/thread/shared_mutex.hpp>
#include <atomic>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <expected>
#include <future>
#include <functional>
#include <iostream>
#include <map>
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
#define BROOKESIA_SERVICE_HTTP_BUFFER_SIZE 64
#define BROOKESIA_SERVICE_HTTP_MAX_MEMORY_BODY_SIZE 64
std::function<void()> after_cancel_snapshot;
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
 bool running=false;
 bool start(std::shared_ptr<lib_utils::TaskScheduler>,const std::string&){running=true;return true;}
 void stop(){running=false;}
};
struct Binding {void release(){}};
struct ServiceBase {
 struct Attributes {std::string name="Http";bool own=true;bool has_scheduler()const{return own;}
  lib_utils::TaskScheduler::StartConfig get_scheduler_config()const{
   lib_utils::TaskScheduler::StartConfig c;c.worker_poll_interval_ms=1;c.worker_configs.resize(2);return c;}}
 attributes;
 struct Impl {
  Attributes &attributes;explicit Impl(Attributes&a):attributes(a){}
  std::atomic<bool> is_running=false,is_initialized=true;
  boost::shared_mutex state_mutex;boost::mutex resources_mutex;
  std::shared_ptr<lib_utils::TaskScheduler>task_scheduler;
  std::shared_ptr<int>function_registry=std::make_shared<int>(1),event_registry=std::make_shared<int>(1);
  void stop_internal(ServiceBase&,boost::unique_lock<boost::shared_mutex>*);
  void deinit_internal_locked(ServiceBase&,boost::unique_lock<boost::shared_mutex>*);
 };
 std::unique_ptr<Impl>impl_=std::make_unique<Impl>(attributes);
 virtual ~ServiceBase()=default;
 virtual bool on_start()=0;virtual void on_stop()=0;virtual void on_deinit()=0;
 bool is_running()const{return impl_->is_running;}bool is_initialized()const{return impl_->is_initialized;}
 const Attributes&get_attributes()const{return attributes;}
 auto get_task_scheduler(){return impl_->task_scheduler;}
 std::string get_call_task_group()const{return "Http_call";}std::string get_event_task_group()const{return "Http_event";}
 std::string get_request_task_group()const{return "Http_request";}
 bool start_internal();void stop();void deinit();void stop_internal(){impl_->stop_internal(*this,nullptr);}
};
struct Http:ServiceBase {
 using ErrorCode=::ErrorCode;using HttpResponse=::HttpResponse;using HttpRequest=::HttpRequest;using HttpTransaction=Transaction;
 enum class RequestState {Queued,Running,Completed,Canceled,Failed};
 enum class GeneralState {Idle,Started,TimeSyncing,Stopping,Stopped};
 struct RequestContext {
  uint64_t request_id=0;HttpRequest request;HttpResponse response;RequestState state=RequestState::Queued;
  std::atomic<uint32_t>downloaded=0,total=0;lib_utils::TaskSchedulerTaskId task_id=0;
  std::mutex transaction_mutex;std::shared_ptr<Transaction>transaction;std::atomic<bool>cancel_requested=false;
  std::shared_ptr<std::promise<HttpResponse>>response_promise;bool retain_after_finish=true;
 };
 struct Statistics {unsigned submitted_count=0,completed_count=0,canceled_count=0,failed_count=0;}statistics_;
 std::shared_ptr<lib_utils::TaskScheduler>scheduler_;PortHandle<HttpPort>http_iface_;Binding sntp_binding_;
 std::unique_ptr<StateMachine>state_machine_=std::make_unique<StateMachine>();
 GeneralState general_state_=GeneralState::Idle;std::mutex contexts_mutex_,pending_progress_mutex_;
 std::optional<int>pending_progress_;lib_utils::TaskSchedulerTaskId progress_emitter_task_id_=0;
 std::map<uint64_t,std::shared_ptr<RequestContext>>contexts_;unsigned running_request_count_=0;
 std::atomic<uint64_t>next_request_id_=1;std::atomic<int>started=0,finished=0;
 std::map<uint64_t,int>terminals;
 bool on_start()override;void on_stop()override;void on_deinit()override;
 std::string get_state_task_group(){return get_call_task_group();}
 bool start_time_sync_if_available(bool&started){started=false;return true;}
 void set_general_state(GeneralState s){general_state_=s;}void emit_pending_progress(){}
 bool validate_request(HttpRequest&,std::string&){return true;}
 void publish_request_started(const RequestContext&){++started;}
 void publish_request_finished(const RequestContext&c){std::lock_guard lock(contexts_mutex_);++terminals[c.request_id];++finished;}
 void publish_request_progress(const RequestContext&){}
 std::expected<std::shared_ptr<RequestContext>,std::string>submit_request(HttpRequest,std::shared_ptr<std::promise<HttpResponse>> = nullptr);
 void execute_request(std::shared_ptr<RequestContext>);HttpResponse perform_request(std::shared_ptr<RequestContext>);
 ErrorCode perform_once(std::shared_ptr<RequestContext>,HttpResponse&);
 ErrorCode perform_file_response_body_with_safe_stack(std::shared_ptr<RequestContext>,HttpResponse&,std::shared_ptr<Transaction>){assert(false);return ErrorCode::RequestFailed;}
 void finish_context(std::shared_ptr<RequestContext>,HttpResponse);void cleanup_finished_requests();
 void set_context_state(std::shared_ptr<RequestContext>,RequestState);
 void set_context_transaction(RequestContext&,std::shared_ptr<Transaction>);void clear_context_transaction(RequestContext&);
 void cancel_all_requests();void close_context_transaction(RequestContext&);
};
bool should_retry_status(const HttpRequest&,int s){return s==503;}
size_t get_effective_limit(size_t value,size_t fallback){return value?value:fallback;}
'''

MAIN = r'''
void start(Http&h,const std::shared_ptr<Control>&c){
 hal::next=c;h.state_machine_=std::make_unique<StateMachine>();h.impl_->is_initialized=true;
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
 std::promise<void> entered1,entered2,release;
 auto released=release.get_future().share();
 assert(h.scheduler_->post([&]{entered1.set_value();released.wait();}));
 assert(h.scheduler_->post([&]{entered2.set_value();released.wait();}));
 assert(entered1.get_future().wait_for(3s)==std::future_status::ready);
 assert(entered2.get_future().wait_for(3s)==std::future_status::ready);
 auto p=std::make_shared<std::promise<HttpResponse>>();auto future=p->get_future();
 auto ctx=h.submit_request({},p);assert(ctx);
 after_cancel_snapshot=[&]{
  release.set_value();
  assert(future.wait_for(3s)==std::future_status::ready);
 };
 h.cancel_all_requests();after_cancel_snapshot={};
 h.stop();
 assert(future.get().error==ErrorCode::Canceled);
 assert((h.started==1&&h.finished==1&&h.terminals[(*ctx)->request_id]==1) && "cancel completion race requires one terminal");
 assert(h.running_request_count_==0&&h.statistics_.canceled_count==1&&c->open_calls==0);
 h.deinit();assert(h.contexts_.empty());
}
int main(){
 cancel_completion_race();
 for(int stage:{1,2})for(bool deinit:{false,true})active_case(stage,deinit);
 for(bool deinit:{false,true})for(bool shared:{false,true})for(bool retained:{false,true})queued_case(deinit,shared,retained);
 for(bool retained:{false,true})completed_case(retained);
 std::cout<<"active/queued/retained terminal/repeated stop/deinit/restart PASS\n";
}
'''


def compile_harness(folder, utils, boost, text, name='lifecycle'):
    cpp, binary = folder / (name + '.cpp'), folder / name
    cpp.write_text(PRELUDE + text + MAIN)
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
    def test_real_scheduler_drains_active_http_before_deinit_and_restart(self):
        with tempfile.TemporaryDirectory(prefix='espocket-http-lifecycle-') as temporary:
            folder = Path(temporary)
            utils, boost, http, manager = sources(folder)
            actual = lifecycle_methods(http, manager)
            binary = compile_harness(folder, utils, boost, actual)
            result = subprocess.run([str(binary)], text=True, capture_output=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

            # Semantic counterexamples must be detected by the same real scheduler
            # and observable terminal/promise outcomes, not source-text assertions.
            original = lifecycle_methods(
                ROOT / 'firmware/managed_components/espressif__brookesia_service_http', manager)
            variants = [('upstream', original, 'queued request requires terminal before worker dispatch')]
            queued = """        if (queued) {
            // Scheduler stop may discard this callback without ever dispatching it.
            HttpResponse response;
            response.request_id = context->request_id;
            response.error = ErrorCode::Canceled;
            finish_context(context, std::move(response));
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
                ('double_terminal', terminal, 'cancel completion race requires one terminal'),
            ):
                self.assertEqual(actual.count(removed), 1, name)
                variants.append((name, actual.replace(removed, ''), message))
            for name, variant, message in variants:
                with self.subTest(counterexample=name):
                    binary = compile_harness(folder, utils, boost, variant, name)
                    result = subprocess.run([str(binary)], text=True, capture_output=True, timeout=30)
                    self.assertNotEqual(result.returncode, 0, name)
                    self.assertIn(message, result.stderr, result.stdout + result.stderr)
                    print(f'{name}: rejected (exit {result.returncode})\n{result.stderr}')


if __name__ == '__main__':
    unittest.main()
