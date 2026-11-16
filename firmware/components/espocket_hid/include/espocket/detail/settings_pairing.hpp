#pragma once
#include "espocket/mouse_endpoint.hpp"

namespace espocket::hid::detail {
// Internal System/Settings seam. Tokens describe local advertising intent, never
// connection ownership, remote acknowledgement, or permission to disconnect.
struct SettingsPairingAccess {
    static std::expected<uint64_t, Error> request(Endpoint &endpoint,
                                                 const std::string &identity = {}, bool select = false)
    { return endpoint.settings_pairing_request(identity, select); }
    static std::expected<void, Error> cancel(Endpoint &endpoint, uint64_t token)
    { return endpoint.settings_pairing_cancel(token); }
};
}
