#pragma once
#include "espocket/brightness.hpp"
#include "assistant_capability.hpp"
#include "assistant_owner_work.hpp"
#include "espocket/assistant_delivery_lease.hpp"
#include "brookesia/system_core.hpp"
#include <functional>
#include <memory>
#include <string_view>
namespace espocket {
// Product session/entry composition around the existing AgentManager. Provider
// lifecycle, recording and playback continue to belong to their original Owners.
class AssistantRuntime {
public:
    using Dialog = esp_brookesia::system::core::MessageDialogOptions;
    using Handler = esp_brookesia::system::core::MessageDialogResultHandler;
    struct Host {
        std::function<std::expected<uint64_t,std::string>(Dialog,Handler)> show;
        std::function<void(uint64_t)> hide;
        std::function<bool()> input_available;
        std::function<void(std::string_view)> status;
        std::function<std::expected<void,std::string>(uint64_t)> register_provider;
        std::function<void()> retire_provider;
        std::function<std::expected<AssistantOwnerWork,std::string>(const CapabilityRequest &)> prepare_capability;
    };
    AssistantRuntime(semantic::Brightness &brightness, Host host);
    ~AssistantRuntime();
    std::expected<void,std::string> start();
    void stop();
    void open();
    void tick();
    void screen_off();
    bool holds_display() const;
    uint64_t session_id() const;
    std::expected<std::string,std::string> invoke_tool(std::string_view operation, std::string_view arguments);
    std::expected<std::string,std::string> invoke_tool(const CapabilityRequest &request, std::shared_ptr<AssistantDeliveryLease> lease = {});
    std::expected<std::string,std::string> dispatch(std::string_view request);
private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
};
}
