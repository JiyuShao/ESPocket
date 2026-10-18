#pragma once

#include <cstdint>
#include <expected>
#include <memory>
#include <string>

namespace espocket::imu {

enum class Error {
    unavailable,
    not_started,
    paused,
    io,
    invalid_sample,
    not_ready,
};

enum class Channels { acceleration, acceleration_and_gyro };

struct Sample {
    // Acceleration including gravity in milli-g; angular rate in degrees/second.
    // Axes are board coordinates: +X/+Y/+Z are fixed to the PCB, not the UI.
    float accel_x_mg = 0;
    float accel_y_mg = 0;
    float accel_z_mg = 0;
    float gyro_x_dps = 0;
    float gyro_y_dps = 0;
    float gyro_z_dps = 0;
    uint64_t timestamp_us = 0;
    uint64_t generation = 0;
    bool accel_valid = false;
    bool gyro_valid = false;
};

struct ScreenAcceleration { float right_mg, down_mg, outward_mg; };

// Mounting of create_board_source's supported Waveshare 1.75C board, with the
// display in its default orientation. Keep this PCB transform out of game math;
// raw Sample axes/units remain unchanged (including for gyro consumers).
inline ScreenAcceleration board_screen_acceleration(const Sample &sample)
{
    return {sample.accel_y_mg, sample.accel_x_mg, sample.accel_z_mg};
}

class Source {
public:
    Source() = default;
    virtual ~Source() = default;
    Source(const Source &) = delete;
    Source &operator=(const Source &) = delete;

    virtual std::expected<void, Error> start() = 0;
    virtual std::expected<void, Error> stop() = 0;
    virtual std::expected<void, Error> pause() = 0;
    virtual std::expected<void, Error> resume() = 0;
    virtual std::expected<Sample, Error> read() = 0;
};

class UnavailableSource final : public Source {
public:
    std::expected<void, Error> start() override;
    std::expected<void, Error> stop() override;
    std::expected<void, Error> pause() override;
    std::expected<void, Error> resume() override;
    std::expected<Sample, Error> read() override;
};

// Each source is an independent lease. Pausing or stopping releases its channels;
// the last lease powers down the sensor and releases the shared board bus.
// Reads are synchronous and bounded. not_ready means no new sample, not failure.
std::shared_ptr<Source> create_board_source(Channels channels = Channels::acceleration);
const char *error_name(Error error);

} // namespace espocket::imu
