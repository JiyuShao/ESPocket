#pragma once
#include "espocket/imu_source.hpp"
#include <cmath>
#include <optional>
#include <utility>

namespace espocket::imu {
// App-scoped sampling: fresh finite samples, bounded retry, no replay after pause.
// Time is supplied by the caller so the same production logic is host-testable.
class SamplingSession {
public:
    explicit SamplingSession(std::shared_ptr<Source> source = create_board_source()) : source_(std::move(source)) {}
    ~SamplingSession() { stop(); }
    void start() { enabled_ = true; next_retry_us_ = 0; }
    std::expected<void, Error> stop()
    {
        enabled_ = false; available_ = false; generation_ = timestamp_ = last_progress_us_ = 0;
        if (!source_) return {};
        started_ = false;
        return source_->stop();
    }
    bool available() const { return available_; }
    std::optional<Sample> read(uint64_t now_us)
    {
        if (!enabled_ || !source_) return {};
        if (!started_) {
            if (now_us < next_retry_us_) return {};
            next_retry_us_ = now_us + retry_interval_us;
            auto result = source_->start();
            if (!result) { source_->stop(); return {}; }
            started_ = true;
            last_progress_us_ = now_us;
        }
        auto result = source_->read();
        if (!result) {
            if (result.error() == Error::not_ready) {
                no_progress(now_us);
                return {};
            }
            if (result.error() == Error::io || result.error() == Error::invalid_sample) {
                // A single failed transaction does not invalidate the lease.
                // Stop using its last sample, but let the next read recover.
                // Persistent failure shares the bounded stall recovery policy.
                available_ = false;
                no_progress(now_us);
                return {};
            }
            source_->stop(); started_ = available_ = false;
            next_retry_us_ = now_us + retry_interval_us;
            return {};
        }
        const auto &s = *result;
        if (!s.accel_valid || !s.timestamp_us || !s.generation || s.timestamp_us > now_us + max_age_us ||
            (now_us > s.timestamp_us && now_us - s.timestamp_us > max_age_us) || !std::isfinite(s.accel_x_mg) ||
            !std::isfinite(s.accel_y_mg) || !std::isfinite(s.accel_z_mg) ||
            (s.gyro_valid && (!std::isfinite(s.gyro_x_dps) || !std::isfinite(s.gyro_y_dps) || !std::isfinite(s.gyro_z_dps))))
            { available_ = false; no_progress(now_us); return {}; }
        if (s.generation < generation_ || (s.generation == generation_ && s.timestamp_us <= timestamp_)) {
            no_progress(now_us); return {};
        }
        generation_ = s.generation; timestamp_ = s.timestamp_us; available_ = true;
        last_progress_us_ = now_us;
        return s;
    }
private:
    void no_progress(uint64_t now_us)
    {
        if (now_us > timestamp_ && now_us - timestamp_ > max_age_us) available_ = false;
        if (now_us <= last_progress_us_) return;
        const auto elapsed = now_us - last_progress_us_;
        // not_ready is normal between samples. A whole retry interval without
        // progress is a stalled lease, including one that never produced data.
        if (elapsed >= retry_interval_us) {
            source_->stop(); started_ = available_ = false;
            next_retry_us_ = now_us; // next read retries; no synchronous loop
        }
    }
    static constexpr uint64_t retry_interval_us = 1000000, max_age_us = 100000;
    std::shared_ptr<Source> source_;
    uint64_t generation_ = 0, timestamp_ = 0, next_retry_us_ = 0, last_progress_us_ = 0;
    bool enabled_ = false, started_ = false, available_ = false;
};
}
