#include "assistant_capability.hpp"
#include <algorithm>
#include <cmath>
#include <boost/json/basic_parser_impl.hpp>

namespace espocket {
namespace {
constexpr AssistantCapability CAPABILITIES[] = {
    {"device.snapshot", "Read public device and display state; no network identifiers", false, AssistantOperation::DeviceSnapshot},
    {"display.brightness.get", "Read selected display brightness", false, AssistantOperation::BrightnessGet},
    {"display.brightness.set", "Set selected display brightness; local confirmation required", true, AssistantOperation::BrightnessSet},
    {"audio.snapshot", "Read playback volume and mute; not microphone state", false, AssistantOperation::AudioSnapshot},
    {"audio.volume.set", "Set playback volume 0–100; local confirmation required", true, AssistantOperation::VolumeSet},
    {"audio.mute.set", "Set playback mute; local confirmation required", true, AssistantOperation::MuteSet},
    {"audio.stop", "Request URL/file playback stop; does not stop App/Agent Decoder streams", true, AssistantOperation::AudioStop},
    {"display.wake", "Wake display without opening microphone", true, AssistantOperation::DisplayWake},
    {"display.sleep", "Sleep display and pause Assistant voice", true, AssistantOperation::DisplaySleep},
    {"display.timeout.set", "Save timeout: 0, 15, 30, 60, 120 or 300 seconds", true, AssistantOperation::TimeoutSet},
    {"device.name.set", "Save local device name, 1–32 UTF-8 bytes; not broadcast identity", true, AssistantOperation::DeviceNameSet},
    {"time.zone.get", "Read active SNTP time zone", false, AssistantOperation::TimeZoneGet},
    {"time.zone.set", "Set one supported SNTP time zone", true, AssistantOperation::TimeZoneSet},
    {"preferences.get", "Read active GUI language/theme and supported values", false, AssistantOperation::PreferencesGet},
    {"preferences.theme.set", "Save theme preference; activation may require restart", true, AssistantOperation::ThemeSet},
    {"preferences.language.set", "Save language preference; activation may require restart", true, AssistantOperation::LanguageSet},
    {"apps.list", "List visible admitted Apps by stable manifest ID", false, AssistantOperation::AppsList},
    {"navigation.snapshot", "Read current surface and legal Back state", false, AssistantOperation::NavigationSnapshot},
    {"app.launch", "Request an admitted App start; accepted is not arrival", true, AssistantOperation::AppLaunch},
    {"navigation.home", "Request Home navigation", true, AssistantOperation::NavigationHome},
    {"navigation.back", "Request Back only when current page permits it", true, AssistantOperation::NavigationBack},
    {"settings.open_page", "Open a supported Settings page; does not modify its settings", true, AssistantOperation::SettingsOpenPage},
    {"watchfaces.list", "List installed Watch Faces and current stable ID", false, AssistantOperation::WatchFacesList},
    {"watchface.select", "Persist Watch Face by stable ID", true, AssistantOperation::WatchFaceSelect},
    {"cards.get", "Read current left/right Card configuration", false, AssistantOperation::CardsGet},
    {"cards.set", "Persist validated Card configuration", true, AssistantOperation::CardsSet},
    {"system.restart", "Request restart after local confirmation; not reboot completion", true, AssistantOperation::SystemRestart},
    {"invocation.result", "Read an Invocation result within the same Assistant Session", false, AssistantOperation::InvocationResult},
};
// One bounded SAX pass retains decoded keys until validation. A normal DOM
// parser discards duplicate keys; accepting those would change what was confirmed.
// This temporary JSON representation never leaves the Provider parsing seam.
struct ArgumentDocument {
    static constexpr size_t max_array_size = 16, max_object_size = 4,
        max_string_size = 256, max_key_size = 32;
    using Error = boost::system::error_code;
    using Text = boost::json::string_view;
    struct Frame { boost::json::value value; std::string key; };
    std::vector<Frame> stack;
    boost::json::value result;
    std::string text;
    bool reject(Error &error) { error = boost::json::error::syntax; return false; }
    bool append(boost::json::value value, Error &error) {
        if (stack.empty()) { result = std::move(value); return true; }
        auto &frame = stack.back();
        if (frame.value.is_array()) {
            frame.value.as_array().push_back(std::move(value));
        } else {
            if (frame.key.empty()) return reject(error);
            frame.value.as_object().emplace(frame.key, std::move(value));
            frame.key.clear();
        }
        return true;
    }
    bool begin(boost::json::value value, Error &error) {
        if (stack.size() == 6) return reject(error);
        stack.push_back({std::move(value), {}}); return true;
    }
    bool end(Error &error) {
        auto value = std::move(stack.back().value); stack.pop_back();
        return append(std::move(value), error);
    }
    bool on_document_begin(Error &) { return true; }
    bool on_document_end(Error &) { return true; }
    bool on_object_begin(Error &error) { return begin(boost::json::object{}, error); }
    bool on_object_end(size_t, Error &error) { return end(error); }
    bool on_key_part(Text part, size_t, Error &) { text.append(part); return true; }
    bool on_key(Text part, size_t, Error &error) {
        text.append(part);
        auto &frame = stack.back();
        if (frame.value.as_object().contains(text)) return reject(error);
        frame.key = std::move(text); text.clear(); return true;
    }
    bool on_array_begin(Error &error) { return begin(boost::json::array{}, error); }
    bool on_array_end(size_t, Error &error) { return end(error); }
    bool on_string_part(Text part, size_t, Error &) { text.append(part); return true; }
    bool on_string(Text part, size_t, Error &error) {
        text.append(part); auto value = std::move(text); text.clear();
        return append(boost::json::value(value), error);
    }
    bool on_number_part(Text, Error &) { return true; }
    bool on_int64(int64_t value, Text, Error &error) { return append(value, error); }
    bool on_uint64(uint64_t value, Text, Error &error) { return append(value, error); }
    bool on_double(double value, Text, Error &error) {
        return std::isfinite(value) ? append(value, error) : reject(error);
    }
    bool on_bool(bool value, Error &error) { return append(value, error); }
    bool on_null(Error &error) { return append(nullptr, error); }
    bool on_comment_part(Text, Error &error) { return reject(error); }
    bool on_comment(Text, Error &error) { return reject(error); }
};
bool exact(const boost::json::object &object, std::initializer_list<std::string_view> keys) {
    if (object.size() != keys.size()) return false;
    return std::ranges::all_of(keys, [&](auto key) { return object.if_contains(key); });
}
bool string(const boost::json::value &value, size_t limit) {
    return value.is_string() && !value.as_string().empty() && value.as_string().size() <= limit &&
        value.as_string().find('\0') == boost::json::string::npos;
}
}
std::span<const AssistantCapability> assistant_capabilities() { return CAPABILITIES; }
std::string_view capability_name(AssistantOperation operation) {
    const auto descriptor = std::ranges::find(CAPABILITIES, operation, &AssistantCapability::operation);
    return descriptor == std::end(CAPABILITIES) ? std::string_view{} : descriptor->name;
}
std::string_view assistant_capability_example(std::string_view operation) {
    if (operation == "display.brightness.set" || operation == "audio.volume.set") return R"({"percent":30})";
    if (operation == "audio.mute.set") return R"({"muted":true})";
    if (operation == "display.timeout.set") return R"({"seconds":30})";
    if (operation == "device.name.set") return R"({"name":"ESPocket"})";
    if (operation == "time.zone.set") return R"({"timezone":"CST-8"})";
    if (operation == "preferences.theme.set") return R"({"id":"dark"})";
    if (operation == "preferences.language.set") return R"({"id":"en"})";
    if (operation == "app.launch") return R"({"manifest_id":"espocket.app.hello"})";
    if (operation == "settings.open_page") return R"({"page_id":"settings.display"})";
    if (operation == "watchface.select") return R"({"id":"<id from watchfaces.list>"})";
    if (operation == "cards.set") return R"({"left":[{"app_id":"espocket.app.hello","card_id":"summary"}],"right":[]})";
    if (operation == "invocation.result") return R"({"id":1})";
    return "{}";
}
std::expected<CapabilityRequest, std::string> parse_capability_arguments(
    std::string_view operation, std::string_view arguments)
{
    const auto descriptor = std::ranges::find(CAPABILITIES, operation, &AssistantCapability::name);
    if (descriptor == std::end(CAPABILITIES)) return std::unexpected("unsupported_operation");
    if (arguments.empty() || arguments.size() > 2048) return std::unexpected("invalid_arguments");
    boost::json::parse_options options; options.max_depth = 6;
    boost::json::basic_parser<ArgumentDocument> parser(options);
    boost::system::error_code error;
    const auto consumed = parser.write_some(false, arguments.data(), arguments.size(), error);
    if (error || !parser.done() || consumed != arguments.size()) return std::unexpected("invalid_arguments");
    auto parsed = std::move(parser.handler().result);
    if (!parsed.is_object()) return std::unexpected("invalid_arguments");
    auto object = std::move(parsed.as_object());
    CapabilityRequest request{descriptor->operation, NoArguments{}};
    auto invalid = []() -> std::expected<CapabilityRequest, std::string> {
        return std::unexpected("invalid_arguments");
    };
    const auto text = [&](std::string_view key, size_t length) {
        return exact(object, {key}) && string(object.at(key), length);
    };
    if (operation == "display.brightness.set" || operation == "audio.volume.set") {
        if (!exact(object, {"percent"}) || !object.at("percent").is_number()) return invalid();
        const auto number = object.at("percent").to_number<double>();
        if (!std::isfinite(number) || number < 0 || number > 100) return invalid();
        request.arguments = Percent{number};
    } else if (operation == "display.timeout.set") {
        if (!exact(object, {"seconds"}) || !object.at("seconds").is_number()) return invalid();
        const auto number = object.at("seconds").to_number<double>();
        constexpr double allowed[] = {0, 15, 30, 60, 120, 300};
        if (std::ranges::find(allowed, number) == std::end(allowed)) return invalid();
        request.arguments = Timeout{static_cast<uint32_t>(number)};
    } else if (operation == "audio.mute.set") {
        if (!exact(object, {"muted"}) || !object.at("muted").is_bool()) return invalid();
        request.arguments = Mute{object.at("muted").as_bool()};
    } else if (operation == "device.name.set") {
        if (!text("name", 32)) return invalid();
        // Parser validates UTF-8. Exclude control characters and blank names.
        const auto &name = object.at("name").as_string();
        if (std::ranges::any_of(name, [](unsigned char c) { return c < 32 || c == 127; }) ||
            std::ranges::all_of(name, [](char c) { return c == ' '; })) return invalid();
        request.arguments = DeviceName{std::string(name)};
    } else if (operation == "app.launch") {
        if (!text("manifest_id", 128)) return invalid();
        request.arguments = AppTarget{std::string(object.at("manifest_id").as_string())};
    } else if (operation == "settings.open_page") {
        if (!text("page_id", 64)) return invalid();
        request.arguments = SettingsPage{std::string(object.at("page_id").as_string())};
    } else if (operation == "watchface.select") {
        if (!text("id", 64)) return invalid();
        request.arguments = WatchFaceId{std::string(object.at("id").as_string())};
    } else if (operation == "time.zone.set") {
        if (!text("timezone", 64)) return invalid();
        request.arguments = TimeZone{std::string(object.at("timezone").as_string())};
    } else if (operation == "preferences.theme.set" || operation == "preferences.language.set") {
        if (!text("id", 32)) return invalid();
        request.arguments = PreferenceId{std::string(object.at("id").as_string())};
    } else if (operation == "cards.set") {
        if (!exact(object, {"left", "right"})) return invalid();
        CardConfiguration configuration;
        for (auto side : {"left", "right"}) {
            const auto &items = object.at(side);
            if (!items.is_array() || items.as_array().size() > 8) return invalid();
            for (const auto &item : items.as_array()) {
                if (!item.is_object() || !exact(item.as_object(), {"app_id", "card_id"}) ||
                    !string(item.at("app_id"), 128) || !string(item.at("card_id"), 64)) return invalid();
                auto &target = std::string_view(side) == "left" ? configuration.left : configuration.right;
                target.push_back({std::string(item.at("app_id").as_string()), std::string(item.at("card_id").as_string())});
            }
        }
        request.arguments = std::move(configuration);
    } else if (operation == "invocation.result") {
        if (!exact(object, {"id"}) || (!object.at("id").is_uint64() && !object.at("id").is_int64())) return invalid();
        const auto &id = object.at("id");
        if (id.is_int64() && id.as_int64() <= 0) return invalid();
        if (id.is_uint64() && id.as_uint64() == 0) return invalid();
        request.arguments = InvocationId{id.to_number<uint64_t>()};
    } else if (!object.empty()) return invalid();
    return request;
}
std::string capability_result(std::string_view operation, std::string_view status, boost::json::object facts) {
    return boost::json::serialize(boost::json::object{{"operation", operation}, {"status", status}, {"facts", std::move(facts)}});
}
std::string capability_result(AssistantOperation operation, std::string_view status, boost::json::object facts) {
    return capability_result(capability_name(operation), status, std::move(facts));
}

}
