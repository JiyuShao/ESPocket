#pragma once

#include <algorithm>
#include <array>
#include <cstdint>
#include <expected>
#include <string>
#include <vector>

namespace espocket {

// Presentation only. Core has already admitted the launch before this is used.
// No animation completion handler can start an App or restore the foreground.
class LaunchFeedback {
public:
    bool cleanup_pending() const { return cleanup_pending_; }
    bool active() const { return !path_.empty() || !icon_.empty(); }

    template<class Gui>
    bool close(Gui &gui)
    {
        if (!active()) return true;
        cleanup_pending_ = true; // Revoke before trying GUI cleanup.
        for (auto id : animations_) (void)gui.stop_animation(id);
        animations_.clear();
        if (!path_.empty()) {
            if (!gui.destroy_view(path_)) return false;
            path_.clear();
        }
        if (!icon_.empty() && !gui.release_preloaded_image(icon_)) return false;
        icon_.clear();
        cleanup_pending_ = false;
        return true;
    }

    template<class Gui>
    std::expected<void, std::string> show(Gui &gui, std::string_view name,
                                        std::string_view icon, std::string_view origin_path)
    {
        if (active()) {
            if (cleanup_pending_) return std::unexpected("Launch feedback cleanup pending");
            return {}; // Repeated startup reason does not restart its animations.
        }
        const auto viewport = gui.get_view_frame("/overlay");
        if (!viewport || viewport->width <= 0 || viewport->height <= 0)
            return std::unexpected("Launch feedback viewport unavailable");
        const auto width = viewport->width;
        const auto height = viewport->height;
        const auto side = std::max<int32_t>(1, std::min(width, height) * 22 / 100);
        auto origin = gui.get_view_frame(origin_path);
        if (!origin || origin->width <= 0 || origin->height <= 0) {
            origin = viewport;
            origin->x = (width - side) / 2;
            origin->y = (height - side) / 2;
            origin->width = origin->height = side;
        } else {
            // View frames are parent-relative. Convert the real icon's ancestry
            // to overlay coordinates, as the pinned Super Shell does.
            std::string parent(origin_path);
            for (;;) {
                const auto slash = parent.rfind('/');
                if (slash == std::string::npos || slash == 0) break;
                parent.resize(slash);
                if (const auto frame = gui.get_view_frame(parent)) {
                    origin->x += frame->x;
                    origin->y += frame->y;
                }
            }
        }
        path_ = "/overlay/startup_launch_" + std::to_string(++generation_);
        if (!gui.create_view("startup_launch", "/overlay", path_.substr(9))) {
            path_.clear();
            return std::unexpected("Launch feedback view unavailable");
        }
        const bool image = !icon.empty() && gui.preload_image(icon).has_value();
        if (image) icon_ = icon;
        const auto number = [](int32_t value) { return std::to_string(value); };
        std::vector<esp_brookesia::gui::BindingValueUpdate> updates{
            {path_ + "/surface", "x", number(origin->x)},
            {path_ + "/surface", "y", number(origin->y)},
            {path_ + "/surface", "width", number(origin->width)},
            {path_ + "/surface", "height", number(origin->height)},
            {path_ + "/icon_box", "x", number(origin->x)},
            {path_ + "/icon_box", "y", number(origin->y)},
            {path_ + "/icon_box", "width", number(origin->width)},
            {path_ + "/icon_box", "height", number(origin->height)},
            {path_ + "/icon_box/image", "src", image ? icon_ : ""},
            {path_ + "/icon_box/image", "hidden", image ? "false" : "true"},
            {path_ + "/icon_box/launch_fallback", "hidden", image ? "true" : "false"},
            {path_, "hidden", "false"},
        };
        if (!gui.set_text(path_ + "/title", name) || !gui.set_binding_values(updates)) {
            (void)close(gui);
            return std::unexpected("Launch feedback binding failed");
        }
        const std::array<int32_t, 8> targets{0, 0, width, height,
            (width - side) / 2, (height - side) / 2, side, side};
        const std::array properties{
            esp_brookesia::gui::AnimationProperty::X, esp_brookesia::gui::AnimationProperty::Y,
            esp_brookesia::gui::AnimationProperty::Width, esp_brookesia::gui::AnimationProperty::Height};
        std::vector<esp_brookesia::gui::BindingValueUpdate> static_updates;
        for (size_t index = 0; index < targets.size(); ++index) {
            esp_brookesia::gui::Animation animation;
            animation.property = properties[index % 4];
            animation.from_mode = esp_brookesia::gui::AnimationValueMode::Current;
            animation.to = targets[index];
            animation.duration = 180;
            auto started = gui.start_view_animation_with_id(
                path_ + (index < 4 ? "/surface" : "/icon_box"), animation);
            if (started) animations_.push_back(*started);
            else {
                auto update = updates[index];
                update.value = number(targets[index]);
                static_updates.push_back(std::move(update));
            }
        }
        // Failed animations still produce the correct final static geometry.
        if (!static_updates.empty() && !gui.set_binding_values(static_updates)) {
            (void)close(gui);
            return std::unexpected("Launch feedback fallback failed");
        }
        return {};
    }

private:
    std::string path_;
    std::string icon_;
    std::vector<esp_brookesia::gui::SubscriptionId> animations_;
    uint64_t generation_ = 0;
    bool cleanup_pending_ = false;
};

} // namespace espocket
