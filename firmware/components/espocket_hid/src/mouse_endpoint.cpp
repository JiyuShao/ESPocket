#include "espocket/mouse_endpoint.hpp"
#include <algorithm>

namespace espocket::hid {
namespace { int clamp(int value) { return std::clamp(value, -127, 127); } }

std::array<uint8_t, 4> encode_mouse_report(const MouseReport &report)
{
    return {static_cast<uint8_t>(report.buttons & 0x07), static_cast<uint8_t>(clamp(report.dx)),
            static_cast<uint8_t>(clamp(report.dy)), static_cast<uint8_t>(clamp(report.wheel))};
}

std::array<uint8_t, 3> encode_boot_mouse_report(const MouseReport &report)
{
    const auto encoded = encode_mouse_report(report);
    return {encoded[0], encoded[1], encoded[2]};
}

const char *error_name(Error error)
{
    switch (error) {
    case Error::unavailable: return "unavailable";
    case Error::not_started: return "not_started";
    case Error::paused: return "paused";
    case Error::disconnected: return "disconnected";
    case Error::not_ready: return "not_ready";
    case Error::stale_session: return "stale_session";
    case Error::busy: return "busy";
    case Error::invalid_report: return "invalid_report";
    case Error::io: return "io";
    }
    return "unknown";
}

std::expected<void, Error> UnavailableEndpoint::start(const std::string &) { return std::unexpected(Error::unavailable); }
std::expected<void, Error> UnavailableEndpoint::stop() { return {}; }
std::expected<void, Error> UnavailableEndpoint::pause(PausePolicy) { return {}; }
std::expected<void, Error> UnavailableEndpoint::resume() { return std::unexpected(Error::unavailable); }
std::expected<void, Error> UnavailableEndpoint::send(const MouseReport &,uint64_t) { return std::unexpected(Error::unavailable); }
std::expected<void, Error> UnavailableEndpoint::pair() { return std::unexpected(Error::unavailable); }
std::expected<void, Error> UnavailableEndpoint::select_peer(const std::string &) { return std::unexpected(Error::unavailable); }
std::expected<void, Error> UnavailableEndpoint::forget(const std::string &) { return std::unexpected(Error::unavailable); }
#ifndef ESP_PLATFORM
std::shared_ptr<Endpoint> create_board_endpoint() { return std::make_shared<UnavailableEndpoint>(); }
#endif
} // namespace espocket::hid
