#pragma once

#include <cstdint>
#include <filesystem>
#include <fstream>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace espocket::host {

struct Reply {
    bool ok = false;
    std::string error;
    std::string body = "{}";
    uint64_t request_id = 0;
    std::string operation;
};

struct TouchPoint {
    int x = 0;
    int y = 0;
    uint64_t elapsed_ms = 0;
    bool pressed = false;
};

class Platform {
public:
    explicit Platform(std::filesystem::path evidence_root);
    ~Platform();

    Platform(const Platform&) = delete;
    Platform& operator=(const Platform&) = delete;

    Reply dispatch(std::string_view line);
    bool stopped() const { return stopped_; }
    bool failed() const { return failed_; }

private:
    struct Snapshot {
        uint64_t seq = 0;
        uint64_t state_revision = 0;
        uint64_t frame_revision = 0;
        std::string surface = "watch_face";
        bool display = true;
        std::string foreground_app_id;
        std::string page_id;
        bool can_back = false;
        bool back_pending = false;
        bool input_busy = false;
        bool navigation_available = true;
    };

    std::filesystem::path attempt_root_;
    std::ofstream commands_;
    Snapshot snapshot_;
    uint64_t now_ms_ = 0;
    uint64_t capture_id_ = 0;
    uint64_t capture_expires_at_ms_ = 0;
    std::vector<uint8_t> frame_;
    std::string frame_sha256_;
    std::vector<TouchPoint> touch_points_;
    size_t next_touch_point_ = 0;
    uint64_t touch_started_at_ms_ = 0;
    uint64_t touch_due_at_ms_ = 0;
    bool released_ = false;
    bool stopped_ = false;
    bool failed_ = false;
    bool release_failed_ = false;

    Reply fail(std::string_view error) const;
    Reply success(std::string body = "{}") const;
    Reply hello() const;
    Reply snapshot_reply();
    Reply touch(std::string_view line);
    Reply power_short();
    Reply input_tick(std::string_view line);
    Reply advance_touch();
    Reply screenshot();
    Reply screenshot_read(std::string_view line);
    Reply release();
    Reply stop();
    void write_snapshot(std::string_view name);
    void write_frame_evidence() const;
    void write_report(std::string_view status, std::string_view cleanup) const;
    static std::string json_escape(std::string_view value);
    void apply_touch_point(const TouchPoint& point);
    bool capture_valid() const;
};

} // namespace espocket::host
