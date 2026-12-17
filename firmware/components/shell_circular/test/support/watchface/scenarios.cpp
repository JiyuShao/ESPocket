#include "shell_overlay_internal.hpp"
#include "watch_face_catalog.hpp"
#include "brookesia/service_helper/system/storage.hpp"

using namespace espocket;
using namespace esp_brookesia::system::core;
using Storage = esp_brookesia::service::helper::Storage;
namespace espocket {
std::array<std::string_view, 10> frames = {"0","1","2","3","4","5","6","7","8","9"};
std::array<WatchFaceLayer, 1> layers = {{{"digit", WatchFaceField::Hour, 1, frames}}};
std::vector<WatchFaceDescriptor> faces = {{"tiger", "TIGER", "watch_tiger", layers}, {"blue_arctic", "Blue Arctic", "watch_blue_arctic", layers}};
std::span<const WatchFaceDescriptor> watch_face_catalog() { return faces; }
}

int main()
{
    WatchFaceSnapshot value;
    value.time_valid = true;
    value.time.tm_hour = 23;
    value.time.tm_wday = 0;
    value.battery = 100;
    WatchFaceLayer digit{"digit", WatchFaceField::Hour, 10, frames};
    assert(watch_face_frame(digit, value) == 2);
    digit.field = WatchFaceField::Battery; digit.divisor = 100;
    assert(watch_face_frame(digit, value) == 1);
    value.battery = 99;
    assert(!watch_face_frame(digit, value));
    value.battery = -1;
    digit.field = WatchFaceField::BatteryLevel; digit.divisor = 1;
    assert(!watch_face_frame(digit, value));
    value.battery = 100;
    assert(watch_face_frame(digit, value) == 9); // Full must not wrap to empty.
    value.battery = 0;
    assert(watch_face_frame(digit, value) == 0);
    value.time_valid = false; digit.field = WatchFaceField::Hour;
    assert(!watch_face_frame(digit, value));

    ShellGestureState gesture;
    gesture.watch_face_available = true;
    gesture.launcher_return_threshold = 93;
    ShellGestureEvent event;
    event.start_y = event.stop_y = 233;
    event.time_ms = 1000;
    process_shell_gesture(gesture, event, {});
    event.phase = ShellGesturePhase::Pressing; event.time_ms = 1599;
    process_shell_gesture(gesture, event, {});
    assert(!gesture.pending_gesture.load());
    event.time_ms = 1600;
    process_shell_gesture(gesture, event, {});
    assert(gesture.pending_gesture.exchange(0) == static_cast<uint8_t>(GestureIntent::WatchFaceSelect));
    gesture.watch_face_selecting = true;
    event.phase = ShellGesturePhase::Release;
    process_shell_gesture(gesture, event, {});
    assert(!gesture.pending_gesture.load()); // The opening press never confirms on release.
    event.phase = ShellGesturePhase::Press;
    process_shell_gesture(gesture, event, {});
    event.phase = ShellGesturePhase::Release; event.distance_px = 120;
    event.direction = ShellGestureDirection::Left; event.left_edge = true;
    process_shell_gesture(gesture, event, {.edge_back_enabled = true});
    assert(gesture.pending_gesture.exchange(0) == static_cast<uint8_t>(GestureIntent::WatchFaceNext));
    event.phase = ShellGesturePhase::Press; event.distance_px = 0;
    event.direction = ShellGestureDirection::None;
    process_shell_gesture(gesture, event, {});
    event.phase = ShellGesturePhase::Release;
    process_shell_gesture(gesture, event, {});
    assert(gesture.pending_gesture.exchange(0) == static_cast<uint8_t>(GestureIntent::WatchFaceConfirm));
    gesture.watch_face_selecting = false;
    event.phase = ShellGesturePhase::Press; event.time_ms = 2000;
    process_shell_gesture(gesture, event, {});
    event.phase = ShellGesturePhase::Pressing; event.distance_px = 11;
    process_shell_gesture(gesture, event, {});
    event.time_ms = 3000; event.distance_px = 0;
    process_shell_gesture(gesture, event, {});
    assert(!gesture.pending_gesture.load()); // Moving back into place cannot rearm long press.
    event.phase = ShellGesturePhase::Press;
    process_shell_gesture(gesture, event, {});
    reset_shell_gesture(gesture, true);
    event.phase = ShellGesturePhase::Pressing; event.time_ms = 5000;
    process_shell_gesture(gesture, event, {});
    assert(!gesture.pending_gesture.load()); // Screen-off/PWR cancellation.
    gesture.watch_face_selecting = true;
    event.phase = ShellGesturePhase::Press; event.start_y = 2;
    process_shell_gesture(gesture, event, {});
    event.phase = ShellGesturePhase::Release; event.distance_px = 150;
    event.direction = ShellGestureDirection::Down;
    process_shell_gesture(gesture, event, {});
    assert(gesture.pending_gesture.exchange(0) == static_cast<uint8_t>(GestureIntent::QuickSettings));

    reset_shell_gesture(gesture, true);
    gesture.watch_face_selecting = false;
    gesture.face_regions[0] = {185, 185, 281, 281, 48};
    event = {.start_y = 233, .stop_y = 233, .time_ms = 6000, .start_x = 233, .stop_x = 233};
    process_shell_gesture(gesture, event, {});
    assert(gesture.face_pressed_region == 1);
    event.phase = ShellGesturePhase::Release;
    process_shell_gesture(gesture, event, {});
    assert(gesture.face_pending_region == 1);
    assert(gesture.pending_gesture.exchange(0) == static_cast<uint8_t>(GestureIntent::WatchFaceExtensionTap));
    reset_shell_gesture(gesture, true);
    event.phase = ShellGesturePhase::Press;
    process_shell_gesture(gesture, event, {});
    event.phase = ShellGesturePhase::Pressing; event.distance_px = 11;
    process_shell_gesture(gesture, event, {});
    event.phase = ShellGesturePhase::Release; event.distance_px = 0;
    process_shell_gesture(gesture, event, {});
    assert(!gesture.face_pending_region && !gesture.pending_gesture.load());

    bool display = true, app = false;
    ShellHost host;
    host.display_on = [&] { return display; };
    host.app_visible = [&] { return app; };
    AppContext context;
    CircularShell shell(1, host);
    assert(shell.on_start(context));
    Storage::stored = "blue_arctic";
    shell.poll_watch_face();
    assert(shell.watch_face_selection_.current()->id == "blue_arctic");
    assert(context.g.views.size() == 1);
    assert(context.g.bindings.at("/watch_face/dial_host/dial_blue_arctic/digit:hidden") == "true");
    shell.watch_face_time_synced_.store(true);
    shell.watch_face_second_ = -1;
    shell.poll_watch_face();
    assert(context.g.bindings.at("/watch_face/dial_host/dial_blue_arctic/digit:hidden") == "false");
    const auto writes = context.g.frame_writes;
    shell.watch_face_second_ = -1;
    shell.poll_watch_face();
    assert(context.g.frame_writes == writes); // Unchanged digits and static art do not redraw each second.

    assert(shell.select_watch_face(GestureIntent::WatchFaceSelect));
    assert(shell.watch_face_selection_.selecting());
    assert(shell.select_watch_face(GestureIntent::WatchFaceNext));
    shell.poll_watch_face();
    assert(Storage::pending_saves.size() == 1);
    assert(Storage::stored == "blue_arctic" && Storage::writes == 0);
    assert(shell.watch_face_selection_.current()->id == "blue_arctic");
    Storage::complete_next_save();
    shell.poll_watch_face();
    assert(Storage::stored == "tiger" && Storage::writes == 1);
    assert(context.g.views.size() == 1 && context.g.views.contains("/watch_face/dial_host/dial_tiger_selector"));
    Storage::fail_write = true;
    assert(shell.select_watch_face(GestureIntent::WatchFaceNext));
    assert(Storage::pending_saves.size() == 1);
    Storage::complete_next_save();
    shell.poll_watch_face();
    assert(shell.watch_face_selection_.current()->id == "tiger" && Storage::stored == "tiger");
    assert(context.g.texts.at("/watch_face/diagnostic").find("Selection save not verified") != std::string::npos);
    Storage::fail_write = false;

    // PWR consumes both the selector and any queued swipe; the next PWR may sleep.
    shell.home_gesture_state_->pending_gesture.store(static_cast<uint8_t>(GestureIntent::WatchFaceNext));
    assert(shell.confirm_watch_face_selection());
    assert(!shell.home_gesture_state_->pending_gesture.load());
    assert(!shell.confirm_watch_face_selection());
    shell.poll_watch_face();
    assert(context.g.texts.at("/watch_face/selection").empty());

    // QS preserves the selected face; Apps and a dark screen do not render or select.
    assert(shell.select_watch_face(GestureIntent::WatchFaceSelect));
    assert(shell.show_surface(ShellSurface::QuickSettings));
    assert(!shell.confirm_watch_face_selection());
    assert(shell.dismiss_quick_settings());
    assert(shell.watch_face_selection_.selecting());
    display = false;
    assert(shell.select_watch_face(GestureIntent::WatchFaceNext));
    assert(Storage::stored == "tiger");
    display = true; app = true;
    assert(shell.select_watch_face(GestureIntent::WatchFaceNext));
    assert(Storage::stored == "tiger");
    app = false;
    assert(shell.select_watch_face(GestureIntent::WatchFaceConfirm));
    assert(!shell.watch_face_selection_.selecting());

    // Failed mount retries without leaking a second face; late stop destroys the old view.
    assert(shell.select_watch_face(GestureIntent::WatchFaceSelect));
    assert(shell.select_watch_face(GestureIntent::WatchFaceNext));
    assert(Storage::pending_saves.size() == 1);
    Storage::complete_next_save();
    assert(Storage::stored == "blue_arctic" && Storage::writes == 2);
    context.g.fail_destroy = true;
    shell.poll_watch_face();
    assert(context.g.views.size() == 1);
    context.g.fail_destroy = false;
    shell.watch_face_second_ = -1;
    context.g.fail = true;
    shell.poll_watch_face();
    assert(context.g.views.empty());
    context.g.fail = false;
    shell.watch_face_second_ = -1;
    shell.poll_watch_face();
    assert(context.g.views.size() == 1 && context.g.views.contains("/watch_face/dial_host/dial_blue_arctic_selector"));
    assert(shell.on_stop(context));
    assert(context.g.views.empty());
    assert(shell.on_start(context));
    shell.poll_watch_face();
    assert(shell.watch_face_selection_.current()->id == "blue_arctic");
    assert(shell.on_stop(context));
    assert(Storage::pending_saves.empty());
    Storage::stored = "external_face"; // Removed production ID falls back without rewriting NVS.
    assert(shell.on_start(context));
    shell.poll_watch_face();
    assert(shell.watch_face_selection_.current()->id == "tiger");
    assert(!shell.request_watch_face_id("external_face"));
    assert(Storage::stored == "external_face" && Storage::pending_saves.empty());
    assert(shell.on_stop(context));

    // Hold the GUI consumer while mounting a real-sized (17-layer) face.
    // Core accepts only eight ordered SetViewSrc commands before draining.
    // A face snapshot must not turn normal queue backpressure into a popup.
    std::array<std::string, 17> node_names;
    std::vector<WatchFaceLayer> rich_layers;
    for (size_t i = 0; i < node_names.size(); ++i) {
        node_names[i] = "digit_" + std::to_string(i);
        rich_layers.push_back({node_names[i], WatchFaceField::Hour, 1, frames});
    }
    faces = {{"rich", "Rich", "watch_rich", rich_layers}};
    assert(shell.on_start(context));
    shell.watch_face_time_synced_ = true;
    shell.watch_face_battery_ = 100; // This scenario isolates time-layer submission failures.
    context.g.source_slots = 8;
    shell.poll_watch_face();
    assert(context.g.texts.at("/watch_face/diagnostic").find("update failed") == std::string::npos);
    for (const auto &name : node_names) {
        assert(context.g.bindings.contains("/watch_face/dial_host/dial_rich/" + name + ":frame"));
    }
    assert(context.g.source_slots == 8); // Snapshot bypasses the ordered image FIFO.
    assert(shell.select_watch_face(GestureIntent::WatchFaceSelect));
    shell.poll_watch_face();
    now += 100'000;
    shell.poll_watch_face();
    assert(shell.watch_face_opacity_ > 0 && shell.watch_face_opacity_ < 255);
    now += 100'000;
    shell.poll_watch_face();
    assert(context.g.bindings.at("/watch_face/dial_host/dial_rich_selector/digit_16:opacity") == "255");
    assert(shell.confirm_watch_face_selection());
    shell.poll_watch_face();
    now += 200'000;
    shell.poll_watch_face();
    assert(context.g.bindings.at("/watch_face/dial_host/dial_rich/digit_16:opacity") == "255");

    // Failed batches keep the previous snapshot and retry on a bounded cadence.
    context.g.fail_bindings = true;
    shell.watch_face_time_synced_ = false;
    shell.watch_face_second_ = -1;
    shell.poll_watch_face();
    assert(context.g.texts.at("/watch_face/diagnostic") == "Display busy; retrying");
    assert(shell.watch_face_frames_.back().frame.has_value());
    context.g.fail_bindings = false;
    now += 500'000;
    shell.poll_watch_face();
    assert(shell.watch_face_frames_.back().frame.has_value());
    now += 500'001;
    shell.poll_watch_face();
    assert(!shell.watch_face_frames_.back().frame);
    assert(context.g.bindings.at("/watch_face/dial_host/dial_rich/digit_16:hidden") == "true");
    assert(context.g.texts.at("/watch_face/diagnostic") == "--:--");
    assert(shell.on_stop(context));
    context.g.source_slots = -1;

    // Run the real bitmap projection with both time and battery image layers.
    // Unknown battery must remain explicit even when time is valid.
    const std::array<WatchFaceLayer, 2> status_layers = {{{"hour", WatchFaceField::Hour, 1, frames},
                                                       {"battery", WatchFaceField::Battery, 10, frames}}};
    faces = {{"status", "Status", "watch_status", status_layers},
             {"status_other", "Other", "watch_status_other", status_layers}};
    assert(shell.on_start(context));
    shell.watch_face_time_synced_ = true;
    shell.watch_face_battery_ = 80;
    shell.poll_watch_face();
    const std::string status_path = "/watch_face/dial_host/dial_status/";
    assert(context.g.texts.at("/watch_face/diagnostic").empty());
    assert(context.g.bindings.at(status_path + "battery:hidden") == "false");
    assert(context.g.bindings.at(status_path + "battery:frame") == "8");
    shell.watch_face_battery_ = -1;
    shell.watch_face_second_ = -1;
    shell.poll_watch_face();
    assert(context.g.texts.at("/watch_face/diagnostic") == "Battery: ?");
    assert(context.g.bindings.at("/watch_face/diagnostic:hidden") == "false");
    assert(context.g.bindings.at(status_path + "battery:hidden") == "true");
    shell.watch_face_time_synced_ = false;
    shell.watch_face_second_ = -1;
    shell.poll_watch_face();
    assert(context.g.texts.at("/watch_face/diagnostic") == "--:--  Battery: ?");
    assert(context.g.bindings.at(status_path + "hour:hidden") == "true");
    shell.watch_face_battery_ = 42;
    shell.watch_face_second_ = -1;
    shell.poll_watch_face();
    assert(context.g.texts.at("/watch_face/diagnostic") == "--:--");
    assert(context.g.bindings.at(status_path + "battery:hidden") == "false");
    assert(context.g.bindings.at(status_path + "battery:frame") == "4");
    shell.watch_face_time_synced_ = true;
    shell.watch_face_second_ = -1;
    shell.poll_watch_face();
    assert(context.g.texts.at("/watch_face/diagnostic").empty());
    assert(context.g.bindings.at("/watch_face/diagnostic:hidden") == "true");
    assert(context.g.bindings.at(status_path + "hour:hidden") == "false");

    // Status owns the shared caption area while selecting; a transient notice
    // overrides it, and a failed image submission overrides even that notice.
    shell.watch_face_battery_ = -1;
    assert(shell.select_watch_face(GestureIntent::WatchFaceSelect));
    shell.poll_watch_face();
    const std::string selector_path = "/watch_face/dial_host/dial_status_selector/";
    assert(context.g.texts.at("/watch_face/diagnostic") == "Battery: ?");
    assert(context.g.texts.at("/watch_face/selection").empty());
    assert(context.g.texts.at("/watch_face/selection_hint").empty());
    Storage::fail_write = true;
    // Preference admission is asynchronous; a failed callback cannot publish
    // the staged face and remains uncertain rather than a synchronous reject.
    assert(shell.select_watch_face(GestureIntent::WatchFaceNext));
    assert(Storage::pending_saves.size() == 1);
    assert(shell.watch_face_selection_.current()->id == "status");
    Storage::complete_next_save();
    assert(Storage::pending_saves.empty());
    shell.poll_watch_face();
    assert(shell.watch_face_selection_.current()->id == "status");
    assert(context.g.texts.at("/watch_face/diagnostic") == "Selection save not verified");
    context.g.fail_bindings = true;
    shell.watch_face_battery_ = 80;
    shell.watch_face_second_ = -1;
    shell.poll_watch_face();
    assert(context.g.texts.at("/watch_face/diagnostic") == "Display busy; retrying");
    assert(context.g.bindings.at(selector_path + "battery:hidden") == "true");
    context.g.fail_bindings = false;
    now += 1'000'001;
    shell.poll_watch_face();
    assert(context.g.texts.at("/watch_face/diagnostic") == "Selection save not verified");
    assert(context.g.bindings.at(selector_path + "battery:hidden") == "false");
    shell.watch_face_battery_ = -1;
    shell.watch_face_second_ = -1;
    shell.poll_watch_face();
    now += 2'000'000; // Notice expiration restores the current unknown status.
    shell.poll_watch_face();
    assert(context.g.texts.at("/watch_face/diagnostic") == "Battery: ?");
    assert(context.g.texts.at("/watch_face/selection").empty());
    shell.watch_face_battery_ = 80;
    shell.watch_face_second_ = -1;
    shell.poll_watch_face();
    assert(context.g.texts.at("/watch_face/diagnostic").empty());
    assert(context.g.texts.at("/watch_face/selection") == "Status");
    assert(context.g.texts.at("/watch_face/selection_hint") == "Tap to choose");
    assert(context.g.bindings.at(selector_path + "battery:hidden") == "false");
    assert(context.g.bindings.at(selector_path + "battery:frame") == "8");
    assert(shell.confirm_watch_face_selection());
    shell.poll_watch_face();
    assert(context.g.texts.at("/watch_face/selection").empty());
    Storage::fail_write = false;
    assert(shell.on_stop(context));

    faces.clear();
    assert(shell.on_start(context));
    shell.poll_watch_face();
    assert(shell.is_watch_face() && !shell.home_gesture_state_->watch_face_available.load());
    assert(shell.select_watch_face(GestureIntent::WatchFaceSelect));
    assert(!shell.watch_face_selection_.selecting() && !shell.confirm_watch_face_selection());
    assert(context.g.texts.at("/watch_face/diagnostic").find("unavailable") != std::string::npos);
    assert(shell.on_stop(context));
}
