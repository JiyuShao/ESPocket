#pragma once
#include <boost/json.hpp>
#include <cstdint>
#include <expected>
#include <span>
#include <string>
#include <string_view>
#include <variant>
#include "espocket/card_registry.hpp"

namespace espocket {
// Internal product declarations shared by discovery, validation and execution.
// Neither an App-facing SDK nor authority supplied by a model.
enum class AssistantOperation {
    DeviceSnapshot, BrightnessGet, BrightnessSet, AudioSnapshot, VolumeSet, MuteSet,
    AudioStop, DisplayWake, DisplaySleep, TimeoutSet, DeviceNameSet, TimeZoneGet,
    TimeZoneSet, PreferencesGet, ThemeSet, LanguageSet, AppsList, NavigationSnapshot,
    AppLaunch, NavigationHome, NavigationBack, SettingsOpenPage, WatchFacesList,
    WatchFaceSelect, CardsGet, CardsSet, SystemRestart, InvocationResult,
};
struct NoArguments {};
struct Percent { double value; };
struct Mute { bool value; };
struct Timeout { uint32_t seconds; };
struct DeviceName { std::string value; };
struct TimeZone { std::string value; };
struct PreferenceId { std::string value; };
struct AppTarget { std::string manifest_id; };
struct SettingsPage { std::string page_id; };
struct WatchFaceId { std::string value; };
struct InvocationId { uint64_t value; };
using CapabilityArguments = std::variant<NoArguments, Percent, Mute, Timeout,
    DeviceName, TimeZone, PreferenceId, AppTarget, SettingsPage, WatchFaceId,
    CardConfiguration, InvocationId>;
struct CapabilityRequest {
    AssistantOperation operation;
    CapabilityArguments arguments;
};
struct AssistantCapability {
    std::string_view name;
    std::string_view description;
    bool confirmation;
    AssistantOperation operation;
};
std::span<const AssistantCapability> assistant_capabilities();
std::string_view capability_name(AssistantOperation operation);
std::string_view assistant_capability_example(std::string_view operation);
std::expected<CapabilityRequest, std::string> parse_capability_arguments(
    std::string_view operation, std::string_view arguments);
std::string capability_result(std::string_view operation, std::string_view status,
                              boost::json::object facts = {});
std::string capability_result(AssistantOperation operation, std::string_view status,
                              boost::json::object facts = {});
}
