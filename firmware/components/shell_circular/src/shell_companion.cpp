#include "shell_overlay_internal.hpp"
#include "companion_resources.hpp"
#include "espocket/pcm_effect.hpp"
#include "brookesia/service_helper/system/storage.hpp"
#include <cstdio>
#include <ctime>

namespace espocket {
namespace {
using Storage = esp_brookesia::service::helper::Storage;
constexpr char PET_KEY[] = "pet_v1";
constexpr char PET_NAMESPACE[] = "espocket";
constexpr std::string_view PET_FACE = "pokemon_companions";
}

void CircularShell::watch_face_display_changed(bool on)
{
    if (companion_initialized_) companion_.display(on, esp_timer_get_time());
    if (!on && companion_sound_) companion_sound_->close();
}

void CircularShell::poll_companion()
{
    if (!companion_initialized_) {
        companion_ = Companion(companion_assets());
        if (companion_.current()) {
            const auto keys = Storage::kv_list(PET_NAMESPACE, 200);
            if (keys) {
                for (const auto &key : *keys) if (key.key == PET_KEY) {
                    const auto stored = Storage::get_key_value<std::string>(PET_NAMESPACE, PET_KEY, 200);
                    if (stored) companion_.restore(*stored);
                    else ESP_LOGW(SHELL_TAG, "Companion state unavailable: %s", stored.error().c_str());
                }
            }
        }
        companion_initialized_ = true;
    }
    const auto now = esp_timer_get_time();
    const auto utc = std::time(nullptr);
    std::tm local{}; localtime_r(&utc, &local);
    const auto *face = watch_face_selection_.current();
    const bool selected = face && face->id == PET_FACE;
    const bool visible = selected && current_surface() == ShellSurface::WatchFace &&
        !(host_.app_visible && host_.app_visible()) && !home_gesture_state_->modal_active.load() &&
        !home_gesture_state_->keyboard_active.load();
    CompanionEnvironment environment{
        .enabled = selected, .display_on = !host_.display_on || host_.display_on(),
        .visible = visible, .selecting = watch_face_selection_.selecting(),
        .pointer_held = home_gesture_state_->pointer_held.load(),
        .time_valid = watch_face_time_synced_.load(), .night = local.tm_hour >= 22 || local.tm_hour < 7,
        .battery = watch_face_battery_.load(),
    };
    companion_.tick(now, environment);
    home_gesture_state_->companion_active.store(visible && environment.display_on && !environment.selecting);
    if (const auto *asset = companion_.current()) {
        const auto scale = std::min(150 / asset->width, 150 / asset->height);
        const int width = asset->width * scale, height = asset->height * scale;
        home_gesture_state_->companion_left.store((466 - width) / 2 - 12);
        home_gesture_state_->companion_right.store((466 - width) / 2 + width + 12);
        home_gesture_state_->companion_top.store(172 - height - 7);
        home_gesture_state_->companion_bottom.store(177);
    }
    if (companion_sound_) {
        if (!visible || !environment.display_on || environment.selecting || companion_.quiet() ||
            companion_.action() == CompanionAction::Exit || companion_.action() == CompanionAction::Enter) companion_sound_->close();
        else companion_sound_->poll();
    }
    if (companion_.dirty() && now >= companion_save_retry_us_) {
        const auto saved = Storage::save_key_value(PET_NAMESPACE, PET_KEY, companion_.saved(), 200);
        if (saved) {
            companion_.saved_ok(); companion_save_retry_us_ = 0; companion_save_failed_ = false;
            if (watch_face_notice_ == "Not saved") {
                watch_face_notice_.clear(); watch_face_second_ = -1;
            }
        }
        else {
            companion_save_retry_us_ = now + 5'000'000;
            if (!companion_save_failed_) {
                watch_face_notice_ = "Not saved";
                watch_face_notice_until_us_ = now + 3'000'000;
                watch_face_second_ = -1;
            }
            companion_save_failed_ = true;
            ESP_LOGW(SHELL_TAG, "Companion save deferred: %s", saved.error().c_str());
        }
    }
}

void CircularShell::interact_companion(GestureIntent intent)
{
    const auto *face = watch_face_selection_.current();
    if (!context_ || !home_gesture_state_ || !companion_initialized_ || !face || face->id != PET_FACE ||
        current_surface() != ShellSurface::WatchFace || watch_face_selection_.selecting() ||
        (host_.display_on && !host_.display_on()) || (host_.app_visible && host_.app_visible()) ||
        home_gesture_state_->modal_active.load() || home_gesture_state_->keyboard_active.load()) return;
    const auto now = esp_timer_get_time();
    if (!companion_.interact(intent == GestureIntent::CompanionFeed ? CompanionAction::Feed : CompanionAction::Pet,
        now, std::time(nullptr))) return;
    if (companion_.voice_allowed(now)) {
        try {
            if (!companion_sound_) companion_sound_ = std::make_shared<PcmEffect>("espocket.shell.companion");
            if (companion_sound_->play(companion_.voice_pcm())) companion_.voice_started(now);
        } catch (...) {
            // Visual feedback remains usable if the optional audio lease cannot allocate.
            companion_sound_.reset();
        }
    }
    // Only this actual user input resets idle timeout; animations never report activity.
    report_user_activity();
}

void CircularShell::render_companion(std::string_view view, bool selecting, int64_t now)
{
    const auto *asset = companion_.current();
    if (!asset || asset->frames.empty()) return;
    const auto pose = companion_.pose(now);
    const auto pressed = selecting || companion_.action() != CompanionAction::Idle ?
        0 : home_gesture_state_->companion_press.load();
    const int scale = std::min(150 / asset->width, 150 / asset->height);
    const int width = asset->width * scale, height = asset->height * scale;
    const auto path = std::string(view);
    std::vector<esp_brookesia::gui::BindingValueUpdate> updates;
    const auto bind = [&](std::string_view node, std::string_view key, std::string value) {
        const auto absolute = path + (node.empty() ? "" : "/" + std::string(node));
        const auto cache_key = absolute + ":" + std::string(key);
        const auto previous = companion_bindings_.find(cache_key);
        if (previous == companion_bindings_.end() || previous->second != value) {
            updates.push_back({absolute, std::string(key), std::move(value)});
        }
    };
    bind("", "face_zoom", selecting ? "171" : "256");
    bind("sprite", "frame", std::string(asset->frames[pose.frame].image));
    bind("sprite", "x", std::to_string((466-width)/2 + width*(256-pose.scale)/512));
    bind("sprite", "y", std::to_string(172-height + pose.y_offset + height*(256-pose.scale)/512 -
        (pressed == 1 ? 2 : 0)));
    bind("sprite", "zoom", std::to_string(scale * pose.scale));
    bind("sprite", "width", std::to_string(asset->width));
    bind("sprite", "height", std::to_string(asset->height));
    bind("sprite", "opacity", std::to_string(pose.opacity));
    bind("heart", "opacity", selecting ? "0" : std::to_string(pose.heart_opacity));
    bind("heart", "y", std::to_string(pose.heart_y));
    bind("heart_day", "opacity", !selecting && pose.day ? std::to_string(pose.heart_opacity) : "0");
    bind("heart_day", "y", std::to_string(pose.heart_y - 8));
    bind("ball_press", "opacity", selecting ? "0" : std::to_string(pressed == 2 ? 48 : pose.ball_opacity));
    bind("berry", "opacity", selecting ? "0" : std::to_string(pose.berry_opacity));
    bind("berry", "x", std::to_string(pose.berry_x));
    bind("berry", "y", std::to_string(pose.berry_y));
    bind("day", "text", !selecting && pose.day ? "Day " + std::to_string(pose.day) + " together" : "");
    bind("rest", "text", companion_.quiet() && watch_face_time_synced_.load() ? "Zz" : "");
    const auto utc = std::time(nullptr);
    std::tm time{}; localtime_r(&utc, &time);
    const bool valid = watch_face_time_synced_.load();
    static constexpr std::array months = {"Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"};
    static constexpr std::array weekdays = {"Sun","Mon","Tue","Wed","Thu","Fri","Sat"};
    char date[32]{};
    if (valid && time.tm_mon >= 0 && time.tm_mon < 12 && time.tm_wday >= 0 && time.tm_wday < 7)
        std::snprintf(date, sizeof(date), "%s %02d  %s", months[time.tm_mon], time.tm_mday, weekdays[time.tm_wday]);
    bind("date", "text", valid ? date : "Date unavailable");
    bind("unknown_time", "hidden", valid ? "true" : "false");
    bind("colon", "hidden", valid ? "false" : "true");
    const auto battery = watch_face_battery_.load();
    bind("battery", "text", battery >= 0 && battery <= 100 ? std::to_string(battery) + "%" : "--%");
    if (!updates.empty() && context_->gui().set_binding_values(updates)) {
        for (auto &update : updates)
            companion_bindings_[update.absolute_path + ":" + update.key] = std::move(update.value);
    }
}

void CircularShell::stop_companion()
{
    if (companion_sound_) companion_sound_->close();
    companion_sound_.reset();
    companion_ = Companion();
    companion_initialized_ = false;
    companion_save_failed_ = false;
    companion_save_retry_us_ = 0;
    companion_bindings_.clear();
    if (home_gesture_state_) home_gesture_state_->companion_active.store(false);
}
} // namespace espocket
