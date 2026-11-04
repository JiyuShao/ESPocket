// Real Endpoint and MouseProfile; only the BLE transport/store is controlled.
#include <cassert>
#include <chrono>
#include <iostream>
#include <thread>
#include "espocket/mouse_endpoint.hpp"
#include "mouse_profile.hpp"
#include "nimble_fake.hpp"

namespace hal = esp_brookesia::hal;
using namespace std::chrono_literals;
struct ProfileMouse final : hal::bluetooth::ble::MouseIface {
    hal::MouseProfile profile;
    bool open() override { assert(profile.register_services()); profile.begin(); return true; }
    bool close() override { profile.end(); return true; }
    auto status() const -> hal::bluetooth::ble::MouseStatus override { return profile.status(); }
    bool send(uint64_t session, const std::array<uint8_t, 4> &report) override { return profile.send(session, report); }
    bool release() override { return profile.release(); }
    bool advertise(bool pairing, const std::string &peer) override {
        if (!profile.prepare_advertising(pairing, peer)) return false;
        profile.set_advertising(true); return true;
    }
    bool disconnect() override { return profile.disconnect(); }
    auto peers() const -> std::vector<hal::bluetooth::ble::MousePeer> override { return profile.peers(); }
    bool forget(const std::string &peer) override { return profile.forget(peer); }
};
template<class F> void until(F predicate) {
    const auto deadline = std::chrono::steady_clock::now() + 1s;
    while (!predicate()) { assert(std::chrono::steady_clock::now() < deadline); std::this_thread::sleep_for(1ms); }
}
int main(int argc, char **) {
    std::cout << std::unitbuf;
    auto mouse = std::make_shared<ProfileMouse>();
    hal::test_interface = mouse;
    auto endpoint = espocket::hid::create_board_endpoint();
    connection.sec_state = {true, true}; bonds.push_back(connection.peer_id_addr);
    assert(endpoint->start());
    until([&] { return endpoint->snapshot().phase == espocket::hid::Phase::advertising; });
    // Use the production GAP state transitions, never assign ready/session.
    ble_gap_event event{}; event.type = BLE_GAP_EVENT_CONNECT; event.connect.conn_handle = 7;
    mouse->profile.gap(&event);
    event.type = BLE_GAP_EVENT_SUBSCRIBE; event.subscribe = {7, 42, 1}; mouse->profile.gap(&event);
    until([&] { return endpoint->snapshot().ready; });
    std::cout << "CONNECTED_READY\n";
    if (argc == 1) {
        notify_callback = [&](ble_gap_event *notification) {
            std::cout << "NOTIFY_TX_CALLBACK_ENTER\n";
            // Production BleEspBackend::handle_gap_event forwards all events.
            mouse->profile.gap(notification);
            std::cout << "NOTIFY_TX_CALLBACK_EXIT\n";
        };
    }
    std::cout << "SEND_ENTER\n";
    assert(endpoint->send({1, 12, 13, 0}, endpoint->snapshot().session));
    assert(notifications.size() == 2 && notifications.front()[0] == 0 && notifications.back()[0] == 1);
    std::cout << "SEND_EXIT\n";
    std::cout << "CLEAR_BUTTONS_ENTER\n";
    assert(endpoint->clear_buttons() == espocket::hid::ReleaseResult::queued);
    assert(notifications.back()[0] == 0);
    std::cout << "CLEAR_BUTTONS_EXIT\n";
    assert(endpoint->stop());
    std::cout << "STOP_COMPLETE\n";
}
