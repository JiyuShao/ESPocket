#pragma once

#include <cstddef>
#include <ctime>
#include <expected>
#include <functional>
#include <optional>
#include <span>
#include <string>
#include <string_view>

namespace espocket {

enum class WatchFaceField { Static, Hour, Minute, Second, Day, Month, Weekday, Year, AmPm, Battery, BatteryLevel };

struct WatchFaceLayer {
    std::string_view node;
    WatchFaceField field;
    unsigned divisor;
    std::span<const std::string_view> frames;
};

// Order is the conversion manifest's success sequence. GUI owns all view lifetimes.
struct WatchFaceDescriptor {
    std::string_view id;
    std::string_view name;
    std::string_view template_id;
    std::span<const WatchFaceLayer> layers;
    std::string_view selector_template_id = {};
    std::span<const WatchFaceLayer> selector_layers = {};
};

struct WatchFaceSnapshot {
    std::tm time{};
    bool time_valid = false;
    int battery = -1;
};

// Unknown values hide their dynamic layer; they never fabricate zero or 100%.
std::optional<size_t> watch_face_frame(const WatchFaceLayer &layer, const WatchFaceSnapshot &snapshot);

class WatchFaceSelection {
public:
    using Save = std::function<std::expected<void, std::string>(std::string_view)>;
    explicit WatchFaceSelection(std::span<const WatchFaceDescriptor> faces = {}) : faces_(faces) {}
    void restore(std::string_view id);
    const WatchFaceDescriptor *current() const;
    bool enter();
    void confirm() { selecting_ = false; }
    bool selecting() const { return selecting_; }
    size_t size() const { return faces_.size(); }
    // Persist before exposing the new selection. A Storage failure preserves the old face.
    std::expected<void, std::string> step(bool next, const Save &save);
    std::expected<void, std::string> select(std::string_view id, const Save &save);
private:
    std::span<const WatchFaceDescriptor> faces_;
    size_t index_ = 0;
    bool selecting_ = false;
};

} // namespace espocket
