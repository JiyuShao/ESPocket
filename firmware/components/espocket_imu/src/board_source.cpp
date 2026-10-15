#include "espocket/imu_source.hpp"
#include "sdkconfig.h"

#if CONFIG_ESP_BOARD_ESP32_S3_TOUCH_AMOLED_1_75C
#include <cmath>
#include <mutex>
#include "esp_board_periph.h"
#include "esp_timer.h"
// The locked vendor header defines M_PI unconditionally; contain that macro.
#ifdef M_PI
#undef M_PI
#endif
#include "qmi8658.h"
#undef M_PI

namespace espocket::imu {
namespace {
// Board wiring and sampling policy, isolated from application coordinates.
constexpr char bus_name[] = "i2c_master";
constexpr uint8_t sensor_address = QMI8658_ADDRESS_HIGH;

class BoardSensor {
public:
    std::mutex mutex;

    bool acquire(bool gyro)
    {
        if (leases_ == 0 && !close()) return false;
        if (leases_ == 0) {
            if (esp_board_periph_ref_handle(bus_name, &bus_) != ESP_OK) return false;
            const auto bus = static_cast<i2c_master_bus_handle_t>(bus_);
            bool ok = qmi8658_init(&device_, bus, sensor_address) == ESP_OK;
            if (ok) ok = qmi8658_enable_sensors(&device_, QMI8658_DISABLE_ALL) == ESP_OK;
            if (ok) ok = qmi8658_set_accel_range(&device_, QMI8658_ACCEL_RANGE_4G) == ESP_OK;
            if (ok) ok = qmi8658_set_accel_odr(&device_, QMI8658_ACCEL_ODR_125HZ) == ESP_OK;
            if (ok) ok = qmi8658_set_gyro_odr(&device_, QMI8658_GYRO_ODR_125HZ) == ESP_OK;
            if (!ok) { close(); return false; }
            have_tick_ = false;
        }
        const bool changed = leases_ == 0 || (gyro && gyros_ == 0);
        const uint8_t flags = QMI8658_ENABLE_ACCEL | ((gyros_ || gyro) ? QMI8658_ENABLE_GYRO : 0);
        if (qmi8658_enable_sensors(&device_, flags) != ESP_OK) {
            if (!leases_) close();
            return false;
        }
        if (changed) {
            uint8_t ticks[3]{};
            if (qmi8658_read_register(&device_, QMI8658_TIMESTAMP_L, ticks, 3) != ESP_OK) {
                if (!leases_) close();
                else qmi8658_enable_sensors(&device_, QMI8658_ENABLE_ACCEL |
                     (gyros_ ? QMI8658_ENABLE_GYRO : 0));
                return false;
            }
            priming_tick_ = ticks[0] | (static_cast<uint32_t>(ticks[1]) << 8) |
                            (static_cast<uint32_t>(ticks[2]) << 16);
            priming_ = true; have_tick_ = false;
        }
        ++leases_;
        if (gyro) ++gyros_;
        return true;
    }

    bool release(bool gyro)
    {
        if (gyro) --gyros_;
        if (--leases_ == 0) return close();
        return qmi8658_enable_sensors(&device_, QMI8658_ENABLE_ACCEL |
               (gyros_ ? QMI8658_ENABLE_GYRO : 0)) == ESP_OK;
    }

