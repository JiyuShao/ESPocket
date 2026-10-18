#include "shell_internal.hpp"
#include "brookesia/service_helper/media/audio.hpp"

namespace espocket {
namespace {
using Playback = esp_brookesia::service::helper::AudioPlayback;
using Timeout = esp_brookesia::service::helper::Timeout;
}

void CircularShell::set_quick_toggle(std::string_view id, std::optional<bool> active, std::string_view text)
{
    if (!context_) return;
    const auto path = "/quick_settings/" + std::string(id);
    const auto color = [this](std::string_view token) {
        char value[8];
        std::snprintf(value, sizeof(value), "#%06lx", static_cast<unsigned long>(theme_color(token)));
        return std::string(value);
    };
    const bool selected = active.value_or(false);
    const auto ink = color(selected ? "primary.on" : "text.default");
    const std::vector<esp_brookesia::gui::BindingValueUpdate> updates{
        {path, "fill", color(selected ? "primary.fill" : "surface.raised")},
        {path + "/glyph", "ink", ink}, {path + "/caption", "ink", ink},
        {path + (id == "wifi_action" ? "/wifi" : "/label"), "ink", ink},
    };
    (void)context_->gui().set_binding_values(updates);
    if (id == "mute_action") set_status_text(path + "/glyph", selected ? LV_SYMBOL_MUTE : LV_SYMBOL_VOLUME_MAX);
    set_status_text(path + (id == "wifi_action" ? "/wifi" : "/label"), std::string(text));
}

void CircularShell::refresh_quick_controls()
{
    if (!quick_settings_open()) return;
    // Mute belongs to AudioPlayback. Keep it bound only while this panel is
    // open, so the Shell cannot keep the audio pipeline alive in the background.
    if (!quick_audio_binding_.is_valid() && Playback::is_available()) {
        quick_audio_binding_ = esp_brookesia::service::ServiceManager::get_instance().bind("AudioPlayback");
        if (quick_audio_binding_.is_valid()) {
            quick_mute_connection_ = Playback::subscribe_event(Playback::EventId::MuteChanged,
                [state = callback_state_](const std::string &, const esp_brookesia::service::EventItemMap &) {
                    std::lock_guard lock(state->mutex);
                    if (state->owner) state->owner->quick_status_dirty_.store(true);
                });
        }
    }
    const auto mute = quick_audio_binding_.is_valid() ?
        Playback::call_function_sync<bool>(Playback::FunctionId::GetMute, Timeout(100)) :
        std::expected<bool, std::string>(std::unexpected("Audio unavailable"));
    set_quick_toggle("mute_action", mute ? std::optional<bool>(*mute) : std::nullopt,
                     mute ? (*mute ? "On" : "Off") : "Unavailable");
}

std::expected<void, std::string> CircularShell::toggle_mute()
{
    if (!quick_audio_binding_.is_valid()) return std::unexpected("Audio unavailable");
    const auto current = Playback::call_function_sync<bool>(Playback::FunctionId::GetMute, Timeout(100));
    if (!current) {
        set_quick_toggle("mute_action", std::nullopt, "Unavailable");
        return std::unexpected(current.error());
    }
    const auto result = Playback::call_function_sync(Playback::FunctionId::SetMute, !*current, Timeout(100));
    refresh_quick_controls(); // Render the actual Owner value, including failed writes.
    return result;
}

void CircularShell::dispatch_quick_brightness()
{
    const int value = quick_brightness_intent_.exchange(-1);
    if (!quick_settings_open()) return;
    if (quick_status_dirty_.exchange(false)) {
        refresh_wifi();
        refresh_quick_controls();
    }
    if (value < 0 || (host_.display_on && !host_.display_on())) return;
    if (!host_.brightness_set) return;
    const auto result = host_.brightness_set(value);
    report_user_activity();
    refresh_brightness();
    if (!result) set_status_text(QUICK_BRIGHTNESS_PATH, "?%");
}

void CircularShell::close_quick_controls()
{
    quick_brightness_intent_.store(-1);
    quick_status_dirty_.store(false);
    quick_mute_connection_.disconnect();
    quick_audio_binding_.release();
}
} // namespace espocket
