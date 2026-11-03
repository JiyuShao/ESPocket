"""Run real Shell cleanup and input queue owners with GUI/Display fault injection.

LVGL lock/reset and Display IO are boundary fakes: this verifies software ordering,
not LVGL event delivery, physical clicks, dense-drag latency or device recovery.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
SHELL = ROOT / 'firmware/components/shell_circular'
ADAPTER = ROOT / 'firmware/components/espocket_test_adapter'


class SyntheticTouchCleanupTest(unittest.TestCase):
    def test_real_shell_cleanup_retains_queue_until_override_removed(self):
        navigation = (SHELL / 'src/shell_navigation.cpp').read_text()
        # Keep the complete production methods, including their failure returns.
        start = navigation.index('std::expected<void, std::string> CircularShell::inject_synthetic_touch(')
        end = navigation.index('} // namespace espocket', start)
        methods = navigation[start:end]
        start = navigation.index('void CircularShell::cancel_gesture_input()')
        end = navigation.index('} // namespace espocket', start)
        methods += navigation[start:end]
        header = (SHELL / 'include/espocket/circular_shell.hpp').read_text()
        start = header.index('    struct CallbackState {')
        callback_state = header[start:header.index('    };', start) + len('    };')]
        harness = r'''
#include <cassert>
#include <chrono>
#include <cstdio>
#include <future>
#include <latch>
#include <memory>
#include <mutex>
#include <thread>
#include <vector>
#include "espocket/shell_gesture.hpp"
#include "espocket/touch_input_sequence.hpp"

constexpr int ESP_OK = 0;
struct GuiBoundary {
    bool fail_lock = false;
    int locks = 0, resets = 0, unlocks = 0;
    std::latch *entered = nullptr, *resume = nullptr;
} gui;
int esp_lv_adapter_lock(int timeout) {
    assert(timeout == 100);
    ++gui.locks;
    if (gui.entered) { gui.entered->count_down(); gui.resume->wait(); }
    return gui.fail_lock ? -1 : ESP_OK;
}
void lv_indev_reset(void *indev, void *object) {
    assert(!indev && !object);
    ++gui.resets;
}
void esp_lv_adapter_unlock() { ++gui.unlocks; }
namespace espocket {
struct DisplayService {
    struct TouchPoint { int32_t x, y; };
    bool override_active = false, pressed = false, fail_clear = false;
    int clears = 0, presses = 0, releases = 0;
    static DisplayService &get_instance() { static DisplayService value; return value; }
    std::expected<void, std::string> inject_touch(const std::string &name, int32_t, int32_t) {
        assert(name == "display"); override_active = pressed = true; ++presses; return {};
    }
    std::expected<void, std::string> inject_touch(const std::string &name, std::vector<TouchPoint> points) {
        assert(name == "display" && points.empty());
        override_active = true; pressed = false; ++releases; return {};
    }
    std::expected<void, std::string> clear_injected_touch(const std::string &name) {
        assert(name == "display"); ++clears;
        if (fail_clear) return std::unexpected("display_io");
        override_active = pressed = false; return {};
    }
};
struct CircularShell {
''' + callback_state + r'''
    std::shared_ptr<CallbackState> callback_state_ = std::make_shared<CallbackState>();
    // Model the Running Instance initialization performed by production on_start.
    CircularShell() { callback_state_->owner = this; }
    std::shared_ptr<ShellGestureState> home_gesture_state_ = std::make_shared<ShellGestureState>();
    std::string touch_output_name_ = "display";
    ShellTouchTracker synthetic_touch_tracker_;
    std::expected<void, std::string> handle_gesture(const ShellGestureEvent &event) {
        process_shell_gesture(*home_gesture_state_, event, {.app_visible = true}); return {};
    }
    std::expected<void, std::string> inject_synthetic_touch(int32_t, int32_t, bool, bool);
    std::expected<void, std::string> finish_synthetic_touch(bool);
    void cancel_gesture_input();
};
''' + methods + r'''
}
using namespace espocket;
const std::vector<TouchInputStep> tap{{20, 20, 0, true}, {20, 20, 80, false}};
struct Fixture {
    CircularShell shell;
    TestInputQueue queue;
    std::vector<bool> cancellations;
    TouchInputSequence touch{queue,
        [&](const TouchInputStep &point, bool first) {
            return shell.inject_synthetic_touch(point.x, point.y, point.pressed, first);
        }, [&](bool cancelled) {
            cancellations.push_back(cancelled);
            return shell.finish_synthetic_touch(cancelled);
        }};
    Fixture() { gui = {}; DisplayService::get_instance() = {}; }
    auto &display() { return DisplayService::get_instance(); }
    void start(uint64_t now = 100) { assert(touch.start(tap, 466, 466, now, {42, 7})); }
    void press() { start(); assert(touch.tick(100)); assert(display().pressed); }
    void busy() {
        assert(touch.active() && queue.busy());
        auto admitted = touch.start(tap, 466, 466, 9000, {99, 99});
        assert(!admitted && admitted.error() == "busy");
        auto power = queue.enqueue(9000);
        assert(!power && power.error() == "busy");
        assert(!queue.expire(9000)); // Power TTL cannot discard a touch reservation.
        assert(touch.context().foreground_token == 42 && touch.context().cancellation_epoch == 7);
    }
    void clean() {
        assert(!touch.active() && !queue.busy() && !display().override_active);
        assert(queue.enqueue(10000)); queue.cancel_pending();
    }
};
int main() {
    {
        Fixture f; f.press();
        auto &state = *f.shell.home_gesture_state_;
        state.pending_gesture = 9; state.pointer_held = true;
        auto epoch = state.input_epoch.load(); gui.fail_lock = true;
        auto failed = f.touch.cancel();
        assert(!failed && failed.error() == "internal"); f.busy();
        assert(gui.locks == 1 && gui.resets == 0 && gui.unlocks == 0);
        assert(f.display().clears == 0 && f.display().pressed && f.display().releases == 0);
        assert(state.synthetic_input_active && state.input_epoch > epoch);
        assert(state.click_suppressed && !state.pointer_held && state.pending_gesture == 0);
        gui.fail_lock = false;
        assert(f.touch.tick(10000)); f.clean();
        assert(gui.locks == 2 && gui.resets == 1 && gui.unlocks == 1);
        assert(f.display().clears == 1 && f.display().releases == 0 && !state.synthetic_input_active);
        assert((f.cancellations == std::vector<bool>{true, true}));
        assert(f.touch.tick(11000) && f.touch.cancel()); // Completed cleanup is idempotent.
        assert(gui.resets == 1 && f.display().clears == 1);
        std::puts("cancel lock failure retains override/slot; retry resets without release PASS");
    }
    {
        Fixture f; f.press(); f.display().fail_clear = true;
        assert(!f.touch.cancel()); f.busy();
        assert(gui.resets == 1 && gui.unlocks == 1 && f.display().clears == 1);
        assert(f.display().override_active && f.shell.home_gesture_state_->synthetic_input_active);
        f.display().fail_clear = false; assert(f.touch.tick(10000)); f.clean();
        assert(gui.resets == 2 && gui.unlocks == 2 && f.display().clears == 2);
        assert(f.display().releases == 0);
        std::puts("Display clear failure retains ownership until successful retry PASS");
    }
    {
        Fixture f; f.press(); assert(f.touch.tick(180));
        assert(f.touch.release_delivered() && f.display().releases == 1);
        auto epoch = f.shell.home_gesture_state_->input_epoch.load();
        f.display().fail_clear = true;
        assert(f.touch.tick(219)); assert(f.display().clears == 0);
        assert(!f.touch.tick(220)); f.busy();
        assert(gui.locks == 0 && gui.resets == 0 && f.touch.release_delivered());
        f.display().fail_clear = false; assert(f.touch.tick(10000)); f.clean();
        assert((f.cancellations == std::vector<bool>{false, false}));
        assert(f.display().releases == 1 && gui.resets == 0);
        assert(f.shell.home_gesture_state_->input_epoch == epoch);
        std::puts("normal release survives clear failure/late cleanup without recancellation PASS");
    }
    {
        Fixture f; f.start(); gui.fail_lock = true;
        assert(f.touch.cancel()); f.clean();
        assert(gui.locks == 0 && f.display().presses == 0 && f.display().clears == 1);
        assert(f.cancellations == std::vector<bool>{true});
        // The deadline is fixed at admission; a delayed worker must not inject a press.
        f.start(); auto expired = f.touch.tick(681);
        assert(!expired && expired.error() == "timeout"); f.clean();
        assert(f.display().presses == 0 && gui.locks == 0);
        std::puts("pending cancellation and admission deadline inject no press PASS");
    }
    for (bool missing_state : {false, true}) {
        Fixture f; f.press(); gui.fail_lock = true; assert(!f.touch.cancel()); f.busy();
        if (missing_state) f.shell.home_gesture_state_.reset();
        else f.shell.home_gesture_state_ = std::make_shared<ShellGestureState>();
        // Display owns the old override even though the restarted Shell forgot it.
        f.display().fail_clear = true; assert(!f.touch.tick(200)); f.busy();
        assert(gui.locks == 1 && gui.resets == 0 && f.display().override_active);
        f.display().fail_clear = false; assert(f.touch.tick(300)); f.clean();
        assert(f.display().clears == 2 && f.display().releases == 0);
    }
    std::puts("restarted/missing Shell state clears retained Display override PASS");
    {
        Fixture f; f.press(); f.shell.touch_output_name_.clear();
        auto invalid = f.touch.cancel();
        assert(!invalid && invalid.error() == "invalid_state"); f.busy();
        assert(f.display().clears == 0 && f.display().override_active);
        f.shell.touch_output_name_ = "display"; assert(f.touch.tick(200)); f.clean();
        std::puts("missing Display target retains slot until target restored PASS");
    }
    {
        Fixture f; f.press(); std::latch entered{1}, resume{1};
        gui.entered = &entered; gui.resume = &resume;
        auto worker = std::async(std::launch::async, [&] { return f.touch.cancel(); });
        entered.wait();
        auto producer = std::async(std::launch::async, [&] {
            auto result = f.touch.start(tap, 466, 466, 200, {99, 99});
            return !result && result.error() == "busy";
        });
        // Always unblock the worker before asserting, even when admission regresses.
        auto ready = producer.wait_for(std::chrono::seconds(1));
        resume.count_down(); assert(worker.get());
        assert(ready == std::future_status::ready && producer.get()); f.clean();
        assert(f.touch.context().cancellation_epoch == 7);
        std::puts("concurrent producer returns busy while actual cleanup waits for GUI PASS");
    }
    for (bool missing_callback : {false, true}) {
        Fixture f; f.press();
        auto &state = *f.shell.home_gesture_state_;
        state.pending_gesture = 9;
        const auto epoch = state.input_epoch.load();
        if (missing_callback) f.shell.callback_state_.reset();
        else f.shell.callback_state_->owner = nullptr;
        auto denied = f.shell.inject_synthetic_touch(30, 30, true, true);
        assert(!denied && denied.error() == "invalid_state");
        assert(f.display().presses == 1 && f.display().releases == 0);
        assert(state.pending_gesture == 9 && state.synthetic_input_active);
        assert(state.input_epoch == epoch);
        // Revocation prevents new input, but must not strand the retained override/slot.
        f.display().fail_clear = true;
        assert(!f.touch.cancel()); f.busy();
        assert(gui.resets == 1 && f.display().override_active);
        assert(f.display().presses == 1 && f.display().releases == 0);
        f.display().fail_clear = false; assert(f.touch.tick(300)); f.clean();
        assert(f.display().clears == 2 && f.display().releases == 0);
        assert(!state.synthetic_input_active);
        assert((f.cancellations == std::vector<bool>{true, true}));
    }
    std::puts("revoked/missing callback Owner denies input but permits retained cleanup PASS");
}
'''
        with tempfile.TemporaryDirectory(prefix='espocket-touch-cleanup-') as directory:
            work = Path(directory)
            source = work / 'test.cpp'
            source.write_text(harness)
            binary = work / 'test'
            subprocess.run([
                os.environ.get('CXX', 'clang++'), '-std=c++23', '-pthread',
                '-Wall', '-Wextra', '-Werror', '-I', str(SHELL / 'include'),
                '-I', str(ADAPTER / 'include'), str(source),
                str(SHELL / 'src/shell_gesture.cpp'),
                str(ADAPTER / 'src/touch_input_sequence.cpp'),
                str(ADAPTER / 'src/test_input_queue.cpp'), '-o', str(binary),
            ], check=True, timeout=60)
            subprocess.run([str(binary)], check=True, timeout=15)


if __name__ == '__main__':
    unittest.main()
