#include "system_internal.hpp"
#include "product_settings_storage.hpp"

#include <algorithm>
#include <atomic>
#include <array>
#include <utility>

#include "brookesia/app_settings.hpp"
#include "brookesia/service_helper/network/wifi.hpp"
#include "brookesia/service_helper/system/device.hpp"
#include "brookesia/service_helper/system/storage.hpp"
#include "espocket/mouse_endpoint.hpp"
#include "espocket/detail/settings_pairing.hpp"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nvs.h"

namespace espocket {
namespace {

using Storage = esp_brookesia::service::helper::Storage;
using namespace product_settings_storage;
static_assert(sizeof(PRODUCT_NAMESPACE) <= NVS_NS_NAME_MAX_SIZE);
static_assert(sizeof(SCREEN_TIMEOUT_KEY) <= NVS_KEY_NAME_MAX_SIZE);
static_assert(sizeof(DEVICE_NAME_KEY) <= NVS_KEY_NAME_MAX_SIZE);
constexpr uint32_t DEFAULT_SCREEN_TIMEOUT_SECONDS = 30;

uint32_t clamp_timeout(uint32_t seconds)
{
    constexpr std::array<uint32_t, 6> options = {0, 15, 30, 60, 120, 300};
    return *std::min_element(options.begin(), options.end(), [seconds](uint32_t left, uint32_t right) {
        const auto left_distance = left > seconds ? left - seconds : seconds - left;
        const auto right_distance = right > seconds ? right - seconds : seconds - right;
        return left_distance < right_distance;
    });
}

std::string phase_name(hid::Phase phase)
{
    switch (phase) {
    case hid::Phase::unavailable: return "Unavailable";
    case hid::Phase::starting: return "Starting";
    case hid::Phase::stopping: return "Stopping";
    case hid::Phase::idle: return "Idle";
    case hid::Phase::advertising: return "Advertising";
    case hid::Phase::pairing: return "Pairing";
    case hid::Phase::connected: return "Connected";
    case hid::Phase::ready: return "Ready";
    case hid::Phase::paused: return "Paused";
    case hid::Phase::failed: return "Failed";
    }
    return "Unknown";
}

std::expected<void, std::string> forget_all_ble_peers(const std::shared_ptr<hid::Endpoint> &endpoint)
{
    if (!endpoint) return {};
    auto started = endpoint->start();
    if (!started) {
        if (started.error() == hid::Error::unavailable) return {};
        return std::unexpected("ble_start_failed");
    }

    hid::Snapshot state;
    for (int attempt = 0; attempt < 75; ++attempt) {
        state = endpoint->snapshot();
        if (state.phase != hid::Phase::starting && state.phase != hid::Phase::stopping) break;
        vTaskDelay(pdMS_TO_TICKS(20));
    }
    if (state.phase == hid::Phase::starting || state.phase == hid::Phase::stopping) {
        return std::unexpected("ble_reset_timeout");
    }

    for (const auto &peer : state.peers) {
        if (auto forgotten = endpoint->forget(peer.identity); !forgotten) {
            return std::unexpected("ble_forget_failed");
        }
        for (int attempt = 0; attempt < 75; ++attempt) {
            state = endpoint->snapshot();
            const bool still_present = std::any_of(
                state.peers.begin(), state.peers.end(),
                [&peer](const hid::Peer &candidate) { return candidate.identity == peer.identity; }
            );
            if (!still_present) break;
            vTaskDelay(pdMS_TO_TICKS(20));
        }
        const bool still_present = std::any_of(
            state.peers.begin(), state.peers.end(),
            [&peer](const hid::Peer &candidate) { return candidate.identity == peer.identity; }
        );
        if (still_present) return std::unexpected("ble_reset_timeout");
    }
    return {};
}

} // namespace

uint32_t System::read_screen_timeout_seconds() const
{
    return screen_timeout_seconds_.load(std::memory_order_acquire);
}

std::expected<void, std::string> System::set_screen_timeout_seconds(uint32_t seconds)
{
    seconds = clamp_timeout(seconds);
    auto result = Storage::save_key_value(PRODUCT_NAMESPACE, SCREEN_TIMEOUT_KEY, seconds, 5000);
    if (!result) return result;
    screen_timeout_seconds_.store(seconds, std::memory_order_release);
    return {};
}

std::string System::read_device_name() const
{
    {
        std::lock_guard lock(product_settings_mutex_);
        if (!device_name_.empty()) return device_name_;
    }

    using Device = esp_brookesia::service::helper::Device;
    auto binding = esp_brookesia::service::ServiceManager::get_instance().bind(Device::get_name().data());
    if (binding.is_valid() && Device::is_running()) {
        auto board_result = Device::call_function_sync<boost::json::object>(
            Device::FunctionId::GetBoardInfo,
            esp_brookesia::service::helper::Timeout(1000)
        );
        Device::BoardInfo board_info;
        if (board_result && BROOKESIA_DESCRIBE_FROM_JSON(board_result.value(), board_info)) {
            if (!board_info.name.empty()) return board_info.name;
            if (!board_info.chip.empty()) return board_info.chip;
        }
    }
    return "ESPocket";
}

std::expected<void, std::string> System::set_device_name(std::string name)
{
    if (name.empty()) return std::unexpected("device_name_empty");
    if (name.size() > 32) name.resize(32);
    auto result = Storage::save_key_value(PRODUCT_NAMESPACE, DEVICE_NAME_KEY, name, 5000);
    if (!result) return result;
    std::lock_guard lock(product_settings_mutex_);
    device_name_ = std::move(name);
    return {};
}

std::expected<void, std::string> System::reset_product_settings()
{
    auto result = Storage::erase_keys(PRODUCT_NAMESPACE, {}, 5000);
    if (!result) return result;
    result = Storage::erase_keys("app.settings", {}, 5000);
    if (!result) return result;
    auto wifi_binding = esp_brookesia::service::ServiceManager::get_instance().bind(
        esp_brookesia::service::helper::Wifi::get_name().data()
    );
    if (wifi_binding.is_valid() && esp_brookesia::service::helper::Wifi::is_running()) {
        auto wifi_reset = esp_brookesia::service::helper::Wifi::call_function_sync<void>(
            esp_brookesia::service::helper::Wifi::FunctionId::ResetData,
            esp_brookesia::service::helper::Timeout(5000)
        );
        if (!wifi_reset) return std::unexpected("wifi_reset_failed: " + wifi_reset.error());
    }
    screen_timeout_seconds_.store(DEFAULT_SCREEN_TIMEOUT_SECONDS, std::memory_order_release);
    {
        std::lock_guard lock(product_settings_mutex_);
        device_name_.clear();
        ble_selected_peer_.clear();
    }
    if (developer_mode_) {
        result = developer_mode_->set_enabled(false);
        if (!result) return result;
    }
    if (ble_endpoint_) {
        result = forget_all_ble_peers(ble_endpoint_);
        if (!result) return result;
    }
    return {};
}

esp_brookesia::app::settings::ProductSettingsBridge System::make_settings_bridge()
{
    using Bridge = esp_brookesia::app::settings::ProductSettingsBridge;
    Bridge bridge;
    bridge.screen_timeout_read = [this] { return read_screen_timeout_seconds(); };
    bridge.screen_timeout_set = [this](uint32_t seconds) { return set_screen_timeout_seconds(seconds); };
    bridge.device_name_read = [this] { return read_device_name(); };
    bridge.device_name_set = [this](std::string name) { return set_device_name(std::move(name)); };
    bridge.developer_mode_read = [this] { return developer_mode_ && developer_mode_->enabled(); };
    bridge.developer_mode_set = [this](bool enabled) -> std::expected<void, std::string> {
        if (!developer_mode_) return std::unexpected("developer_mode_unavailable");
        return developer_mode_->set_enabled(enabled);
    };
    bridge.factory_reset = [this] { return reset_product_settings(); };
    auto pairing_token = std::make_shared<std::atomic<uint64_t>>(0);
    bridge.ble_state_read = [this]() -> std::expected<esp_brookesia::app::settings::ProductBleState, std::string> {
        esp_brookesia::app::settings::ProductBleState result;
        if (!ble_endpoint_) return std::unexpected("ble_unavailable");
        auto state = ble_endpoint_->snapshot();
        result.available = state.phase != hid::Phase::unavailable;
        result.phase = state.error ? std::string("Failed: ") + hid::error_name(*state.error) : phase_name(state.phase);
        result.connected = state.connected;
        result.ready = state.ready;
        if (state.peer) {
            result.selected_peer = state.peer->identity;
            std::lock_guard lock(product_settings_mutex_);
            ble_selected_peer_ = state.peer->identity;
        } else {
            std::lock_guard lock(product_settings_mutex_);
            const bool known = std::any_of(state.peers.begin(), state.peers.end(),
                [this](const hid::Peer &peer) { return peer.identity == ble_selected_peer_; });
            if (!known && state.phase != hid::Phase::starting) ble_selected_peer_.clear();
            result.selected_peer = ble_selected_peer_;
        }
        result.advertising = state.phase == hid::Phase::advertising || state.phase == hid::Phase::pairing;
        for (const auto &peer : state.peers) {
            result.peers.push_back({peer.identity, state.peer && state.peer->identity == peer.identity});
        }
        return result;
    };
    bridge.ble_pair = [this, pairing_token]() -> std::expected<void, std::string> {
        if (!ble_endpoint_) return std::unexpected("ble_unavailable");
        auto result = hid::detail::SettingsPairingAccess::request(*ble_endpoint_);
        if (!result) return std::unexpected(std::string("ble_pair_failed: ") + hid::error_name(result.error()));
        pairing_token->store(*result);
        return {};
    };
    bridge.ble_disconnect = [this]() -> std::expected<void, std::string> {
        if (!ble_endpoint_) return std::unexpected("ble_unavailable");
        auto result = ble_endpoint_->pause(hid::PausePolicy::disconnect);
        if (!result) return std::unexpected("ble_disconnect_failed");
        return {};
    };
    bridge.ble_select_peer = [this, pairing_token](std::string identity) -> std::expected<void, std::string> {
        if (!ble_endpoint_) return std::unexpected("ble_unavailable");
        auto result = hid::detail::SettingsPairingAccess::request(*ble_endpoint_, identity, true);
        if (!result) return std::unexpected(std::string("ble_select_failed: ") + hid::error_name(result.error()));
        pairing_token->store(*result);
        {
            std::lock_guard lock(product_settings_mutex_);
            ble_selected_peer_ = std::move(identity);
        }
        return {};
    };
    bridge.ble_pairing_cancel = [this, pairing_token]() -> std::expected<void, std::string> {
        if (!ble_endpoint_) return std::unexpected("ble_unavailable");
        auto result = hid::detail::SettingsPairingAccess::cancel(*ble_endpoint_, pairing_token->load());
        if (!result) return std::unexpected(std::string("ble_cancel_failed: ") + hid::error_name(result.error()));
        return {}; // Local revocation only; actual stop-only errors remain in the Owner snapshot.
    };
    bridge.ble_forget_peer = [this](std::string identity) -> std::expected<void, std::string> {
        if (!ble_endpoint_) return std::unexpected("ble_unavailable");
        auto result = ble_endpoint_->start();
        if (!result) return std::unexpected("ble_start_failed");
        result = ble_endpoint_->forget(identity);
        if (!result) return std::unexpected("ble_forget_failed");
        // The Owner accepts asynchronously; selection is cleared only when its snapshot no longer contains the peer.
        return {};
    };
    return bridge;
}

} // namespace espocket
