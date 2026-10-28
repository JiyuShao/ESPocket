#pragma once
#include "assistant_capability.hpp"
#include <expected>
#include <functional>
#include <optional>
#include <variant>
#include <vector>

namespace espocket {
enum class AssistantOutcome { Accepted, Succeeded, Failed, Cancelled, Uncertain };
struct DeviceFacts {
    uint64_t sampled_at_ms; bool display_on; uint32_t timeout_seconds; std::string name, firmware_version;
    std::optional<double> battery_percent{}; std::optional<bool> battery_present{}, battery_low{}, battery_critical{};
    std::optional<bool> network_ready{}, internet_ready{};
};
struct BrightnessFacts { double percent; };
struct AudioFacts { double volume_percent; bool muted; };
struct PlaybackStopFacts {};
struct DisplayFacts { bool display_on; };
struct TimeoutFacts { uint32_t seconds; };
struct NameFacts { std::string name; };
struct TimeZoneFacts { std::string timezone; };
struct PreferencesFacts {
    std::string active_theme, active_language;
    std::optional<std::string> stored_theme, stored_language;
    std::vector<std::string> languages;
};
struct AppFacts { std::string manifest_id, name; bool runtime; };
struct AppsFacts { std::vector<AppFacts> apps; };
struct NavigationFacts { std::string surface, foreground_app_id, page_id; bool can_back; };
struct ArrivalFacts { std::string target; bool arrived; };
struct WatchFaceFacts { std::string current_id; std::vector<std::pair<std::string,std::string>> faces; };
struct CardsFacts { CardConfiguration configuration; std::vector<CardKey> available; };
using AssistantFacts = std::variant<NoArguments, DeviceFacts, BrightnessFacts, AudioFacts, PlaybackStopFacts, DisplayFacts,
    TimeoutFacts, NameFacts, TimeZoneFacts, PreferencesFacts, AppsFacts, NavigationFacts,
    ArrivalFacts, WatchFaceFacts, CardsFacts>;
struct AssistantOwnerResult {
    AssistantOutcome status = AssistantOutcome::Succeeded;
    AssistantFacts facts = NoArguments{};
    std::string reason;
};
// JSON exists only at the Provider presentation seam; Owners return typed facts.
std::string encode_assistant_result(AssistantOperation operation, const AssistantOwnerResult &result);
struct AssistantOwnerWork {
    using Result = std::expected<AssistantOwnerResult,std::string>;
    // Existing single Assistant worker: only blocking Service/Storage seams.
    std::function<Result()> submit{};
    // Serialized Core: GUI/navigation/live publication, including late results.
    std::function<Result(Result)> complete{};
    // Core-only observation; absence means this result is already terminal.
    std::function<Result()> observe{};
};
}
