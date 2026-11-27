#pragma once

#include <array>
#include <atomic>
#include <cstdint>
#include <mutex>
#include <optional>

namespace espocket {

enum class ShellSurface : uint8_t {
    WatchFace,
    BatteryCard,
    BrightnessCard,
    QuickSettings,
    Launcher,
    LeftAppCard,
    RightAppCard,
};

enum class GestureIntent : uint8_t {
    None,
    WatchFace,
    BatteryCard,
    BrightnessCard,
    QuickSettings,
    Launcher,
    Back,
    LeftCardIn,
    RightCardIn,
    Consume,
    LauncherNext,
    LauncherPrevious,
    CloseQuickSettings,
    WatchFaceSelect,
    WatchFaceNext,
    WatchFacePrevious,
    WatchFaceConfirm,
    WatchFaceExtensionTap,
};

enum class ShellGesturePhase { Press, Pressing, Release };
enum class ShellGestureDirection { None, Up, Down, Left, Right };

struct ShellGestureEvent {
    ShellGesturePhase phase = ShellGesturePhase::Press;
    ShellGestureDirection direction = ShellGestureDirection::None;
    bool left_edge = false;
    bool right_edge = false;
    int32_t start_y = 0;
    int32_t stop_y = 0;
    float distance_px = 0;
    int64_t time_ms = 0;
    int32_t start_x = 0;
    int32_t stop_x = 0;
};

struct ShellGestureContext {
    bool display_on = true;
    bool app_visible = false;
    bool edge_back_enabled = false;
    bool edge_back_reserved = false;
};

// Fixed bounds keep input admission on the Display lane independent of extension code.
struct WatchFaceHitRegion {
    int left = 0, top = 0, right = 0, bottom = 0;
    int radius = 0; // A circle centered in the rectangle when positive.
    bool operator==(const WatchFaceHitRegion &) const = default;
};

struct ShellGestureState {
    // Protected by input_mutex. Changing regions disarms a previously admitted tap.
    std::array<WatchFaceHitRegion, 4> face_regions{};
    unsigned face_pressed_region = 0, face_pending_region = 0;
    std::mutex input_mutex;
    std::atomic_bool synthetic_input_active = false;
    std::atomic_bool consumed = false;
    std::atomic_bool pointer_cancel_pending = false;
    std::atomic_bool click_suppressed = false;
    std::atomic<ShellSurface> surface = ShellSurface::WatchFace;
    std::atomic<uint8_t> pending_gesture = 0;
    std::atomic<uint32_t> activity_generation = 0;
    std::atomic<uint64_t> input_epoch = 1;
    std::atomic_bool modal_active = false;
    std::atomic_bool keyboard_active = false;
    std::atomic_bool watch_face_available = false;
    std::atomic_bool watch_face_selecting = false;
    std::atomic_bool pointer_held = false;
    // Protected by input_mutex, like the rest of a pointer sequence.
    int64_t watch_face_pressed_ms = -1;
    std::atomic<int32_t> quick_settings_top_edge = 37;
    // Launcher groups share the same content-area pull-to-Home gesture.
    std::atomic<int32_t> launcher_pull_distance = 0;
    std::atomic<int32_t> launcher_return_threshold = 100000;
};

struct ShellTouchGeometry {
    int32_t width = 0;
    int32_t horizontal_edge = 0;
    int32_t vertical_edge = 0;
    int32_t horizontal_threshold = 0;
    int32_t vertical_threshold = 0;
    float direction_tan = 1;
    bool direction_lock = true;
};

class ShellTouchTracker {
public:
    ShellTouchGeometry geometry;
    ShellGestureEvent sample(int32_t x, int32_t y, bool pressed, bool first);
private:
    int32_t start_x_ = 0;
    int32_t start_y_ = 0;
    ShellGestureDirection direction_ = ShellGestureDirection::None;
};

std::optional<uint64_t> native_pointer_access_epoch(
    const ShellGestureState &state, bool display_on, bool app_visible);

void reset_shell_gesture(ShellGestureState &state, bool discard_pending);
void process_shell_gesture(ShellGestureState &state, const ShellGestureEvent &event,
                           const ShellGestureContext &context);

} // namespace espocket
