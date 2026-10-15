#include "espocket/imu_source.hpp"

namespace espocket::imu {

std::expected<void, Error> UnavailableSource::start() { return std::unexpected(Error::unavailable); }
std::expected<void, Error> UnavailableSource::stop() { return {}; }
std::expected<void, Error> UnavailableSource::pause() { return {}; }
std::expected<void, Error> UnavailableSource::resume() { return std::unexpected(Error::unavailable); }
std::expected<Sample, Error> UnavailableSource::read() { return std::unexpected(Error::unavailable); }

#ifndef ESP_PLATFORM
std::shared_ptr<Source> create_board_source(Channels) { return std::make_shared<UnavailableSource>(); }
#endif

const char *error_name(Error error)
{
    switch (error) {
    case Error::unavailable: return "unavailable";
    case Error::not_started: return "not_started";
    case Error::paused: return "paused";
    case Error::io: return "io";
    case Error::invalid_sample: return "invalid_sample";
    case Error::not_ready: return "not_ready";
    }
    return "unknown";
}

} // namespace espocket::imu
