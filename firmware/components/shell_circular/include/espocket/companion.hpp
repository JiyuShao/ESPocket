#pragma once

#include <array>
#include <cstdint>
#include <span>
#include <string>
#include <string_view>

namespace espocket {

struct CompanionFrame { std::string_view image; uint32_t end_ms; };
struct CompanionAsset {
    uint16_t id;
    std::string_view name;
    uint16_t width, height;
    uint16_t mouth_x, mouth_y; // Absolute coordinates on the 466px canvas.
    std::span<const CompanionFrame> frames;
    std::span<const int16_t> pcm; // Immutable 16 kHz mono signed PCM in Flash, <=3s.
    std::span<const int16_t> feed_pcm = {}; // Empty reuses the primary recording.
};
std::span<const CompanionAsset> companion_assets();

enum class CompanionAction { Idle, Pet, Feed, Exit, Enter };
struct CompanionEnvironment {
    bool enabled = false, display_on = true, visible = false, selecting = false, pointer_held = false;
    bool time_valid = false, night = false;
    int battery = -1;
};
struct CompanionPose {
    size_t frame = 0;
    int y_offset = 0, scale = 256, opacity = 255;
    int heart_opacity = 0, heart_y = 110;
    int ball_opacity = 0;
    int berry_opacity = 0, berry_x = 138, berry_y = 216;
    unsigned day = 0;
};

// Pure Owner state. Display edges are explicit; navigation and wake never count as Off.
class Companion {
public:
    static constexpr int64_t rotation_us = 30LL * 60 * 1'000'000;
    explicit Companion(std::span<const CompanionAsset> assets = {}) : assets_(assets) {}
    const CompanionAsset *current() const;
    void restore(std::string_view saved);
    std::string saved() const;
    void tick(int64_t now_us, const CompanionEnvironment &environment);
    void display(bool on, int64_t now_us);
    bool interact(CompanionAction action, int64_t now_us, int64_t utc_seconds);
    bool voice_allowed(int64_t now_us) const;
    std::span<const int16_t> voice_pcm() const;
    void voice_started(int64_t now_us) { last_voice_us_ = now_us; }
    CompanionPose pose(int64_t now_us) const;
    CompanionAction action() const { return action_; }
    bool dirty() const { return dirty_; }
    void saved_ok() { dirty_ = false; }
    bool quiet() const { return low_ || !environment_.time_valid || night_; }
    void cancel(int64_t now_us, bool screen_off = false);
private:
    void next(int64_t now_us);
    struct Record { uint16_t id = 0; int64_t first_utc = 0; unsigned day = 0; };
    std::span<const CompanionAsset> assets_;
    size_t index_ = 0;
    std::array<Record, 8> records_{};
    CompanionEnvironment environment_;
    CompanionAction action_ = CompanionAction::Idle;
    bool dirty_ = false, low_ = false, night_ = false, entry_pending_ = false, rotation_due_ = false;
    int64_t deadline_us_ = 0, started_us_ = 0, idle_started_us_ = 0;
    int64_t last_voice_us_ = -2'000'000, notice_until_us_ = 0;
    unsigned notice_day_ = 0;
};
} // namespace espocket
