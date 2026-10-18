#include "espocket/shell_gesture.hpp"

#include <algorithm>
#include <cmath>
#include <limits>

namespace espocket {

std::optional<uint64_t> native_pointer_access_epoch(
    const ShellGestureState &state, bool display_on, bool app_visible)
{
    if (!display_on || !app_visible || state.surface.load(std::memory_order_acquire) == ShellSurface::QuickSettings ||
        state.modal_active.load(std::memory_order_acquire) || state.keyboard_active.load(std::memory_order_acquire) ||
        state.consumed.load(std::memory_order_acquire) || state.pointer_cancel_pending.load(std::memory_order_acquire)) {
        return std::nullopt;
    }
    return state.input_epoch.load(std::memory_order_acquire);
}

void reset_shell_gesture(ShellGestureState &state, bool discard_pending)
{
    state.input_epoch.fetch_add(1, std::memory_order_acq_rel);
    state.consumed.store(true, std::memory_order_release);
    state.click_suppressed.store(true, std::memory_order_release);
    state.pointer_cancel_pending.store(false, std::memory_order_release);
    state.launcher_pull_distance.store(0, std::memory_order_release);
    state.watch_face_pressed_ms = -1;
    state.pointer_held.store(false);
    state.companion_press.store(0);
    if (discard_pending) { state.pending_gesture.store(0, std::memory_order_release); }
}

ShellGestureEvent ShellTouchTracker::sample(int32_t x, int32_t y, bool pressed, bool first)
{
    if (first) {
        start_x_ = x;
        start_y_ = y;
        direction_ = ShellGestureDirection::None;
    }
    const float dx = static_cast<float>(x) - start_x_;
    const float dy = static_cast<float>(y) - start_y_;
    const float tangent = dx == 0 ? std::numeric_limits<float>::infinity() : std::abs(dy / dx);
    auto direction = ShellGestureDirection::None;
    if (!first && tangent > geometry.direction_tan) {
        if (dy > geometry.vertical_threshold) { direction = ShellGestureDirection::Down; }
        if (dy < -geometry.vertical_threshold) { direction = ShellGestureDirection::Up; }
    } else if (!first) {
        if (dx > geometry.horizontal_threshold) { direction = ShellGestureDirection::Right; }
        if (dx < -geometry.horizontal_threshold) { direction = ShellGestureDirection::Left; }
    }
    if (direction != ShellGestureDirection::None &&
            (direction_ == ShellGestureDirection::None || !geometry.direction_lock)) {
        direction_ = direction;
    }
    return {
        .phase = first ? ShellGesturePhase::Press :
                 pressed ? ShellGesturePhase::Pressing : ShellGesturePhase::Release,
        .direction = direction_,
        .left_edge = start_x_ < geometry.horizontal_edge,
        .right_edge = geometry.width - start_x_ < geometry.horizontal_edge,
        .start_y = start_y_, .stop_y = y, .distance_px = std::hypot(dx, dy),
        .start_x = start_x_, .stop_x = x,
    };
}

void process_shell_gesture(ShellGestureState &state, const ShellGestureEvent &event,
                           const ShellGestureContext &context)
{
    if (event.phase == ShellGesturePhase::Press) state.pointer_held.store(true);
    if (event.phase == ShellGesturePhase::Release) {
        state.pointer_held.store(false);
        state.companion_press.store(0);
    }
    if (event.phase == ShellGesturePhase::Press) {
        state.consumed.store(false, std::memory_order_release);
        state.click_suppressed.store(false, std::memory_order_release);
        state.pointer_cancel_pending.store(false, std::memory_order_release);
        state.watch_face_pressed_ms = context.display_on && !context.app_visible &&
            state.surface.load() == ShellSurface::WatchFace && state.watch_face_available.load() &&
            !state.modal_active.load() && !state.keyboard_active.load() && !state.watch_face_selecting.load() ?
            event.time_ms : -1;
        state.launcher_pull_distance.store(0, std::memory_order_release);
        state.companion_press.store(0);
        if (state.watch_face_pressed_ms >= 0 && state.companion_active.load()) {
            const auto x = event.start_x, y = event.start_y;
            if (x >= state.companion_left.load() && x < state.companion_right.load() &&
                y >= state.companion_top.load() && y < state.companion_bottom.load()) state.companion_press.store(1);
            else if ((x-233)*(x-233)+(y-233)*(y-233) <= 48*48) state.companion_press.store(2);
        }
        if (!context.display_on) {
            reset_shell_gesture(state, true);
            return;
        }
        state.activity_generation.fetch_add(1, std::memory_order_acq_rel);
        if (state.modal_active.load(std::memory_order_acquire)) {
            state.pending_gesture.store(0, std::memory_order_release);
        }
        return;
    }

    if (!context.display_on) {
        reset_shell_gesture(state, true);
        return;
    }
    if (event.distance_px > 10) {
        state.companion_press.store(0);
        state.click_suppressed.store(true, std::memory_order_release);
        state.watch_face_pressed_ms = -1;
    }
    // Reserve only a top-edge pull globally. Ordinary App content keeps its
    // vertical gestures; Quick Settings is a temporary layer, not App Back.
    if (!state.consumed.load(std::memory_order_acquire)) {
        const bool quick_open = state.surface.load(std::memory_order_acquire) == ShellSurface::QuickSettings;
        const bool top_pull = event.start_y >= 0 &&
            event.start_y < state.quick_settings_top_edge.load(std::memory_order_acquire) &&
            event.direction == ShellGestureDirection::Down;
        const auto distance = state.launcher_return_threshold.load(std::memory_order_acquire);
        if ((top_pull || (quick_open && event.direction == ShellGestureDirection::Up)) &&
                event.distance_px >= distance) {
            state.input_epoch.fetch_add(1, std::memory_order_acq_rel);
            state.pointer_cancel_pending.store(true, std::memory_order_release);
            if (event.phase == ShellGesturePhase::Release &&
                    !state.consumed.exchange(true, std::memory_order_acq_rel)) {
                state.pending_gesture.store(static_cast<uint8_t>(quick_open ?
                    (top_pull ? GestureIntent::Consume : GestureIntent::CloseQuickSettings) :
                    GestureIntent::QuickSettings), std::memory_order_release);
            }
            return;
        }
        // Short samples must not let a modal consume a top-edge candidate
        // before Display has enough distance to resolve its direction.
        if (event.start_y >= 0 && event.start_y < state.quick_settings_top_edge.load() &&
                event.phase == ShellGesturePhase::Pressing &&
                (event.direction == ShellGestureDirection::None || top_pull)) return;
        // The covered App's Back, keyboard and Launcher never receive this layer's swipes.
        if (quick_open) return;
    }
    if (!context.app_visible && state.surface.load() == ShellSurface::WatchFace &&
            !state.modal_active.load() && !state.keyboard_active.load() && !state.consumed.load()) {
        GestureIntent watch_intent = GestureIntent::None;
        if (state.watch_face_selecting.load()) {
            if (event.phase == ShellGesturePhase::Release) {
                if (event.distance_px >= state.launcher_return_threshold.load()) {
                    if (event.direction == ShellGestureDirection::Left) watch_intent = GestureIntent::WatchFaceNext;
                    if (event.direction == ShellGestureDirection::Right) watch_intent = GestureIntent::WatchFacePrevious;
                } else if (!state.click_suppressed.load()) watch_intent = GestureIntent::WatchFaceConfirm;
            }
            // Selector owns ordinary swipes, including edges. Only global QS wins above.
            if (watch_intent == GestureIntent::None) return;
        } else if (event.phase == ShellGesturePhase::Pressing && state.watch_face_pressed_ms >= 0 &&
                   event.time_ms - state.watch_face_pressed_ms >= 600) {
            watch_intent = GestureIntent::WatchFaceSelect;
        }
        if (event.phase == ShellGesturePhase::Release) state.watch_face_pressed_ms = -1;
        if (watch_intent != GestureIntent::None) {
            state.companion_press.store(0);
            state.consumed.store(true);
            state.click_suppressed.store(true);
            state.input_epoch.fetch_add(1);
            state.pointer_cancel_pending.store(true);
            state.pending_gesture.store(static_cast<uint8_t>(watch_intent));
            return;
        }
        if (!state.watch_face_selecting.load() && state.companion_active.load() &&
            event.phase == ShellGesturePhase::Release && !state.click_suppressed.load() && event.distance_px <= 10) {
            const auto pet = [&state](int x, int y) {
                return x >= state.companion_left.load() && x < state.companion_right.load() &&
                    y >= state.companion_top.load() && y < state.companion_bottom.load();
            };
            const auto ball = [](int x, int y) { return (x-233)*(x-233)+(y-233)*(y-233) <= 48*48; };
            const auto action = pet(event.start_x,event.start_y) && pet(event.stop_x,event.stop_y) ? GestureIntent::CompanionPet :
                ball(event.start_x,event.start_y) && ball(event.stop_x,event.stop_y) ? GestureIntent::CompanionFeed : GestureIntent::None;
            if (action != GestureIntent::None) {
                state.consumed.store(true);
                state.click_suppressed.store(true);
                state.pending_gesture.store(static_cast<uint8_t>(action));
                return;
            }
        }
    } else state.watch_face_pressed_ms = -1;
    if (state.modal_active.load(std::memory_order_acquire)) {
        state.consumed.store(true, std::memory_order_release);
        state.pending_gesture.store(0, std::memory_order_release);
        state.launcher_pull_distance.store(0, std::memory_order_release);
        return;
    }

    if (state.consumed.load(std::memory_order_acquire)) {
        return;
    }
    const auto exit_distance_px = state.launcher_return_threshold.load(std::memory_order_acquire);
    if (state.keyboard_active.load(std::memory_order_acquire)) {
        const bool edge_back = (event.left_edge && event.direction == ShellGestureDirection::Right) ||
                               (event.right_edge && event.direction == ShellGestureDirection::Left);
        if (event.distance_px >= exit_distance_px && edge_back) {
            state.input_epoch.fetch_add(1, std::memory_order_acq_rel);
            state.pointer_cancel_pending.store(true, std::memory_order_release);
            if (event.phase == ShellGesturePhase::Release &&
                    !state.consumed.exchange(true, std::memory_order_acq_rel)) {
                state.pending_gesture.store(static_cast<uint8_t>(GestureIntent::Back), std::memory_order_release);
            }
        }
        return;
    }
    if (event.phase == ShellGesturePhase::Pressing) {
        if (!context.app_visible &&
                state.surface.load(std::memory_order_acquire) == ShellSurface::Launcher &&
                event.direction == ShellGestureDirection::Down) {
            state.launcher_pull_distance.store(
                std::max<int32_t>(0, event.stop_y - event.start_y), std::memory_order_release
            );
            if (state.launcher_pull_distance.load(std::memory_order_acquire) >= exit_distance_px) {
                state.input_epoch.fetch_add(1, std::memory_order_acq_rel);
                state.pointer_cancel_pending.store(true, std::memory_order_release);
            }
            return;
        }
    }

    if (event.phase != ShellGesturePhase::Release && event.phase != ShellGesturePhase::Pressing) {
        return;
    }
    if (event.phase == ShellGesturePhase::Release && !context.app_visible &&
            state.surface.load(std::memory_order_acquire) == ShellSurface::Launcher &&
            state.launcher_pull_distance.load(std::memory_order_acquire) >= exit_distance_px) {
        state.consumed.store(true, std::memory_order_release);
        state.pending_gesture.store(
            static_cast<uint8_t>(GestureIntent::WatchFace), std::memory_order_release
        );
        return;
    }
    if (event.phase == ShellGesturePhase::Release) {
        state.launcher_pull_distance.store(0, std::memory_order_release);
    }
    if (event.distance_px < exit_distance_px) { return; }

    const bool app_visible = context.app_visible;
    const auto surface = state.surface.load(std::memory_order_acquire);

    GestureIntent intent = GestureIntent::None;
    const bool edge_back =
        (event.left_edge &&
         event.direction == ShellGestureDirection::Right) ||
        (event.right_edge &&
         event.direction == ShellGestureDirection::Left);
    if (app_visible && edge_back && context.edge_back_enabled) {
        intent = GestureIntent::Back;
    } else if (app_visible && edge_back && context.edge_back_reserved) {
        intent = GestureIntent::Consume;
    } else if (!app_visible) {
        switch (surface) {
        case ShellSurface::WatchFace:
            if (event.direction == ShellGestureDirection::Up) {
                intent = GestureIntent::Launcher;
            } else if (event.direction == ShellGestureDirection::Down) {
                intent = GestureIntent::QuickSettings;
            } else if (event.direction == ShellGestureDirection::Right) {
                intent = GestureIntent::BatteryCard;
            } else if (event.direction == ShellGestureDirection::Left) {
                intent = GestureIntent::BrightnessCard;
            }
            break;
        case ShellSurface::BatteryCard:
            if (event.direction == ShellGestureDirection::Left) {
                intent = GestureIntent::WatchFace;
            }
            break;
        case ShellSurface::BrightnessCard:
            if (event.direction == ShellGestureDirection::Right) {
                intent = GestureIntent::WatchFace;
            }
            break;
        case ShellSurface::QuickSettings:
            if (event.direction == ShellGestureDirection::Up) {
                intent = GestureIntent::CloseQuickSettings;
            }
            break;
        case ShellSurface::Launcher:
            if (event.direction == ShellGestureDirection::Left) intent = GestureIntent::LauncherNext;
            else if (event.direction == ShellGestureDirection::Right) intent = GestureIntent::LauncherPrevious;
            else if (event.direction == ShellGestureDirection::Down) intent = GestureIntent::WatchFace;
            break;
        case ShellSurface::LeftAppCard:
            if (event.direction == ShellGestureDirection::Left) intent = GestureIntent::LeftCardIn;
            else if (event.direction == ShellGestureDirection::Right) intent = GestureIntent::BatteryCard;
            break;
        case ShellSurface::RightAppCard:
            if (event.direction == ShellGestureDirection::Right) intent = GestureIntent::RightCardIn;
            else if (event.direction == ShellGestureDirection::Left) intent = GestureIntent::BrightnessCard;
            break;
        }
    }
    if (intent == GestureIntent::None) {
        return;
    }
    state.input_epoch.fetch_add(1, std::memory_order_acq_rel);
    state.pointer_cancel_pending.store(true, std::memory_order_release);
    if (event.phase == ShellGesturePhase::Pressing) {
        return;
    }

    bool expected = false;
    if (!state.consumed.compare_exchange_strong(
                expected,
                true,
                std::memory_order_acq_rel
            )) {
        return;
    }
    state.pending_gesture.store(static_cast<uint8_t>(intent), std::memory_order_release);
}

} // namespace espocket
