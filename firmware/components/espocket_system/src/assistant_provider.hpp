#pragma once
#include <cstdint>
#include "assistant_capability.hpp"
#include "espocket/assistant_delivery_lease.hpp"
#include <expected>
#include <functional>
#include <memory>
#include <string>
#include <string_view>
namespace espocket {
// XiaoZhi MCP adapter only: fixed product tools, no Service-function export.
// Every registration captures one immutable Session and registration lifetime.
class AssistantProvider {
public:
    using Result = std::expected<std::string, std::string>;
    using Execute = std::function<Result(const CapabilityRequest &, std::shared_ptr<AssistantDeliveryLease>)>;
    AssistantProvider();
    ~AssistantProvider();
    std::expected<void, std::string> register_tools(uint64_t session);
    void invalidate();
    void drain(uint64_t session, const Execute &execute);
private:
    struct Impl;
    std::shared_ptr<Impl> impl_;
};
}
