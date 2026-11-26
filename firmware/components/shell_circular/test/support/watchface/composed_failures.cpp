#include "shell_overlay_internal.hpp"
#include "watch_face_catalog.hpp"
#include "espocket/pcm_effect.hpp"
#include "brookesia/service_helper/system/storage.hpp"
#include <stdexcept>

using namespace espocket;
using Storage = esp_brookesia::service::helper::Storage;

namespace espocket {
std::array<std::string_view, 1> extension_frames = {"0"};
std::array<WatchFaceLayer, 1> extension_layers = {{{"digit", WatchFaceField::Hour, 1, extension_frames}}};
std::vector<WatchFaceDescriptor> faces = {{"builtin", "Built-in", "watch_builtin", extension_layers}};
std::span<const WatchFaceDescriptor> watch_face_catalog() { return faces; }

enum class Failure { None, CreateNull, CreateThrow, Tick, Interact, HitRegions, Bindings, DisplayChanged };
Failure failure = Failure::None;
std::string binding_value = "ok";
std::string failure_reason;

class FakeExtension final : public WatchFaceExtension {
public:
    void tick(WatchFaceExtensionHost &, const WatchFaceExtensionFrame &) override {
        if (failure == Failure::Tick) throw std::runtime_error("tick");
    }
    void display_changed(bool, int64_t) override {
        if (failure == Failure::DisplayChanged) throw std::runtime_error("display");
    }
    std::vector<WatchFaceHitRegion> hit_regions() const override {
        if (failure == Failure::HitRegions) throw std::runtime_error("regions");
        return {{0, 0, 466, 466, 0}};
    }
    bool interact(WatchFaceExtensionHost &, unsigned, int64_t, std::time_t) override {
        if (failure == Failure::Interact) throw std::runtime_error("interact");
        return true;
    }
    std::vector<WatchFaceBinding> bindings(const WatchFaceExtensionFrame &) const override {
        if (failure == Failure::Bindings) throw std::runtime_error("bindings");
        return {{"digit", "text", binding_value}};
    }
    void failed(WatchFaceExtensionHost &, std::string_view reason, int64_t) override {
        failure_reason = reason;
    }
};

WatchFaceExtensionProvider watch_face_extension_v1()
{
    WatchFaceDescriptor descriptor{"extension", "Extension", "watch_extension", extension_layers};
    return {descriptor, "[]", nullptr, []() -> std::unique_ptr<WatchFaceExtension> {
        if (failure == Failure::CreateNull) return {};
        if (failure == Failure::CreateThrow) throw std::runtime_error("create");
        return std::make_unique<FakeExtension>();
    }, false};
}
}

static void reset_storage()
{
    Storage::stored = "extension";
    Storage::pending_saves.clear();
    Storage::fail_read = false;
    Storage::fail_write = false;
    Storage::writes = 0;
}

static void assert_failed_fallback(espocket::Failure mode)
{
    using namespace espocket;
    failure = mode;
    reset_storage();
    bool display = true;
    ShellHost host;
    host.display_on = [&] { return display; };
    host.app_visible = [] { return false; };
    esp_brookesia::system::core::AppContext context;
    CircularShell shell(1, host);
    assert(shell.on_start(context));
    shell.poll_watch_face();
    assert(shell.watch_face_extension_status() == WatchFaceExtensionStatus::Failed);
    assert(shell.current_watch_face_id() == "builtin");
    assert(Storage::pending_saves.size() == 1);
    Storage::complete_next_save();
    assert(Storage::stored == "builtin");
    shell.poll_watch_face(); // A binding failure retires the old view before rendering fallback.
    assert(context.g.texts.at("/watch_face/diagnostic").find("Watch face unavailable") != std::string::npos);
    assert(shell.on_stop(context));
}

static void assert_binding_submission_failed()
{
    using namespace espocket;
    reset_storage();
    failure = Failure::None;
    ShellHost host;
    host.display_on = [] { return true; };
    esp_brookesia::system::core::AppContext context;
    CircularShell shell(1, host);
    assert(shell.on_start(context));
    shell.poll_watch_face();
    assert(shell.watch_face_extension_status() == WatchFaceExtensionStatus::Active);
    assert(!shell.extension_bindings_.empty());
    assert(shell.home_gesture_state_->face_regions[0].right > 0);
    shell.home_gesture_state_->face_pressed_region = 1;
    shell.home_gesture_state_->face_pending_region = 1;
    shell.extension_audio_ = std::make_shared<PcmEffect>("test");
    PcmEffect::closes = 0;
    binding_value = "changed";
    context.g.fail_bindings = true;
    shell.poll_watch_face();
    assert(failure_reason == "bindings_submission_failed");
    assert(shell.watch_face_extension_status() == WatchFaceExtensionStatus::Failed);
    assert(shell.current_watch_face_id() == "builtin");
    assert(shell.extension_bindings_.empty());
    assert(PcmEffect::closes == 1);
    assert(shell.home_gesture_state_->face_regions[0] == WatchFaceHitRegion{});
    assert(shell.home_gesture_state_->face_pressed_region == 0);
    assert(shell.home_gesture_state_->face_pending_region == 0);
    assert(Storage::pending_saves.size() == 1);
    Storage::complete_next_save();
    assert(Storage::stored == "builtin");
    context.g.fail_bindings = false;
    shell.poll_watch_face();
    assert(context.g.views.contains("/watch_face/dial_host/dial_builtin"));
    assert(!context.g.views.contains("/watch_face/dial_host/dial_extension"));
    assert(shell.on_stop(context));
}

int main()
{
    using namespace espocket;
    assert_failed_fallback(Failure::CreateNull);
    assert_failed_fallback(Failure::CreateThrow);
    assert_failed_fallback(Failure::Tick);
    assert_failed_fallback(Failure::HitRegions);
    assert_failed_fallback(Failure::Bindings);
    assert_binding_submission_failed();

    reset_storage();
    failure = Failure::DisplayChanged;
    bool display = true;
    ShellHost host;
    host.display_on = [&] { return display; };
    host.app_visible = [] { return false; };
    esp_brookesia::system::core::AppContext context;
    CircularShell shell(1, host);
    assert(shell.on_start(context));
    shell.poll_watch_face();
    assert(shell.watch_face_extension_status() == WatchFaceExtensionStatus::Active);
    shell.watch_face_display_changed(false);
    assert(shell.watch_face_extension_status() == WatchFaceExtensionStatus::Failed);
    assert(shell.current_watch_face_id() == "builtin");
    assert(Storage::pending_saves.size() == 1);
    Storage::complete_next_save();
    assert(Storage::stored == "builtin");
    assert(shell.on_stop(context));

    reset_storage();
    failure = Failure::Interact;
    esp_brookesia::system::core::AppContext interact_context;
    CircularShell interact_shell(1, host);
    assert(interact_shell.on_start(interact_context));
    interact_shell.poll_watch_face();
    {
        std::lock_guard lock(interact_shell.home_gesture_state_->input_mutex);
        interact_shell.home_gesture_state_->face_pending_region = 1;
    }
    interact_shell.dispatch_watch_face_extension_tap();
    assert(interact_shell.watch_face_extension_status() == WatchFaceExtensionStatus::Failed);
    assert(interact_shell.current_watch_face_id() == "builtin");
    assert(Storage::pending_saves.size() == 1);
    Storage::complete_next_save();
    assert(Storage::stored == "builtin");
    assert(interact_shell.on_stop(interact_context));
}
