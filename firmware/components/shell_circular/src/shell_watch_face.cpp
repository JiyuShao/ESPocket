#include "shell_overlay_internal.hpp"
#include "watch_face_catalog.hpp"

#include "brookesia/service_helper/system/storage.hpp"
#ifdef ESPOCKET_COMPOSED_WATCH_FACE
#include "espocket/pcm_effect.hpp"
#endif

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
WatchFaceExtensionStatus CircularShell::watch_face_extension_status() const {
#ifdef ESPOCKET_COMPOSED_WATCH_FACE
    return extension_status_;
#else
    return WatchFaceExtensionStatus::NotPresent;
#endif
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

#ifdef ESPOCKET_COMPOSED_WATCH_FACE
class CircularShell::ExtensionServices final : public WatchFaceExtensionHost {
public:
    explicit ExtensionServices(CircularShell &shell) : shell_(shell) {}
    std::expected<std::string, std::string> load(std::string_view key) override
    {
        const auto keys = Storage::kv_list(PREFERENCE_NAMESPACE, 200);
        if (!keys) return std::unexpected(keys.error());
        for (const auto &entry : *keys) {
            if (entry.key == key) return Storage::get_key_value<std::string>(PREFERENCE_NAMESPACE, std::string(key), 200);
        }
        return std::string{};
    }
    bool save(std::string_view key, std::string_view value) override
    {
        return Storage::save_key_value(PREFERENCE_NAMESPACE, std::string(key), std::string(value), 200).has_value();
    }
    bool play(std::span<const int16_t> pcm) override
    {
        try {
            if (!shell_.extension_audio_) shell_.extension_audio_ = std::make_shared<PcmEffect>("espocket.shell.watch_face");
            return shell_.extension_audio_->play(pcm);
        } catch (...) {
            shell_.extension_audio_.reset();
            return false;
        }
    }
    void service_audio(bool keep_open) override
    {
        if (!shell_.extension_audio_) return;
        if (keep_open) shell_.extension_audio_->poll();
        else shell_.extension_audio_->close();
    }
    void notice(bool save_failed) override
    {
        if (!save_failed && shell_.watch_face_notice_ != "Not saved") return;
        shell_.watch_face_notice_ = save_failed ? "Not saved" : "";
        shell_.watch_face_notice_until_us_ = save_failed ? esp_timer_get_time() + 3'000'000 : 0;
        shell_.watch_face_second_ = -1;
    }
private:
    CircularShell &shell_;
};

WatchFaceExtensionFrame CircularShell::extension_frame() const
{
    WatchFaceExtensionFrame frame;
    const auto *face = watch_face_selection_.current();
    frame.selected = face && face->id == watch_face_extension_v1().descriptor.id;
    frame.visible = frame.selected && home_gesture_state_ && current_surface() == ShellSurface::WatchFace &&
        !(host_.app_visible && host_.app_visible()) && !home_gesture_state_->modal_active.load() &&
        !home_gesture_state_->keyboard_active.load();
    frame.display_on = !host_.display_on || host_.display_on();
    frame.selecting = watch_face_selection_.selecting();
    frame.now_us = esp_timer_get_time();
    frame.utc = std::time(nullptr);
    localtime_r(&frame.utc, &frame.snapshot.time);
    frame.snapshot.time_valid = watch_face_time_synced_.load();
    frame.snapshot.battery = watch_face_battery_.load();
    if (home_gesture_state_) {
        std::lock_guard lock(home_gesture_state_->input_mutex);
        frame.pointer_held = home_gesture_state_->pointer_held.load();
        frame.pressed_region = home_gesture_state_->face_pressed_region;
    }
    return frame;
}

void CircularShell::render_watch_face_extension(std::string_view path, const WatchFaceExtensionFrame &frame)
{
    try {
        std::vector<esp_brookesia::gui::BindingValueUpdate> updates;
        for (auto &item : watch_face_extension_->bindings(frame)) {
            if (item.node.find('/') != std::string::npos) continue;
            auto full = std::string(path) + (item.node.empty() ? "" : "/" + item.node);
            const auto last = extension_bindings_.find(full + ":" + item.key);
            if (last == extension_bindings_.end() || last->second != item.value) {
                updates.push_back({std::move(full), std::move(item.key), std::move(item.value)});
            }
        }
        if (updates.empty()) return;
        if (!context_->gui().set_binding_values(updates)) {
            fail_watch_face_extension("bindings_submission_failed");
            return;
        }
        for (auto &update : updates) extension_bindings_[update.absolute_path + ":" + update.key] = std::move(update.value);
    } catch (...) {
        fail_watch_face_extension("bindings_exception");
    }
}
#endif

void CircularShell::watch_face_display_changed([[maybe_unused]] bool on)
{
#ifdef ESPOCKET_COMPOSED_WATCH_FACE
    if (watch_face_extension_ && extension_status_ == WatchFaceExtensionStatus::Active) {
        try {
            watch_face_extension_->display_changed(on, esp_timer_get_time());
        } catch (...) {
            fail_watch_face_extension("display_changed_exception");
        }
    }
    if (!on && extension_audio_) extension_audio_->close();
#endif
}

#ifdef ESPOCKET_COMPOSED_WATCH_FACE
void CircularShell::fail_watch_face_extension(std::string_view reason)
{
    if (extension_status_ == WatchFaceExtensionStatus::Failed ||
            extension_status_ == WatchFaceExtensionStatus::Unloaded) return;
    if (watch_face_extension_) {
        ExtensionServices services(*this);
        try { watch_face_extension_->failed(services, reason, esp_timer_get_time()); } catch (...) {}
    }
    extension_status_ = WatchFaceExtensionStatus::Failed;
    extension_bindings_.clear();
    if (extension_audio_) extension_audio_->close();
    if (home_gesture_state_) {
        std::lock_guard lock(home_gesture_state_->input_mutex);
        home_gesture_state_->face_regions = {};
        home_gesture_state_->face_pressed_region = home_gesture_state_->face_pending_region = 0;
    }
    if (watch_face_selection_.current() &&
            watch_face_selection_.current()->id == watch_face_extension_v1().descriptor.id) {
        auto fallback = std::ranges::find_if(watch_face_descriptors_, [](const auto &face) {
            return face.id != watch_face_extension_v1().descriptor.id;
        });
        if (fallback != watch_face_descriptors_.end()) {
            const auto fallback_id = std::string(fallback->id);
            (void)watch_face_selection_.select(fallback_id, [](auto) -> std::expected<void, std::string> { return {}; });
            if (watch_face_preference_) {
                if (auto request = watch_face_preference_->request(fallback_id); !request) {
                    watch_face_notice_ = "Watch face unavailable; using built-in face; Cannot save";
                }
            }
            if (watch_face_notice_.empty()) watch_face_notice_ = "Watch face unavailable; using built-in face";
            watch_face_notice_until_us_ = esp_timer_get_time() + 3'000'000;
            watch_face_second_ = -1;
        }
    }
}
#endif

void CircularShell::dispatch_watch_face_extension_tap()
{
#ifdef ESPOCKET_COMPOSED_WATCH_FACE
    if (!watch_face_extension_ || extension_status_ != WatchFaceExtensionStatus::Active || !context_ || !home_gesture_state_) return;
    unsigned region;
    {
        std::lock_guard lock(home_gesture_state_->input_mutex);
        region = std::exchange(home_gesture_state_->face_pending_region, 0);
    }
    const auto frame = extension_frame();
    if (!region || !frame.visible || !frame.display_on || frame.selecting) return;
    ExtensionServices services(*this);
    try {
        if (watch_face_extension_->interact(services, region, frame.now_us, frame.utc)) report_user_activity();
    } catch (...) {
        fail_watch_face_extension("interact_exception");
    }
#endif
}

void CircularShell::poll_watch_face()
{
    if (!context_ || !home_gesture_state_) return;
    if (!watch_face_initialized_) {
        const auto catalog = watch_face_catalog();
        watch_face_descriptors_.assign(catalog.begin(), catalog.end());
#ifdef ESPOCKET_COMPOSED_WATCH_FACE
        const auto extension = watch_face_extension_v1();
        watch_face_descriptors_.push_back(extension.descriptor);
#endif
        // Restore the selected face and create the preference owner before the
        // extension can fail, so every failure path can persist its fallback.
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
#ifdef ESPOCKET_COMPOSED_WATCH_FACE
        try {
            watch_face_extension_ = watch_face_extension_v1().create();
        } catch (...) {
            watch_face_extension_.reset();
        }
        // Enter the common failure path even when create() returns null or
        // throws; it owns cleanup, fallback selection, and persistence.
        extension_status_ = WatchFaceExtensionStatus::Active;
        if (!watch_face_extension_) fail_watch_face_extension("create_failed");
#endif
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
    const bool app_visible = host_.app_visible && host_.app_visible();
    if (app_visible || underlying_surface() != ShellSurface::WatchFace) {
        watch_face_selection_.confirm();
        home_gesture_state_->watch_face_selecting.store(false);
        watch_face_notice_.clear();
        watch_face_second_ = -1;
    }
#ifdef ESPOCKET_COMPOSED_WATCH_FACE
    const auto frame = extension_frame();
    if (watch_face_extension_) {
        ExtensionServices services(*this);
        if (extension_status_ == WatchFaceExtensionStatus::Active) {
            try { watch_face_extension_->tick(services, frame); }
            catch (...) { fail_watch_face_extension("tick_exception"); }
        }
        std::array<WatchFaceHitRegion, 4> regions{};
        if (extension_status_ == WatchFaceExtensionStatus::Active && frame.visible && frame.display_on && !frame.selecting) {
            try {
                const auto active = watch_face_extension_->hit_regions();
                if (active.size() <= regions.size()) std::ranges::copy(active, regions.begin());
            } catch (...) {
                fail_watch_face_extension("hit_regions_exception");
            }
        }
        std::lock_guard lock(home_gesture_state_->input_mutex);
        if (regions != home_gesture_state_->face_regions) {
            home_gesture_state_->face_regions = regions;
            home_gesture_state_->face_pressed_region = home_gesture_state_->face_pending_region = 0;
        }
    }
#endif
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
#ifdef ESPOCKET_COMPOSED_WATCH_FACE
        extension_bindings_.clear();
#endif
        watch_face_frames_.assign(layers.size(), {});
        watch_face_transition_started_us_ = esp_timer_get_time() - (transition ? 0 : SELECTOR_TRANSITION_US);
        watch_face_applied_opacity_ = -1;
        watch_face_retry_at_us_ = 0;
    }
    const auto now_us = esp_timer_get_time();
#ifdef ESPOCKET_COMPOSED_WATCH_FACE
    if (watch_face_extension_ && extension_status_ == WatchFaceExtensionStatus::Active && frame.selected) {
        render_watch_face_extension(path, frame);
        // Do not submit another snapshot for the failed view or consume the
        // second reset by fallback; the next Owner tick mounts the built-in view.
        if (extension_status_ == WatchFaceExtensionStatus::Failed) return;
    }
#endif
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
    } else if (
#ifdef ESPOCKET_COMPOSED_WATCH_FACE
        !frame.selected || !watch_face_extension_v1().provides_diagnostics
#else
        true
#endif
    ) {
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
#ifdef ESPOCKET_COMPOSED_WATCH_FACE
    if (watch_face_extension_) {
        ExtensionServices services(*this);
        try {
            if (extension_status_ != WatchFaceExtensionStatus::NotPresent &&
                    extension_status_ != WatchFaceExtensionStatus::Unloaded) {
                watch_face_extension_->unload(services, esp_timer_get_time());
            }
        } catch (...) {}
        extension_status_ = WatchFaceExtensionStatus::Unloaded;
    }
    extension_audio_.reset();
    extension_bindings_.clear();
    watch_face_extension_.reset();
#endif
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
