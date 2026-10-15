#pragma once
#include "espocket/sampling_session.hpp"
#include "brookesia/system_core.hpp"
#include "espocket/page_navigator.hpp"
#include "espocket/pinball_model.hpp"
namespace espocket {
class PinballContent;
class ShortEffect;
class PinballApp final : public esp_brookesia::system::core::IApp {
public:
    PinballApp(std::shared_ptr<imu::Source> source = imu::create_board_source()); ~PinballApp() override;
    PageDeclaration get_page_declaration() const;
    bool present_page(std::string_view from, std::string_view to) const;
    esp_brookesia::system::core::AppManifest get_manifest() const override;
    esp_brookesia::system::core::AppGuiDescriptor get_gui_descriptor() const override;
    std::expected<void, std::string> on_start(esp_brookesia::system::core::AppContext &) override;
    std::expected<void, std::string> on_stop(esp_brookesia::system::core::AppContext &) override;
    std::expected<void, std::string> on_pause(esp_brookesia::system::core::AppContext &) override;
    std::expected<void, std::string> on_resume(esp_brookesia::system::core::AppContext &) override;
    std::expected<void, std::string> on_timer(esp_brookesia::system::core::AppContext &, esp_brookesia::system::core::TimerId, std::string_view) override;
private:
    imu::SamplingSession imu_;
    pinball::Model model_;
    std::shared_ptr<PinballContent> content_;
    std::unique_ptr<ShortEffect> sound_;
    esp_brookesia::gui::NativeContentToken mount_;
    esp_brookesia::system::core::TimerId timer_ = 0;
    uint64_t instance_ = 0; int64_t last_tick_us_ = 0; bool running_ = false, has_frame_ = false; uint32_t last_sequence_ = 0;
};
}
