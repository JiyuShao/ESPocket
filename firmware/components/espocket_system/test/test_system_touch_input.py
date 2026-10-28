"""Execute the production System touch admission and cancellation boundary."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[4]
SUPPORT = r'''
#include "espocket/touch_input_sequence.hpp"
#include <atomic>
#include <cassert>
#include <memory>
#include <thread>
inline uint64_t now = 100;
inline int64_t esp_timer_get_time() { return now * 1000; }
namespace espocket {
struct Mode { bool enabled() const { return true; } };
struct System {
    std::atomic_bool stopping_{false}, display_on_{true};
    std::atomic<uint64_t> test_touch_cancellation_epoch_{0};
    std::shared_ptr<std::atomic<uint64_t>> foreground_token_ = std::make_shared<std::atomic<uint64_t>>(0);
    std::unique_ptr<TestInputQueue> test_power_input_ = std::make_unique<TestInputQueue>();
    std::unique_ptr<TouchInputSequence> test_touch_input_;
    std::unique_ptr<Mode> developer_mode_ = std::make_unique<Mode>();
    bool shell_ = true;
    uint32_t display_width_ = 466, display_height_ = 466;
    std::expected<void,std::string> start_test_touch(std::vector<TouchInputStep>);
    std::expected<void,std::string> tick_test_touch();
    std::expected<void,std::string> release_test_input();
};
}
'''
TEST = r'''
int main() {
    using namespace espocket;
    System system;
    int points = 0, cleanups = 0;
    bool cancelled = false;
    system.test_touch_input_ = std::make_unique<TouchInputSequence>(*system.test_power_input_,
        [&](const auto &,bool) -> std::expected<void,std::string> { ++points; return {}; },
        [&](bool abort) -> std::expected<void,std::string> { ++cleanups; cancelled=abort; return {}; });
    const std::vector<TouchInputStep> tap{{20,20,0,true},{20,20,80,false}};
    system.foreground_token_->store(11);
    system.test_touch_cancellation_epoch_.store(3);
    std::thread core([&] { assert(system.start_test_touch(tap)); });
    core.join();
    auto context = system.test_touch_input_->context();
    assert(context.foreground_token == 11 && context.cancellation_epoch == 3);
    system.foreground_token_->store(12);
    assert(system.tick_test_touch() && points == 0 && cancelled && cleanups == 1);

    // Hardware cancellation after admission invalidates even an unconsumed trace.
    now=200;
    assert(system.start_test_touch(tap));
    system.test_touch_cancellation_epoch_.fetch_add(1);
    assert(system.tick_test_touch() && points == 0 && cancelled && cleanups == 2);

    // An older cancellation epoch cannot poison the next accepted trace, and
    // a busy start cannot clear a cancellation already owed to the old trace.
    now=300;
    assert(system.start_test_touch(tap));
    system.test_touch_cancellation_epoch_.fetch_add(1);
    auto busy=system.start_test_touch(tap);
    assert(!busy && busy.error()=="busy");
    assert(system.tick_test_touch() && points==0 && cleanups==3);
    now=400;
    assert(system.start_test_touch(tap));
    assert(system.tick_test_touch() && points==1);
    now=480;
    assert(system.tick_test_touch() && points==2 && system.test_touch_input_->release_delivered());
    system.foreground_token_->store(13); // A normal release can launch a new App.
    now=520;
    assert(system.tick_test_touch() && !cancelled && !system.test_power_input_->busy());

    // Disconnection/release before consumption clears occupancy without a press.
    now=600;
    assert(system.start_test_touch(tap));
    assert(system.release_test_input() && !system.test_touch_input_->active() && points==2 && cancelled);
}
'''


class SystemTouchInputTest(unittest.TestCase):
    def test_actual_context_publication_and_cancellation(self):
        source = (ROOT / 'firmware/components/espocket_system/src/system_test_input.cpp').read_text()
        source = source.replace('#include "system_internal.hpp"', '')
        component = ROOT / 'firmware/components/espocket_test_adapter'
        with tempfile.TemporaryDirectory(prefix='espocket-system-touch-') as directory:
            temp = Path(directory)
            (temp / 'test.cpp').write_text(SUPPORT + source + TEST)
            binary = temp / 'test'
            subprocess.run([
                os.environ.get('CXX', 'clang++'), '-std=c++23', '-pthread',
                '-fsanitize=address,undefined', '-I', str(component / 'include'),
                str(component / 'src/test_input_queue.cpp'),
                str(component / 'src/touch_input_sequence.cpp'), str(temp / 'test.cpp'),
                '-o', str(binary),
            ], check=True)
            subprocess.run([str(binary)], check=True, timeout=10)


if __name__ == '__main__':
    unittest.main()
