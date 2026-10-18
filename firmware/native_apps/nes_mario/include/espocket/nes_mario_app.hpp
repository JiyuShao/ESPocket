#pragma once

#include <cstdint>
#include <string>

#include "brookesia/emulation_nes.hpp"
#include "brookesia/system_core.hpp"
#include "brookesia/service_manager/service/manager.hpp"
#include "espocket/mario_input.hpp"
#include "espocket/sampling_session.hpp"
#include "espocket/page_navigator.hpp"

namespace espocket {

class NesMarioApp final : public esp_brookesia::system::core::IApp {
public:
    NesMarioApp();
    ~NesMarioApp() override;

    PageDeclaration get_page_declaration() const;
    bool present_page(std::string_view from, std::string_view to) const;
    esp_brookesia::system::core::AppManifest get_manifest() const override;
    esp_brookesia::system::core::AppGuiDescriptor get_gui_descriptor() const override;

    std::expected<void, std::string> on_start(esp_brookesia::system::core::AppContext &) override;
    std::expected<void, std::string> on_stop(esp_brookesia::system::core::AppContext &) override;
    std::expected<void, std::string> on_pause(esp_brookesia::system::core::AppContext &) override;
    std::expected<void, std::string> on_resume(esp_brookesia::system::core::AppContext &) override;
    std::expected<void, std::string> on_timer(esp_brookesia::system::core::AppContext &,
        esp_brookesia::system::core::TimerId, std::string_view) override;

private:
    std::expected<void, std::string> start_emulator();
    std::expected<void, std::string> stop_emulator();
    std::expected<void, std::string> restore_gui();
    std::expected<void, std::string> update_input(uint64_t now_us);

    esp_brookesia::emulation::Nes &nes_;
    esp_brookesia::service::ServiceBinding nes_binding_;
    imu::SamplingSession imu_;
    esp_brookesia::system::core::TimerId timer_ = 0;
    uint64_t instance_ = 0;
    uint32_t last_touch_sequence_ = 0;
    uint32_t source_id_ = 0;
    bool runtime_running_ = false;
    bool runtime_paused_ = false;
    float right_mg_ = 0.0F;
    std::string output_name_;
    mario::InputMapper input_mapper_;
    mario::InputState input_;
};

} // namespace espocket
