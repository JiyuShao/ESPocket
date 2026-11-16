#include "espocket/watch_face.hpp"

#include <algorithm>
#include <optional>

namespace espocket {

void WatchFaceSelection::restore(std::string_view id)
{
    index_ = 0;
    selecting_ = false;
    for (size_t i = 0; i < faces_.size(); ++i) {
        if (faces_[i].id == id) { index_ = i; break; }
    }
}

const WatchFaceDescriptor *WatchFaceSelection::current() const
{
    return faces_.empty() ? nullptr : &faces_[index_];
}

bool WatchFaceSelection::enter()
{
    selecting_ = !faces_.empty();
    return selecting_;
}

std::expected<void, std::string> WatchFaceSelection::step(bool next, const Save &save)
{
    if (!selecting_ || faces_.empty()) return std::unexpected("Watch Face selector is unavailable");
    const size_t target = next ? (index_ + 1) % faces_.size() : (index_ + faces_.size() - 1) % faces_.size();
    if (target == index_) return {};
    if (!save) return std::unexpected("Watch Face persistence is unavailable");
    auto saved = save(faces_[target].id);
    if (!saved) return saved;
    index_ = target;
    return {};
}

std::expected<void, std::string> WatchFaceSelection::select(std::string_view id, const Save &save)
{
    const auto found = std::ranges::find(faces_, id, &WatchFaceDescriptor::id);
    if (found == faces_.end()) return std::unexpected("unknown_watch_face");
    const auto target = static_cast<size_t>(found - faces_.begin());
    if (target == index_) return {};
    if (!save) return std::unexpected("watch_face_storage_unavailable");
    if (auto saved = save(id); !saved) return saved;
    index_ = target;
    return {};
}

std::optional<size_t> watch_face_frame(const WatchFaceLayer &layer, const WatchFaceSnapshot &snapshot)
{
    if (layer.frames.empty() || layer.divisor == 0) return std::nullopt;
    if (layer.field == WatchFaceField::Static) return 0;
    const bool battery = layer.field == WatchFaceField::Battery || layer.field == WatchFaceField::BatteryLevel;
    if ((battery && (snapshot.battery < 0 || snapshot.battery > 100)) || (!battery && !snapshot.time_valid)) {
        return std::nullopt;
    }
    unsigned value = 0;
    switch (layer.field) {
    case WatchFaceField::Hour: value = snapshot.time.tm_hour; break;
    case WatchFaceField::Minute: value = snapshot.time.tm_min; break;
    case WatchFaceField::Second: value = snapshot.time.tm_sec; break;
    case WatchFaceField::Day: value = snapshot.time.tm_mday; break;
    case WatchFaceField::Month: value = snapshot.time.tm_mon + (layer.frames.size() == 12 ? 0 : 1); break;
    case WatchFaceField::Weekday: value = (snapshot.time.tm_wday + 6) % 7; break;
    case WatchFaceField::Year: value = snapshot.time.tm_year + 1900; break;
    case WatchFaceField::AmPm: value = snapshot.time.tm_hour >= 12 ? 1 : 0; break;
    case WatchFaceField::Battery: value = snapshot.battery; break;
    case WatchFaceField::BatteryLevel:
        return std::min(layer.frames.size() - 1, snapshot.battery * (layer.frames.size() - 1) / 100);
    case WatchFaceField::Static: break;
    }
    if (layer.field == WatchFaceField::Battery && layer.divisor == 100 && value < 100) return std::nullopt;
    return value / layer.divisor % layer.frames.size();
}

} // namespace espocket
