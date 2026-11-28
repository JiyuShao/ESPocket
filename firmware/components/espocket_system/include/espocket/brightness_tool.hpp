#pragma once
#include <expected>
#include <string>
#include <string_view>
#include "espocket/brightness_invocation.hpp"
namespace espocket {
// Call this on raw Provider arguments, before any SDK FunctionParameterMap.
std::expected<double, std::string> parse_brightness_arguments(std::string_view json);
std::string brightness_tool_result(const BrightnessInvocation::Snapshot &value);
// Protocol descriptions only. Registration remains an explicit Provider task.
std::string_view brightness_mcp_tool();
std::string_view brightness_responses_tool();
}