    std::expected<Sample, Error> read(bool gyro)
    {
        uint8_t status = 0;
        if (qmi8658_read_register(&device_, QMI8658_STATUS0, &status, 1) != ESP_OK)
            return std::unexpected(Error::io);
        const uint8_t required = QMI8658_ENABLE_ACCEL | (gyro ? QMI8658_ENABLE_GYRO : 0);
        if ((status & required) != required) return std::unexpected(Error::not_ready);
        uint8_t ticks[3]{};
        if (qmi8658_read_register(&device_, QMI8658_TIMESTAMP_L, ticks, 3) != ESP_OK)
            return std::unexpected(Error::io);
        const uint32_t tick = ticks[0] | (static_cast<uint32_t>(ticks[1]) << 8) |
                              (static_cast<uint32_t>(ticks[2]) << 16);
        if (priming_ && tick == priming_tick_) return std::unexpected(Error::not_ready);
        priming_ = false;
        // The sensor counter wraps at 24 bits. Equality, not ordering, detects repeats.
        if (have_tick_ && tick == last_tick_) {
            auto value = cached_;
            value.gyro_valid = gyro && value.gyro_valid;
            return value;
        }
        Sample s;
        if (qmi8658_read_accel(&device_, &s.accel_x_mg, &s.accel_y_mg, &s.accel_z_mg) != ESP_OK)
            return std::unexpected(Error::io);
        if (gyros_ && qmi8658_read_gyro(&device_, &s.gyro_x_dps, &s.gyro_y_dps, &s.gyro_z_dps) != ESP_OK)
            return std::unexpected(Error::io);
        if (!std::isfinite(s.accel_x_mg) || !std::isfinite(s.accel_y_mg) || !std::isfinite(s.accel_z_mg) ||
            !std::isfinite(s.gyro_x_dps) || !std::isfinite(s.gyro_y_dps) || !std::isfinite(s.gyro_z_dps))
            return std::unexpected(Error::invalid_sample);
        have_tick_ = true;
        last_tick_ = tick;
        s.timestamp_us = esp_timer_get_time();
        s.accel_valid = true;
        s.gyro_valid = gyros_ != 0;
        cached_ = s;
        s.gyro_valid = gyro && s.gyro_valid;
        return s;
    }

private:
    bool close()
    {
        // Keep ownership on failed detach; a later start retries cleanup before init.
        if (device_.dev_handle) {
            const bool disabled = qmi8658_enable_sensors(&device_, QMI8658_DISABLE_ALL) == ESP_OK;
            if (i2c_master_bus_rm_device(device_.dev_handle) != ESP_OK) return false;
            device_ = {};
            if (!disabled) {
                // No producer remains, but report the unconfirmed power-down.
                if (bus_ && esp_board_periph_unref_handle(bus_name) == ESP_OK) bus_ = nullptr;
                return false;
            }
        }
        if (bus_) {
            if (esp_board_periph_unref_handle(bus_name) != ESP_OK) return false;
            bus_ = nullptr;
        }
        return true;
    }
    qmi8658_dev_t device_{};
    void *bus_ = nullptr;
    unsigned leases_ = 0, gyros_ = 0;
    bool have_tick_ = false, priming_ = false;
    uint32_t priming_tick_ = 0;
    uint32_t last_tick_ = 0;
    Sample cached_{};
};

BoardSensor &sensor() { static BoardSensor value; return value; }

class BoardSource final : public Source {
public:
    explicit BoardSource(Channels channels) : gyro_(channels == Channels::acceleration_and_gyro) {}
    ~BoardSource() override { stop(); }
    std::expected<void, Error> start() override
    {
        std::lock_guard lock(sensor().mutex);
        if (started_) return paused_ ? std::unexpected(Error::paused) : std::expected<void, Error>{};
        return acquire();
    }
    std::expected<void, Error> stop() override
    {
        std::lock_guard lock(sensor().mutex);
        const bool ok = !started_ || paused_ || sensor().release(gyro_);
        started_ = paused_ = false;
        return ok ? std::expected<void, Error>{} : std::unexpected(Error::io);
    }
    std::expected<void, Error> pause() override
    {
        std::lock_guard lock(sensor().mutex);
        if (!started_ || paused_) return {};
        paused_ = true;
        return sensor().release(gyro_) ? std::expected<void, Error>{} : std::unexpected(Error::io);
    }
    std::expected<void, Error> resume() override
    {
        std::lock_guard lock(sensor().mutex);
        if (started_ && !paused_) return {};
        return acquire();
    }
    std::expected<Sample, Error> read() override
    {
        std::lock_guard lock(sensor().mutex);
        if (!started_) return std::unexpected(Error::not_started);
        if (paused_) return std::unexpected(Error::paused);
        auto value = sensor().read(gyro_);
        if (value) {
            if (value->timestamp_us == last_timestamp_) return std::unexpected(Error::not_ready);
            last_timestamp_ = value->timestamp_us;
            value->generation = generation_;
        }
        return value;
    }
private:
    std::expected<void, Error> acquire()
    {
        if (!sensor().acquire(gyro_)) return std::unexpected(Error::io);
        started_ = true; paused_ = false; ++generation_;
        last_timestamp_ = 0;
        return {};
    }
    bool gyro_ = false, started_ = false, paused_ = false;
    uint64_t generation_ = 0;
    uint64_t last_timestamp_ = 0;
};
}
std::shared_ptr<Source> create_board_source(Channels channels) { return std::make_shared<BoardSource>(channels); }
}
#else
namespace espocket::imu {
std::shared_ptr<Source> create_board_source(Channels) { return std::make_shared<UnavailableSource>(); }
}
#endif
