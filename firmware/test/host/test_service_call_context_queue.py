"""Exercise queued call-context capture on the real pinned native scheduler.

The map-overload ServiceBase async body and CallContext implementation execute
unchanged with full scheduler/Boost translation units. Only ServiceBase lifetime
and registry observation are fixtures. This covers queued single-call capture,
outsider isolation and exception/handler/tail restoration, not Core authorization,
Storage/USB, batch/synchronous dispatch, ESP/FreeRTOS or device acceptance.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/firmware'))
from prepare_patched_component import prepare


def prepare_component(folder, name, version):
    return prepare(
        ROOT / 'firmware/managed_components' / name,
        ROOT / 'firmware/patches' / name / version / 'manifest.json',
        folder / name,
    )


def run_native(test, command, timeout):
    result = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    test.assertEqual(result.returncode, 0, result.stdout + result.stderr)
    return result


PRELUDE = r'''
#include "brookesia/lib_utils/task_scheduler.hpp"
#include "brookesia/lib_utils/check.hpp"
#include "brookesia/lib_utils/log.hpp"
#include "brookesia/service_manager/common.hpp"
#include <boost/thread/shared_mutex.hpp>
#include <boost/format.hpp>
#include <cassert>
#include <future>
#include <thread>
#include <functional>
#include <iostream>
using namespace std::chrono_literals;
namespace lib_utils=esp_brookesia::lib_utils;
#undef BROOKESIA_LOGD
#define BROOKESIA_LOGD(...) ((void)0)
namespace esp_brookesia::service {
using FunctionParameterMap=std::map<std::string,std::string>;
struct FunctionResult {bool success=true;std::string error_message;};
using FunctionResultHandler=std::function<void(FunctionResult)>;
// Observable registry boundary only: capture/dispatch/context/scope restoration
// and the entire native scheduler are the unchanged production code under test.
struct FunctionRegistry {
 struct Schema {bool require_scheduler=true;} schema;
 std::function<FunctionResult(const std::string&)> observer;
 Schema*get_schema(const std::string&){return &schema;}
 FunctionResult call(const std::string&name,FunctionParameterMap){return observer(name);}
};
struct ServiceBase {
 struct Attributes {std::string name="ContextProof";};
 struct Impl {Attributes attributes;boost::shared_mutex resources_mutex,state_mutex;
 std::shared_ptr<FunctionRegistry>function_registry=std::make_shared<FunctionRegistry>();
 std::shared_ptr<lib_utils::TaskScheduler>task_scheduler;};
 std::unique_ptr<Impl>impl_=std::make_unique<Impl>();
 bool is_initialized()const{return true;}bool is_running()const{return true;}
 std::string get_call_task_group()const{return "ContextProof_call";}
 bool call_function_async(const std::string&,FunctionParameterMap,FunctionResultHandler);
};
'''

MAIN = r'''
}
int main(){
 using namespace esp_brookesia::service;
 auto caller=std::this_thread::get_id();ServiceBase service;
 auto scheduler=std::make_shared<lib_utils::TaskScheduler>();service.impl_->task_scheduler=scheduler;
 lib_utils::TaskScheduler::StartConfig cfg;cfg.worker_configs.resize(1);cfg.worker_poll_interval_ms=1;assert(scheduler->start(cfg));
 std::promise<void> entered,release;auto released=release.get_future().share();
 assert(scheduler->post([&]{assert(std::this_thread::get_id()!=caller);assert(get_current_call_context().empty());entered.set_value();released.wait();},nullptr,"BlockWorker"));
 assert(entered.get_future().wait_for(3s)==std::future_status::ready);
 std::promise<void> owner_done,outsider_done,throw_done,probe_done;
 auto owner_result=owner_done.get_future();auto outsider_result=outsider_done.get_future();auto throw_result=throw_done.get_future();
 std::atomic<unsigned>observed=0;
 service.impl_->function_registry->observer=[&](const std::string&name){
  assert(std::this_thread::get_id()!=caller);++observed;
  auto value=get_current_call_context_value("core.package.write_owner");
  if(name=="owner"){assert(value&&*value=="captured-owner");assert(get_current_call_context_value("core.package.write_kind")=="mutation");}
  else if(name=="outsider"){assert(!value);assert(get_current_call_context_value("caller")=="outside");}
  else {assert(name=="throw");assert(value&&*value=="throws-owner");throw std::runtime_error("observed failure");}
  return FunctionResult{};
 };
 {ScopedCallContext outer({{"caller","outside"}});
  {ScopedCallContext owner({{"core.package.write_owner","captured-owner"},{"core.package.write_kind","mutation"}});
   assert(service.call_function_async("owner",{},[&](FunctionResult r){assert(r.success);assert(get_current_call_context().empty());owner_done.set_value();}));}
  assert(get_current_call_context_value("caller")=="outside");
  assert(service.call_function_async("outsider",{},[&](FunctionResult r){assert(r.success);assert(get_current_call_context().empty());outsider_done.set_value();}));
  {ScopedCallContext throwing({{"core.package.write_owner","throws-owner"}});
   assert(service.call_function_async("throw",{},[&](FunctionResult r){assert(!r.success);assert(r.error_message.find("observed failure")!=std::string::npos);assert(get_current_call_context().empty());throw_done.set_value();}));}
 }
 assert(get_current_call_context().empty());
 assert(owner_result.wait_for(20ms)==std::future_status::timeout&&observed==0); // genuine queued, not immediate
 release.set_value();
 assert(owner_result.wait_for(3s)==std::future_status::ready);assert(outsider_result.wait_for(3s)==std::future_status::ready);assert(throw_result.wait_for(3s)==std::future_status::ready);assert(observed==3);
 assert(scheduler->post([&]{assert(get_current_call_context().empty());assert(std::this_thread::get_id()!=caller);probe_done.set_value();},nullptr,"AfterCalls"));
 assert(probe_done.get_future().wait_for(3s)==std::future_status::ready);scheduler->stop();assert(!scheduler->is_running());
 std::cout<<"PASS actual native queue: capture survives caller scope; outsider isolated; exception/handler/tail restore; worker joined\n";
}
'''


class ServiceCallContextQueueTest(unittest.TestCase):
    def test_queued_context_capture_and_worker_restoration(self):
        with tempfile.TemporaryDirectory(prefix='espocket-call-context-') as temporary:
            folder = Path(temporary)
            utils = prepare_component(folder, 'espressif__brookesia_lib_utils', '0.8.2')
            boost = prepare_component(folder, 'espressif__esp-boost', '0.6.0')
            manager = prepare_component(folder, 'espressif__brookesia_service_manager', '0.8.2')
            source = (manager / 'src/service/base.cpp').read_text()
            start = source.index('bool ServiceBase::call_function_async(')
            # This first overload is map-based; preserve its complete production body.
            body = source[start:source.index('\n}', start) + 2]
            harness = folder / 'queued_context.cpp'
            harness.write_text(PRELUDE + body + MAIN)
            binary = folder / 'queued_context'
            boost_source = boost / 'src'
            command = [os.environ.get('CXX', 'clang++'), '-std=c++23', '-pthread',
                       '-DBOOST_NO_USER_CONFIG', '-DBOOST_THREAD_DONT_USE_ATOMIC',
                       '-I' + str(utils / 'include'), '-I' + str(utils / 'src'),
                       '-I' + str(boost_source), '-I' + str(manager / 'include'),
                       str(harness), str(manager / 'src/service/call_context.cpp')]
            command += [str(utils / 'src' / name) for name in (
                'task_scheduler.cpp', 'task_scheduler_facade.cpp', 'thread_config.cpp', 'log.cpp')]
            command += [str(boost_source / 'boost' / name) for name in (
                'thread/src/pthread/thread.cpp', 'thread/src/pthread/once.cpp',
                'thread/src/future.cpp', 'chrono/src/chrono.cpp')]
            command += ['-o', str(binary)]
            run_native(self, command, 120)
            result = run_native(self, [str(binary)], 10)
            self.assertIn('PASS actual native queue', result.stdout)


if __name__ == '__main__':
    unittest.main()
