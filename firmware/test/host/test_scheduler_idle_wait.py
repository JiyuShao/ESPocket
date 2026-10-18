"""Use actual Asio with the production dispatch block: bounded idle expiry, post, timer and stop."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/firmware'))
from prepare_patched_component import prepare
from build_patched_firmware import PERFORMANCE_OPTIONS


class SchedulerIdleWaitTest(unittest.TestCase):
    def test_bounded_idle_wait_and_work_timer_and_stop_wake_it(self):
        component = 'espressif__brookesia_lib_utils'
        with tempfile.TemporaryDirectory(prefix='espocket-idle-wait-') as temporary:
            directory = Path(temporary)
            patched = prepare(ROOT / 'firmware/managed_components' / component,
                              ROOT / 'firmware/patches' / component / '0.8.2/manifest.json', directory / 'utils')
            text = (patched / 'src/task_scheduler.cpp').read_text()
            start = text.index('size_t executed = io_context_->')
            block = text[start:text.index('} catch (const boost::thread_interrupted', start)]
            code = r'''
#include <boost/asio/io_context.hpp>
#include <boost/asio/executor_work_guard.hpp>
#include <boost/asio/post.hpp>
#include <boost/asio/steady_timer.hpp>
#include <atomic>
#include <cassert>
#include <chrono>
#include <future>
#include <thread>
namespace boost { namespace chrono {using milliseconds=std::chrono::milliseconds;}
namespace this_thread {void sleep_for(std::chrono::milliseconds d){std::this_thread::sleep_for(d);}}}
int main(){
    boost::asio::io_context context;
    auto guard=boost::asio::make_work_guard(context);
    auto* io_context_=&context;
    std::atomic_int waits=0,completed=0;
    std::promise<void> posted,due;
    const int poll_interval_ms=PRODUCT_WAIT_MS;
    std::thread worker([&]{while(!context.stopped()){
        ++waits;
''' + block + r'''
        ++completed;
    }});
    while(!waits.load())std::this_thread::yield();
    std::this_thread::sleep_for(std::chrono::milliseconds(30));
    assert(waits<=5 && completed<=4); // Bound idle wakeups, preserving timeout fallback.
    boost::asio::post(context,[&]{posted.set_value();});
    assert(posted.get_future().wait_for(std::chrono::seconds(1))==std::future_status::ready);
    boost::asio::steady_timer timer(context,std::chrono::milliseconds(10));
    timer.async_wait([&](auto error){assert(!error);due.set_value();});
    assert(due.get_future().wait_for(std::chrono::seconds(1))==std::future_status::ready);
    std::this_thread::sleep_for(std::chrono::milliseconds(30));
    boost::asio::steady_timer cancelled(context,std::chrono::hours(1));
    std::promise<void> cancellation;
    cancelled.async_wait([&](auto error){assert(error==boost::asio::error::operation_aborted);cancellation.set_value();});
    cancelled.cancel();
    assert(cancellation.get_future().wait_for(std::chrono::seconds(1))==std::future_status::ready);
    context.stop();worker.join(); // Stop wakes the blocked worker despite a live work guard.
}
'''
            cpp = directory / 'test.cpp'
            binary = directory / 'test'
            cpp.write_text(code.replace('PRODUCT_WAIT_MS', str(PERFORMANCE_OPTIONS['CONFIG_BROOKESIA_SYSTEM_CORE_WORKER_POLL_INTERVAL_MS'])))
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', '-pthread',
                            '-DBOOST_NO_USER_CONFIG', '-DBOOST_ASIO_DISABLE_KQUEUE', '-DBOOST_ASIO_DISABLE_EPOLL',
                            '-I', str(ROOT / 'firmware/managed_components/espressif__esp-boost/src'),
                            str(cpp), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=5)


if __name__ == '__main__':
    unittest.main()
