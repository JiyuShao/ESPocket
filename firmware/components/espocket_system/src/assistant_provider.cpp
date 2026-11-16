#include "assistant_provider.hpp"
#include "assistant_capability.hpp"
#include "brookesia/mcp_utils/mcp_utils.hpp"
#include "brookesia/service_helper/agent/xiaozhi.hpp"
#include "brookesia/service_helper/agent/manager.hpp"
#include <atomic>
#include <algorithm>
#include <chrono>
#include <condition_variable>
#include <deque>
#include <map>
#include <mutex>

namespace espocket {
namespace {
using namespace esp_brookesia;
using ServiceTimeout = service::helper::Timeout;
using XiaoZhi = service::helper::XiaoZhi;
using Manager = service::helper::AgentManager;
using Result = AssistantProvider::Result;
struct Pending {
    CapabilityRequest request;
    std::chrono::steady_clock::time_point submitted = std::chrono::steady_clock::now();
    std::mutex mutex;
    std::condition_variable completed;
    bool cancelled = false;
    std::optional<Result> result;
    void finish(Result value) {
        { std::lock_guard lock(mutex); if (!result) result = std::move(value); }
        completed.notify_all();
    }
};
struct Registration {
    const uint64_t session;
    std::mutex mutex;
    bool active = true;
    const std::shared_ptr<AssistantDeliveryLease> lease=std::make_shared<AssistantDeliveryLease>();
    std::deque<std::shared_ptr<Pending>> pending;
    explicit Registration(uint64_t identity) : session(identity) {}
    void close() {
        lease->revoke();
        std::deque<std::shared_ptr<Pending>> work;
        { std::lock_guard lock(mutex); active = false; work.swap(pending); }
        for (auto &item : work) item->finish(std::unexpected("session_ended"));
    }
};
struct ToolContext { std::shared_ptr<Registration> registration; std::string operation; };
// Registry adapts the locked SDK's plain C callback. Tokens are never pointers
// to freed objects and are never reused. A copied callback holds its lease.
std::mutex contexts_mutex;
std::map<uintptr_t, ToolContext> contexts;
uintptr_t next_context = 0;
service::FunctionResult call_tool(service::FunctionParameterMap &&parameters) {
    const auto found = parameters.find("Context");
    if (found == parameters.end() || !std::holds_alternative<service::RawBuffer>(found->second))
        return {false, "provider_context_invalid", {}};
    const auto token = reinterpret_cast<uintptr_t>(std::get<service::RawBuffer>(found->second).data_ptr);
    std::optional<ToolContext> context;
    { std::lock_guard lock(contexts_mutex);
      if (const auto item = contexts.find(token); item != contexts.end()) context = item->second; }
    if (!context) return {false, "stale_provider_registration", {}};
    const auto argument = parameters.find("arguments");
    if (parameters.size() != 2 || argument == parameters.end() || !std::holds_alternative<std::string>(argument->second))
        return {false, "invalid_arguments", {}};
    const auto &arguments = std::get<std::string>(argument->second);
    auto parsed = parse_capability_arguments(context->operation, arguments);
    if (!parsed) return {false, parsed.error(), {}};
    const auto active = Manager::call_function_sync<std::string>(Manager::FunctionId::GetActiveAgent, ServiceTimeout(500));
    if (!active || *active != "XiaoZhi") return {false, "provider_inactive", {}};
    auto request = std::make_shared<Pending>();
    request->request = std::move(*parsed);
    { std::lock_guard lock(context->registration->mutex);
      if (!context->registration->active) return {false, "session_ended", {}};
      if (context->registration->pending.size() >= 8) return {false, "busy", {}};
      context->registration->pending.push_back(request); }
    std::unique_lock lock(request->mutex);
    if (!request->completed.wait_for(lock, std::chrono::milliseconds(2500), [&] { return request->result.has_value(); })) {
        request->cancelled = true;
        return {false, "delivery_timeout_do_not_retry_automatically", {}};
    }
    const auto &result = *request->result;
    if (!result) return {false, result.error(), {}};
    return {true, "", service::FunctionValue(*result)};
}
}
struct AssistantProvider::Impl {
    std::mutex mutex;
    // Registration I/O is serialized only on the existing Assistant worker.
    // Core invalidation never waits for this mutex or a Service timeout.
    std::mutex registration_mutex;
    uint64_t epoch = 0;
    std::shared_ptr<Registration> current;
    boost::json::array tool_names;
    std::vector<uintptr_t> tokens;
    std::vector<service::EventRegistry::SignalConnection> connections;
    void retire() {
        std::shared_ptr<Registration> previous;
        std::vector<uintptr_t> retired;
        { std::lock_guard lock(mutex); ++epoch; previous = std::move(current); retired.swap(tokens); }
        if (previous) previous->close();
        { std::lock_guard lock(contexts_mutex); for (auto token : retired) contexts.erase(token); }
    }
};
AssistantProvider::AssistantProvider() : impl_(std::make_shared<Impl>()) {
    const std::weak_ptr<Impl> weak = impl_;
    auto lifecycle = [weak](const std::string &event, const service::EventItemMap &items) {
        auto state = weak.lock(); if (!state) return;
        const auto key = event == "GeneralActionTriggered" ? "Action" : "Event";
        const auto found = items.find(key);
        if (found == items.end() || !std::holds_alternative<std::string>(found->second)) return;
        const auto &value = std::get<std::string>(found->second);
        // XiaoZhi DISCONNECTED drives the real Manager Stopped boundary. A
        // switch also stops the previous Agent before replacing it. Wake/Sleep
        // stay within one connection and deliberately keep the same lease.
        if (value == "Stopped" || value == "Stop" || value == "Activate") state->retire();
    };
    impl_->connections.push_back(Manager::subscribe_event(Manager::EventId::GeneralActionTriggered, lifecycle));
    impl_->connections.push_back(Manager::subscribe_event(Manager::EventId::GeneralEventHappened, lifecycle));
}
AssistantProvider::~AssistantProvider() {
    invalidate(); for (auto &connection : impl_->connections) connection.disconnect();
}
void AssistantProvider::invalidate() { impl_->retire(); }
std::expected<void, std::string> AssistantProvider::register_tools(uint64_t session) {
    if (!session) return std::unexpected("session_inactive");
    std::lock_guard serial(impl_->registration_mutex);
    const auto active = Manager::call_function_sync<std::string>(Manager::FunctionId::GetActiveAgent, ServiceTimeout(500));
    if (!active || *active != "XiaoZhi") { invalidate(); return {}; }
    { std::lock_guard lock(impl_->mutex); if (impl_->current && impl_->current->session == session) return {}; }
    invalidate();
    uint64_t epoch;
    { std::lock_guard lock(impl_->mutex); epoch = impl_->epoch; }
    if (!impl_->tool_names.empty()) {
        auto removed = XiaoZhi::call_function_sync(XiaoZhi::FunctionId::RemoveMCP_Tools, impl_->tool_names, ServiceTimeout(1000));
        if (!removed) return std::unexpected("provider_tools_remove_failed");
        impl_->tool_names.clear();
    }
    auto registration = std::make_shared<Registration>(session);
    boost::json::array tools;
    std::vector<uintptr_t> tokens;
    auto discard = [&] {
        registration->close(); std::lock_guard lock(contexts_mutex);
        for (auto token : tokens) contexts.erase(token);
    };
    for (const auto &capability : assistant_capabilities()) {
        uintptr_t token = 0;
        { std::lock_guard lock(contexts_mutex);
          if (next_context != UINTPTR_MAX) {
              token = ++next_context; contexts.emplace(token, ToolContext{registration, std::string(capability.name)});
          } }
        if (!token) { discard(); return std::unexpected("provider_registration_exhausted"); }
        tokens.push_back(token);
        mcp_utils::CustomTool tool{
            .schema = {.name = "ESPocket." + std::string(capability.name),
                .description = std::string(capability.description) + ". Exact arguments example: " + std::string(assistant_capability_example(capability.name)) + ". arguments is a strict JSON object. Reads return Queued; poll invocation.result with {\"id\":N}. Writes require local confirmation. Never retry writes automatically.",
                .parameters = {{.name = "arguments", .description = "Exact JSON arguments for this operation", .type = service::FunctionValueType::String}},
                .require_scheduler = false,
                .return_value = service::FunctionReturnSchema{service::FunctionValueType::String, "Invocation status and observed facts"}},
            .callback = call_tool,
            .context = service::RawBuffer(reinterpret_cast<const uint8_t *>(token)),
        };
        tools.emplace_back(BROOKESIA_DESCRIBE_TO_JSON(tool));
    }
    auto registered = XiaoZhi::call_function_sync<boost::json::array>(
        XiaoZhi::FunctionId::AddMCP_ToolsWithCustomFunction, tools, ServiceTimeout(2000));
    if (!registered || registered->size() != tools.size() ||
        std::ranges::any_of(*registered, [](const auto &name) { return !name.is_string() || name.as_string().empty(); })) {
        if (registered) {
            boost::json::array added;
            for (const auto &name : *registered) if (name.is_string() && !name.as_string().empty()) added.push_back(name);
            if (!added.empty()) (void)XiaoZhi::call_function_sync(XiaoZhi::FunctionId::RemoveMCP_Tools, added, ServiceTimeout(1000));
        }
        discard(); return std::unexpected("provider_tools_registration_failed");
    }
    impl_->tool_names = std::move(*registered);
    bool publish;
    { std::lock_guard lock(impl_->mutex); publish = epoch == impl_->epoch;
      if (publish) { impl_->current = registration; impl_->tokens = std::move(tokens); } }
    if (!publish) { discard(); return std::unexpected("provider_connection_retired"); }
    return {};
}
void AssistantProvider::drain(uint64_t session, const Execute &execute) {
    std::shared_ptr<Registration> registration;
    { std::lock_guard lock(impl_->mutex); registration = impl_->current; }
    if (!registration) return;
    std::deque<std::shared_ptr<Pending>> work;
    { std::lock_guard lock(registration->mutex); work.swap(registration->pending); }
    for (auto &request : work) {
        { std::lock_guard lock(request->mutex); if (request->cancelled) continue; }
        bool active;
        { std::lock_guard lock(registration->mutex); active = registration->active; }
        if (!active || session == 0 || session != registration->session) request->finish(std::unexpected("stale_session"));
        else if (std::chrono::steady_clock::now() - request->submitted >= std::chrono::seconds(2))
            request->finish(std::unexpected("request_expired"));
        else request->finish(execute(request->request, registration->lease));
    }
}
}
