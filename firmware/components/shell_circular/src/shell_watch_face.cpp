#include "shell_overlay_internal.hpp"
#include "watch_face_catalog.hpp"
#include "companion_resources.hpp"

#include "brookesia/service_helper/system/storage.hpp"

namespace espocket {
namespace {
using Storage = esp_brookesia::service::helper::Storage;
constexpr char PREFERENCE_NAMESPACE[] = "espocket";
constexpr char PREFERENCE_KEY[] = "watch_face";
constexpr std::string_view FACE_HOST = "/watch_face/dial_host";
constexpr int64_t SELECTOR_TRANSITION_US = 200'000;
}

std::vector<WatchFaceDescriptor> CircularShell::watch_faces() const { return watch_face_descriptors_; }
std::string CircularShell::current_watch_face_id() const {
    const auto face = watch_face_selection_.current();
    return face ? std::string(face->id) : std::string{};
}
std::expected<uint64_t,std::string> CircularShell::request_watch_face_id(std::string_view id) {
    if (!watch_face_initialized_ || !watch_face_preference_) return std::unexpected("watch_faces_unavailable");
    if (std::ranges::none_of(watch_face_descriptors_, [&](const auto &face) { return face.id == id; })) return std::unexpected("unknown_watch_face");
    return watch_face_preference_->request(std::string(id));
}
std::optional<WatchFacePreference::Snapshot> CircularShell::observe_watch_face_selection(uint64_t version) const {
    return watch_face_preference_ ? watch_face_preference_->observe(version) : std::nullopt;
}

bool CircularShell::confirm_watch_face_selection()
{
    if (!is_watch_face() || !watch_face_selection_.selecting()) return false;
    watch_face_selection_.confirm();
    if (home_gesture_state_) {
        std::lock_guard lock(home_gesture_state_->input_mutex);
        home_gesture_state_->watch_face_selecting.store(false);
        reset_shell_gesture(*home_gesture_state_, true);
    }
    watch_face_notice_.clear();
    watch_face_second_ = -1;
    return true;
}

std::expected<void, std::string> CircularShell::select_watch_face(GestureIntent intent)
{
    if (current_surface() != ShellSurface::WatchFace ||
            (host_.app_visible && host_.app_visible()) ||
            (host_.display_on && !host_.display_on()) ||
            home_gesture_state_->modal_active.load() || home_gesture_state_->keyboard_active.load()) return {};
    std::expected<void, std::string> result;
    if (intent == GestureIntent::WatchFaceSelect) {
        (void)watch_face_selection_.enter();
    } else if (intent == GestureIntent::WatchFaceConfirm) {
        (void)confirm_watch_face_selection();
    } else {
        // Selection is staged; only an acknowledged latest preference is
        // published on this Core lane. All UI and Assistant writes share it.
        auto staged = watch_face_selection_;
        if (watch_face_preference_) if (auto pending = watch_face_preference_->latest(); pending &&
                (pending->state==WatchFacePreference::State::Pending || pending->state==WatchFacePreference::State::Succeeded))
            (void)staged.select(pending->id, [](auto) -> std::expected<void,std::string> { return {}; });
        auto next = staged.step(intent == GestureIntent::WatchFaceNext, [](auto) -> std::expected<void,std::string> { return {}; });
        if (!next || !staged.current()) result = std::unexpected("unknown_watch_face");
        else { auto accepted = request_watch_face_id(staged.current()->id); if (!accepted) result = std::unexpected(accepted.error()); }
        watch_face_notice_ = result ? "" : "Cannot save; try again";
        watch_face_notice_until_us_ = result ? 0 : esp_timer_get_time() + 3'000'000;
    }
    home_gesture_state_->watch_face_selecting.store(watch_face_selection_.selecting());
    watch_face_second_ = -1;
    report_user_activity();
    return result;
}

void CircularShell::poll_watch_face()
{
    if (!context_ || !home_gesture_state_) return;
    if (!watch_face_initialized_) {
        const auto catalog = watch_face_catalog();
        watch_face_descriptors_.assign(catalog.begin(), catalog.end());
        if (!companion_assets().empty()) watch_face_descriptors_.push_back(companion_face_descriptor());
        watch_face_selection_ = WatchFaceSelection(watch_face_descriptors_);
        std::string stored;
        // Missing key is normal. A failed read falls back to the first entry,
        // without overwriting the user's previously saved choice.
        auto entries = Storage::kv_list(PREFERENCE_NAMESPACE, 1000);
        if (entries) {
            for (const auto &entry : *entries) {
                if (entry.key != PREFERENCE_KEY) continue;
                auto value = Storage::get_key_value<std::string>(PREFERENCE_NAMESPACE, PREFERENCE_KEY, 1000);
                if (value) stored = *value;
                else ESP_LOGW(SHELL_TAG, "Watch Face restore failed: %s", value.error().c_str());
            }
        } else ESP_LOGW(SHELL_TAG, "Watch Face storage unavailable: %s", entries.error().c_str());
        watch_face_selection_.restore(stored);
        watch_face_preference_ = std::make_unique<WatchFacePreference>([](std::string id, WatchFacePreference::Completion done) {
            return Storage::save_key_value_async(PREFERENCE_NAMESPACE, PREFERENCE_KEY, id,
                [done = std::move(done)](esp_brookesia::service::FunctionResult &&result) mutable {
                    if (result.success) done({}); else done(std::unexpected(result.error_message));
                });
        });
        watch_face_published_version_ = 0;
        home_gesture_state_->watch_face_available.store(watch_face_selection_.current() != nullptr);
        watch_face_initialized_ = true;
    }
    if (watch_face_preference_) if (auto latest = watch_face_preference_->latest(); latest && latest->version != watch_face_published_version_) {
        if (latest->state == WatchFacePreference::State::Succeeded) {
            auto selected = watch_face_selection_.select(latest->id, [](auto) -> std::expected<void,std::string> { return {}; });
            if (selected) { watch_face_published_version_ = latest->version; watch_face_second_ = -1; }
        } else if (latest->state == WatchFacePreference::State::Failed || latest->state == WatchFacePreference::State::Uncertain) {
            watch_face_published_version_ = latest->version;
            watch_face_notice_ = latest->state == WatchFacePreference::State::Uncertain ? "Selection save not verified" : "Cannot save; try again"; watch_face_notice_until_us_ = esp_timer_get_time() + 3'000'000;
        }
    }
    poll_companion();
    const bool app_visible = host_.app_visible && host_.app_visible();
    if (app_visible || underlying_surface() != ShellSurface::WatchFace) {
        watch_face_selection_.confirm();
        home_gesture_state_->watch_face_selecting.store(false);
        watch_face_notice_.clear();
        watch_face_second_ = -1;
    }
    if (current_surface() != ShellSurface::WatchFace || app_visible ||
            (host_.display_on && !host_.display_on())) return;
    const auto notice = [this](std::string_view path, const std::string &text) {
        set_status_text(path, text);
        (void)context_->gui().set_binding_value(path, "hidden", text.empty() ? "true" : "false");
    };
    const auto now = std::time(nullptr);
    const auto *face = watch_face_selection_.current();
    if (!face) {
        if (watch_face_second_ == now) return;
        notice("/watch_face/diagnostic", "Watch faces unavailable");
        notice("/watch_face/selection", "");
        notice("/watch_face/selection_hint", "");
        watch_face_second_ = now;
        return;
    }
    const bool selecting = watch_face_selection_.selecting();
    const bool preview = selecting && !face->selector_template_id.empty();
    const auto layers = preview ? face->selector_layers : face->layers;
    const auto view_id = "dial_" + std::string(face->id) + (selecting ? "_selector" : "");
    const auto path = std::string(FACE_HOST) + "/" + view_id;
    if (watch_face_view_id_ != view_id) {
        if (watch_face_second_ == now) return; // Failed mount/destruction retries at most once per second.
        const bool transition = selecting || !watch_face_view_id_.empty();
        // Retire before creating: failed destruction cannot strand an untracked
        // replacement view or cause duplicate IDs on the next switch.
        if (!watch_face_view_id_.empty()) {
            if (!context_->gui().destroy_view(std::string(FACE_HOST) + "/" + watch_face_view_id_)) {
                notice("/watch_face/diagnostic", "Watch face could not switch");
                watch_face_second_ = now;
                return;
            }
            watch_face_view_id_.clear();
        }
        auto created = context_->gui().create_view(preview ? face->selector_template_id : face->template_id, FACE_HOST, view_id);
        if (!created) {
            notice("/watch_face/diagnostic", "Watch face could not open");
            ESP_LOGW(SHELL_TAG, "Watch Face mount failed: %s", created.error().c_str());
            watch_face_second_ = now; // Retry once per second, not on every Owner tick.
            return;
        }
        watch_face_view_id_ = view_id;
        companion_bindings_.clear();
        watch_face_frames_.assign(layers.size(), {});
        watch_face_transition_started_us_ = esp_timer_get_time() - (transition ? 0 : SELECTOR_TRANSITION_US);
        watch_face_applied_opacity_ = -1;
        watch_face_retry_at_us_ = 0;
    }
    const auto now_us = esp_timer_get_time();
    if (face->id == "pokemon_companions") render_companion(path, selecting, now_us);
    if (!watch_face_notice_.empty() && now_us >= watch_face_notice_until_us_) {
        watch_face_notice_.clear();
        watch_face_second_ = -1;
    }
    const auto elapsed = std::clamp<int64_t>(now_us - watch_face_transition_started_us_, 0, SELECTOR_TRANSITION_US);
    const int remaining = 255 - elapsed * 255 / SELECTOR_TRANSITION_US;
    watch_face_opacity_ = 255 - remaining * remaining * remaining / (255 * 255);
    if (now_us < watch_face_retry_at_us_ ||
            (!watch_face_retry_at_us_ && watch_face_second_ == now &&
             watch_face_applied_opacity_ == watch_face_opacity_)) return;
    if (watch_face_second_ != now) {
    // Selector assets are already baked at 312px. Keep native-size drawing:
    // scaling the whole live subtree adds a costly intermediate render.
    (void)context_->gui().set_binding_value(FACE_HOST, "preview_y", selecting ? "-24dp" : "0dp");
    }
    WatchFaceSnapshot snapshot;
    localtime_r(&now, &snapshot.time);
    snapshot.time_valid = watch_face_time_synced_.load();
    snapshot.battery = watch_face_battery_.load();
    // Frames and visibility form one snapshot. The binding API coalesces it on
    // the GUI owner; ordered SetViewSrc has a separate finite FIFO and can be
    // full during a many-layer mount. Never use that FIFO as a frame transport.
    std::vector<esp_brookesia::gui::BindingValueUpdate> updates;
    auto next_frames = watch_face_frames_;
    if (watch_face_applied_opacity_ != watch_face_opacity_) {
        updates.push_back({path + "/backdrop", "opacity", std::to_string(watch_face_opacity_)});
    }
    size_t index = 0;
    for (const auto &layer : layers) {
        const auto node = path + "/" + std::string(layer.node);
        const auto frame = watch_face_frame(layer, snapshot);
        if (watch_face_applied_opacity_ != watch_face_opacity_) {
            updates.push_back({node, "opacity", std::to_string(watch_face_opacity_)});
        }
        auto &cached = next_frames[index++];
        if (cached.valid && cached.frame == frame) continue;
        if (frame) updates.push_back({node, "frame", std::string(layer.frames[*frame])});
        if (!cached.valid || cached.frame.has_value() != frame.has_value()) {
            updates.push_back({node, "hidden", frame ? "false" : "true"});
        }
        cached = {.valid = true, .frame = frame};
    }
    const auto submitted = updates.empty() ? std::expected<void, std::string>{} :
        context_->gui().set_binding_values(updates);
    if (submitted) {
        watch_face_frames_ = std::move(next_frames);
        watch_face_applied_opacity_ = watch_face_opacity_;
        watch_face_retry_at_us_ = 0;
    } else {
        ESP_LOGW(SHELL_TAG, "Watch Face snapshot deferred: face=%.*s, %s",
                 static_cast<int>(face->id.size()), face->id.data(), submitted.error().c_str());
        watch_face_retry_at_us_ = now_us + 1'000'000;
    }
    std::string feedback;
    if (!submitted) {
        feedback = "Display busy; retrying";
    } else if (!watch_face_notice_.empty()) {
        feedback = watch_face_notice_;
    } else if (face->id != "pokemon_companions") {
        if (!snapshot.time_valid) feedback = "--:--";
        if (snapshot.battery < 0 || snapshot.battery > 100) {
            if (!feedback.empty()) feedback += "  ";
            feedback += "Battery: ?";
        }
    }
    notice("/watch_face/diagnostic", feedback);
    // Bottom feedback temporarily owns the caption area; do not overlap the face name.
    const bool show_caption = watch_face_selection_.selecting() && feedback.empty();
    notice("/watch_face/selection", show_caption ? std::string(face->name) : "");
    notice("/watch_face/selection_hint", show_caption ? "Tap to choose" : "");
    (void)context_->gui().set_binding_value("/watch_face/selection_title", "hidden", selecting ? "false" : "true");
    (void)context_->gui().set_binding_value("/watch_face/selector_backdrop", "hidden", selecting ? "false" : "true");
    watch_face_second_ = now;
}

void CircularShell::stop_watch_face()
{
    stop_companion();
    if (context_ && !watch_face_view_id_.empty()) {
        if (!context_->gui().destroy_view(std::string(FACE_HOST) + "/" + watch_face_view_id_)) {
            // Shell does not preload its DOM. Core unloads the whole document
            // after on_stop, including a view whose explicit deletion failed.
            ESP_LOGW(SHELL_TAG, "Watch Face cleanup deferred to Core document unload");
        }
    }
    watch_face_view_id_.clear();
    watch_face_frames_.clear();
    watch_face_notice_.clear();
    watch_face_opacity_ = 255;
    watch_face_applied_opacity_ = -1;
    watch_face_transition_started_us_ = watch_face_retry_at_us_ = 0;
    watch_face_notice_until_us_ = 0;
    watch_face_preference_.reset(); watch_face_published_version_ = 0;
    watch_face_selection_ = WatchFaceSelection();
    watch_face_descriptors_.clear();
    watch_face_initialized_ = false;
    watch_face_second_ = -1;
    watch_face_time_synced_.store(false);
    watch_face_battery_.store(-1);
    if (home_gesture_state_) {
        home_gesture_state_->watch_face_available.store(false);
        home_gesture_state_->watch_face_selecting.store(false);
    }
}

} // namespace espocket
