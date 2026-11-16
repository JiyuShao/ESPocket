#pragma once
#include <array>
#include <cstdint>
#include <expected>
#include <memory>
#include <optional>
#include <string>
#include <vector>

namespace espocket::hid {
namespace detail { struct SettingsPairingAccess; }
enum class Error { unavailable, not_started, paused, disconnected, not_ready, stale_session, invalid_report, busy, io };
struct MouseReport { uint8_t buttons = 0; int dx = 0, dy = 0, wheel = 0; };
// Report payload excludes its descriptor's ID. Boot payload has no wheel byte.
std::array<uint8_t,4> encode_mouse_report(const MouseReport &report);
std::array<uint8_t,3> encode_boot_mouse_report(const MouseReport &report);
const char *error_name(Error error);
struct Peer { std::string identity; };
enum class Phase { unavailable, starting, stopping, idle, advertising, pairing, connected, ready, paused, failed };
enum class PausePolicy { keep_connection, disconnect };
enum class ReleaseResult { queued, disconnected, not_ready, failed };
struct Snapshot {
    Phase phase = Phase::unavailable;
    uint64_t session = 0;
    bool connected = false, ready = false;
    std::optional<Peer> peer;
    std::vector<Peer> peers;
    std::optional<Error> error;
};
class Endpoint {
public:
    virtual ~Endpoint() = default;
    Endpoint() = default;
    Endpoint(const Endpoint &) = delete;
    Endpoint &operator=(const Endpoint &) = delete;
    // start/management requests are accepted asynchronously; inspect snapshot().
    virtual std::expected<void,Error> start(const std::string &preferred_peer = {}) = 0;
    virtual std::expected<void,Error> stop() = 0;
    virtual std::expected<void,Error> pause(PausePolicy = PausePolicy::keep_connection) = 0;
    virtual std::expected<void,Error> resume() = 0;
    virtual Snapshot snapshot() const = 0;
    virtual std::expected<void,Error> send(const MouseReport &, uint64_t session = 0) = 0;
    // queued is local acceptance only; it never proves host delivery.
    virtual ReleaseResult clear_buttons() = 0;
    virtual std::expected<void,Error> pair() = 0;
    virtual std::expected<void,Error> select_peer(const std::string &identity) = 0;
    virtual std::expected<void,Error> forget(const std::string &identity) = 0;
private:
    // Product System composition only; not an App capability or a second BLE Owner.
    friend struct detail::SettingsPairingAccess;
    virtual std::expected<uint64_t,Error> settings_pairing_request(const std::string &, bool)
    { return std::unexpected(Error::unavailable); }
    virtual std::expected<void,Error> settings_pairing_cancel(uint64_t)
    { return std::unexpected(Error::unavailable); }
};
class UnavailableEndpoint final : public Endpoint {
public:
    std::expected<void,Error> start(const std::string &preferred_peer = {}) override;
    std::expected<void,Error> stop() override;
    std::expected<void,Error> pause(PausePolicy = PausePolicy::keep_connection) override;
    std::expected<void,Error> resume() override;
    Snapshot snapshot() const override { return {}; }
    std::expected<void,Error> send(const MouseReport &,uint64_t = 0) override;
    ReleaseResult clear_buttons() override { return ReleaseResult::disconnected; }
    std::expected<void,Error> pair() override;
    std::expected<void,Error> select_peer(const std::string &) override;
    std::expected<void,Error> forget(const std::string &) override;
};
std::shared_ptr<Endpoint> create_board_endpoint();
}
