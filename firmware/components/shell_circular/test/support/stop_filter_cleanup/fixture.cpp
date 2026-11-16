#include <cassert>
#include <cmath>
#include <expected>
#include <functional>
#include <future>
#include <condition_variable>
#include <chrono>
#include <thread>
#include <iostream>
#include <memory>
#include <mutex>
#include <optional>
#include <set>
#include <string>
#include <string_view>
#include "pointer_click_filter.hpp"

bool gui_available = true;
constexpr int ESP_OK = 0;
int input_resets = 0;
int esp_lv_adapter_lock(int) { return gui_available ? ESP_OK : -1; }
void esp_lv_adapter_unlock() {}
void lv_indev_reset(void *, void *) { ++input_resets; }
struct LvglLock { explicit operator bool() const { return gui_available; } };
struct Connection {
    bool active = true;
    int releases = 0;
    void disconnect() { if (active) { active = false; ++releases; } }
    bool connected() const { return active; }
};
struct Binding {
    bool active = true;
    int releases = 0;
    void release() { if (active) { active = false; ++releases; } }
};
namespace esp_brookesia::gui {
struct Event {
    std::string path;
    std::optional<double> value;
    std::optional<double> get_double(std::string_view) const { return value; }
};
}
namespace esp_brookesia::system::core {
using AppId = int;
using KeyboardRequestId = int;
using MessageDialogRequestId = int;
constexpr int INVALID_APP_ID = -1, INVALID_KEYBOARD_REQUEST_ID = -1, INVALID_TIMER_ID = -1;
struct Timer {
    std::set<int> active{1, 2};
    int releases = 0;
    bool stop(int id) { releases += active.erase(id); return true; }
};
struct Gui {
    bool fail_overlay = false;
    std::function<void(const gui::Event &)> launcher, brightness;
    Connection subscribe_action(std::string_view action, auto callback) {
        (action == "launcher" ? launcher : brightness) = callback;
        return {};
    }
    std::expected<void, std::string> trigger_screen_flow(auto, auto) {
        if (fail_overlay) return std::unexpected("controlled GUI flow refusal");
        return {};
    }
};
struct AppContext { Gui g; Timer t; Gui &gui() { return g; } Timer &timer() { return t; } };
}
namespace espocket {
namespace core = esp_brookesia::system::core;
constexpr auto OPEN_DYNAMIC_APP_ACTION = "launcher", SET_BRIGHTNESS_QUICK_ACTION = "brightness";
int64_t esp_timer_get_time() { return 1000; }
namespace DisplayHelper {
enum class TouchGestureEventType { Press, Pressing, Release };
enum class TouchGestureDirection { None, Up, Down, Left, Right };
enum class TouchGestureArea { LeftEdge = 1, RightEdge = 2 };
}
constexpr bool has_gesture_area(uint8_t value, DisplayHelper::TouchGestureArea area) { return value & static_cast<uint8_t>(area); }
struct BackUi { bool edge_enabled = false, edge_reserved = false; };
struct Output { std::string name = "controlled pointer"; };
struct DisplayService {
    static inline DisplayService *current = nullptr;
    DisplayService() { current = this; }
    static DisplayService &get_instance() { return *current; }
    struct TouchPoint {};
    std::mutex mutex;
    int injections = 0, clears = 0;
    bool injected = false;
    // Match the checked locked Display implementation: snapshot mutation only,
    // no inline signal emission. Touch gesture dispatch occurs after its lock.
    std::expected<void, std::string> inject_touch(std::string_view, std::vector<TouchPoint>) {
        std::lock_guard lock(mutex); ++injections; injected = true; return {};
    }
    std::expected<void, std::string> inject_touch(std::string_view name, int, int) { return inject_touch(name, {}); }
    std::expected<void, std::string> clear_injected_touch(std::string_view) {
        std::lock_guard lock(mutex); ++clears; injected = false; return {};
    }
    struct TouchGestureInfo {
        DisplayHelper::TouchGestureEventType event_type = DisplayHelper::TouchGestureEventType::Press;
        DisplayHelper::TouchGestureDirection direction = DisplayHelper::TouchGestureDirection::None;
        uint8_t start_area = 0;
        int start_x = 0, start_y = 0, stop_x = 0, stop_y = 0;
        float distance_px = 0;
    };
    std::function<void(const std::string &, const TouchGestureInfo &)> saved;
    Connection connect_touch_gesture(const std::string &, auto callback) { saved = callback; return {}; }
};
struct OverlayState {
    struct Launch {bool active()const{return false;}bool cleanup_pending()const{return false;}} launch;
    std::mutex mutex;
    int app_id = -1, request_id = -1;
    void *overlay = nullptr;
};
struct BackOverlayState { void *button = nullptr, *card_hint = nullptr; };
struct CircularShell {
    using HomeGestureState = ShellGestureState;
    struct CallbackState { std::mutex mutex; CircularShell *owner = nullptr; };
    struct Host {
        std::function<bool()> display_on, app_visible;
        std::function<BackUi()> back_ui;
        std::function<void(bool, bool)> quick_settings_display;
    } host_;
    core::AppContext *context_ = nullptr;
    std::string touch_output_name_ = "controlled pointer";
    ShellTouchTracker synthetic_touch_tracker_;
    std::shared_ptr<PointerClickFilters> pointer_click_filters_;
    std::shared_ptr<HomeGestureState> home_gesture_state_;
    std::shared_ptr<CallbackState> callback_state_;
    std::shared_ptr<OverlayState> loading_state_, keyboard_state_, message_dialog_state_;
    std::shared_ptr<BackOverlayState> back_overlay_state_;
    Connection gesture_connection_, launcher_connection_, quick_brightness_connection_,
        wifi_connection_, battery_connection_, sntp_state_connection_, sntp_timezone_connection_, quick_mute_connection_;
    Binding display_binding_, wifi_binding_, device_binding_, sntp_binding_, quick_audio_binding_;
    int home_intent_timer_id_ = 1, status_timer_id_ = 2;
    std::mutex launcher_intent_mutex_;
    std::string launcher_intent_;
    std::atomic_int quick_brightness_intent_{-1};
    std::atomic_bool quick_status_dirty_{false};
    bool quick_settings_cleanup_pending_ = false, quick_open = false;
    bool quick_settings_open() const { return quick_open; }
    // Unrelated visual owners are not assembled in this stop-boundary fixture.
    void stop_launcher() { launcher_connection_.disconnect(); }
    void stop_watch_face() {}
    void hide_loading(int, bool = false) {}
    void hide_loading_with_context(int app, bool startup, core::AppContext*) {hide_loading(app,startup);}
    void hide_keyboard(int, int) {}
    void hide_message_dialog(int, int) {}
    void sync_default_back(bool) {}
    void sync_card_hint(bool) {}
    void stop_status();
    void close_quick_controls();
    std::expected<void, std::string> on_stop(core::AppContext &);
    std::expected<void, std::string> capture_callbacks(core::AppContext &);
    void capture_gesture(DisplayService &);
    std::expected<void, std::string> handle_gesture(const ShellGestureEvent &);
    std::expected<void, std::string> inject_synthetic_touch(int32_t, int32_t, bool, bool);
    std::expected<void, std::string> finish_synthetic_touch(bool);
    void cancel_gesture_input();
};
// REAL_METHODS
}
void read_sample(lv_indev_t *input, lv_indev_data_t *data) { *data = input->sample; }
void resources_stopped(espocket::CircularShell &shell, espocket::core::AppContext &context) {
    assert(context.t.active.empty() && context.t.releases == 2);
    for (auto *connection : {&shell.gesture_connection_, &shell.launcher_connection_, &shell.quick_brightness_connection_,
            &shell.wifi_connection_, &shell.battery_connection_, &shell.sntp_state_connection_,
            &shell.sntp_timezone_connection_, &shell.quick_mute_connection_}) {
        assert(!connection->active && connection->releases == 1);
    }
    for (auto *binding : {&shell.display_binding_, &shell.wifi_binding_, &shell.device_binding_, &shell.sntp_binding_, &shell.quick_audio_binding_}) {
        assert(!binding->active && binding->releases == 1);
    }
    assert(!shell.context_ && shell.home_intent_timer_id_ == -1 && shell.status_timer_id_ == -1);
}
int main(int argc, char **argv) {
    assert(argc == 2);
    const std::string scenario = argv[1];
    const bool installed = scenario != "absent";
    gui_available = scenario == "available";
    lv_indev_t input;
    active_input = &input;
    input.read = read_sample;
    espocket::core::AppContext context;
    espocket::DisplayService display;
    espocket::CircularShell shell;
    shell.context_ = &context;
    shell.home_gesture_state_ = std::make_shared<espocket::ShellGestureState>();
    shell.callback_state_ = std::make_shared<espocket::CircularShell::CallbackState>();
    shell.callback_state_->owner = &shell;
    const std::weak_ptr gesture_weak = shell.home_gesture_state_;
    const std::weak_ptr callback_weak = shell.callback_state_;
    std::mutex provider_mutex;
    std::condition_variable provider_condition;
    bool provider_entered = false, provider_release = false;
    std::atomic_int provider_calls{0};
    shell.host_.display_on = [&]() {
        // Providers can themselves use callback-related state: admission must
        // release CallbackState::mutex before calling them.
        assert(shell.callback_state_->mutex.try_lock());
        shell.callback_state_->mutex.unlock();
        assert(shell.context_ == &context);
        ++provider_calls;
        if (scenario == "barrier") {
            std::unique_lock lock(provider_mutex);
            provider_entered = true;
            provider_condition.notify_all();
            provider_condition.wait(lock, [&] { return provider_release; });
        }
        return true;
    };
    shell.capture_gesture(display);
    assert(shell.capture_callbacks(context));
    auto callback_state = shell.callback_state_; // Observe real owner revocation, release before final weak assertion.
    if (installed) {
        shell.pointer_click_filters_ = std::make_shared<espocket::PointerClickFilters>();
        assert(shell.pointer_click_filters_->install(shell.home_gesture_state_.get()));
        assert(input.read != read_sample && input.events.size() == 1 && input.read_changes == 1);
    }
    if (scenario == "overlay") {
        // Independent GUI-flow failure with filter absent: preserve existing diagnostic.
        shell.pointer_click_filters_->remove();
        shell.pointer_click_filters_.reset();
        shell.quick_settings_cleanup_pending_ = context.g.fail_overlay = true;
    }
    if (scenario == "synthetic") {
        assert(shell.inject_synthetic_touch(10, 10, true, true));
        assert(display.injected && display.injections == 1);
    }
    auto stop = [&]() { return shell.on_stop(context); };
    std::expected<void, std::string> result;
    if (scenario == "barrier") {
        auto callback = std::async(std::launch::async, [&] { display.saved("controlled pointer", {}); });
        {
            std::unique_lock lock(provider_mutex);
            assert(provider_condition.wait_for(lock, std::chrono::seconds(2), [&] { return provider_entered; }));
        }
        std::promise<void> stop_started;
        auto stop_entered = stop_started.get_future();
        auto stopped = std::async(std::launch::async, [&] { stop_started.set_value(); return stop(); });
        stop_entered.get();
        assert(stopped.wait_for(std::chrono::milliseconds(30)) == std::future_status::timeout);
        {
            std::lock_guard lock(provider_mutex);
            provider_release = true;
        }
        provider_condition.notify_all();
        callback.get();
        result = stopped.get();
        assert(provider_calls == 1);
    } else result = stop();
    const bool pending_filter = scenario == "refusal" || scenario == "barrier" || scenario == "synthetic";
    if (pending_filter) assert(!result && result.error() == "Unable to remove pointer click filter");
    else if (scenario == "overlay") assert(!result && result.error() == "Shell Overlay GUI cleanup pending");
    else assert(result);
    resources_stopped(shell, context);
    assert(callback_state->owner == nullptr);
    shell.quick_open = true; // Make owner revocation, not closed UI, reject a captured brightness callback.
    context.g.brightness({"/quick_settings/brightness_action/slider", 80});
    context.g.launcher({"/launcher/retired", {}});
    assert(shell.quick_brightness_intent_ == -1 && shell.launcher_intent_.empty());
    if (pending_filter) {
        assert(shell.pointer_click_filters_ && shell.home_gesture_state_ && !gesture_weak.expired());
        assert(input.read != read_sample && input.read_changes == 1 && input.events.size() == 1);
        const auto descriptor = input.events.front();
        const auto filtered_read = input.read;
        const auto generation = shell.home_gesture_state_->activity_generation.load();
        const auto providers_before = provider_calls.load();
        if (scenario == "synthetic") {
            assert(shell.finish_synthetic_touch(false)); // Cleanup remains allowed after Owner revocation.
            assert(!display.injected && display.clears == 1);
            assert(!shell.home_gesture_state_->synthetic_input_active);
            assert(!shell.inject_synthetic_touch(10, 10, true, true));
            assert(!shell.handle_gesture({}));
            assert(display.injections == 1 && shell.home_gesture_state_->click_suppressed);
        }
        display.saved("controlled pointer", {}); // Actual captured gesture callback, after disconnect.
        assert(shell.home_gesture_state_->activity_generation == generation);
        assert(provider_calls == providers_before);
        lv_event_t event{LV_EVENT_CLICKED, descriptor.user_data};
        descriptor.callback(&event); // Actual filter callback with raw retained State/gesture.
        assert(input.stopped);
        input.sample = {{20, 30}, LV_INDEV_STATE_PRESSED};
        lv_indev_data_t data;
        filtered_read(&input, &data); // Actual installed read callback remains callable.
        assert(data.point.x == 20 && data.point.y == 30 && data.state == LV_INDEV_STATE_PRESSED);
        assert(input.read == filtered_read && input.read_changes == 1);
        gui_available = true;
        assert(shell.on_stop(context));
        assert(!shell.pointer_click_filters_ && !shell.home_gesture_state_);
        assert(input.read == read_sample && input.events.empty() && input.read_changes == 2);
        resources_stopped(shell, context);
        // The captured shared gesture callback, not Shell/filter, is its last owner.
        assert(!gesture_weak.expired());
        display.saved = {};
        assert(gesture_weak.expired());
        assert(shell.on_stop(context)); // Already stopped: no repeated resource release.
        resources_stopped(shell, context);
        assert(input.read_changes == 2);
    }
    // CallbackState survives Shell reset only through captured callbacks/observer.
    callback_state.reset();
    context.g.brightness = {};
    context.g.launcher = {};
    if (scenario != "overlay") assert(callback_weak.expired());
    std::cout << scenario << ": real stop/filter/captured callbacks verified\n";
}
