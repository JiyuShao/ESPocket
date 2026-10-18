#include "espocket/brightness_tool.hpp"
#include <boost/json.hpp>
#include <boost/json/basic_parser_impl.hpp>
#include <cmath>
namespace espocket {
namespace {
// Streaming validation preserves duplicates and decoded property names; a DOM
// alone would silently overwrite a repeated percent before validation.
struct Arguments {
    static constexpr size_t max_array_size = 0, max_object_size = 1,
        max_string_size = 0, max_key_size = 7;
    bool opened = false, closed = false, key_seen = false, number_seen = false;
    std::string key;
    double percent = 0;
    using Error = boost::system::error_code;
    using Text = boost::json::string_view;
    bool reject(Error &ec) { ec = boost::json::error::syntax; return false; }
    bool on_document_begin(Error &) { return true; }
    bool on_document_end(Error &ec) { return closed && number_seen ? true : reject(ec); }
    bool on_object_begin(Error &ec) { if (opened) return reject(ec); opened = true; return true; }
    bool on_object_end(size_t n, Error &ec) {
        if (n != 1 || !number_seen) return reject(ec);
        closed = true; return true;
    }
    bool on_key_part(Text s, size_t, Error &) { key.append(s); return true; }
    bool on_key(Text s, size_t, Error &ec) {
        key.append(s);
        if (key_seen || key != "percent") return reject(ec);
        key_seen = true; return true;
    }
    bool number(double value, Error &ec) {
        if (!opened || closed || !key_seen || number_seen || !std::isfinite(value) || value < 0 || value > 100)
            return reject(ec);
        percent = value; number_seen = true; return true;
    }
    bool on_int64(int64_t n, Text, Error &ec) { return number(static_cast<double>(n), ec); }
    bool on_uint64(uint64_t n, Text, Error &ec) { return number(static_cast<double>(n), ec); }
    bool on_double(double n, Text, Error &ec) { return number(n, ec); }
    bool on_number_part(Text, Error &) { return true; }
    bool on_array_begin(Error &ec) { return reject(ec); }
    bool on_array_end(size_t, Error &ec) { return reject(ec); }
    bool on_string_part(Text, size_t, Error &ec) { return reject(ec); }
    bool on_string(Text, size_t, Error &ec) { return reject(ec); }
    bool on_bool(bool, Error &ec) { return reject(ec); }
    bool on_null(Error &ec) { return reject(ec); }
    bool on_comment_part(Text, Error &ec) { return reject(ec); }
    bool on_comment(Text, Error &ec) { return reject(ec); }
};
const char *status_name(semantic::ResultStatus status) {
    using semantic::ResultStatus;
    switch (status) {
    case ResultStatus::Succeeded: return "Succeeded";
    case ResultStatus::NotExecuted: return "NotExecuted";
    case ResultStatus::Failed: return "Failed";
    case ResultStatus::Cancelled: return "Cancelled";
    case ResultStatus::Uncertain: return "Uncertain";
    }
    return "Uncertain";
}
}
std::expected<double, std::string> parse_brightness_arguments(std::string_view json)
{
    if (json.empty() || json.size() > 256) return std::unexpected("invalid_arguments");
    boost::json::parse_options options;
    options.max_depth = 1;
    boost::json::basic_parser<Arguments> parser(options);
    boost::system::error_code error;
    const auto consumed = parser.write_some(false, json.data(), json.size(), error);
    if (error || !parser.done() || consumed != json.size()) return std::unexpected("invalid_arguments");
    return parser.handler().percent;
}
std::string brightness_tool_result(const BrightnessInvocation::Snapshot &value)
{
    using Progress = BrightnessInvocation::Progress;
    boost::json::object output{{"operation", "display.brightness.set"}, {"request_id", value.id},
        {"requested_percent", value.requested_percent}};
    if (value.result) {
        output["status"] = status_name(value.result->status);
        // Stable public reasons: never return raw backend/service errors.
        const auto status = value.result->status;
        output["reason"] = status == semantic::ResultStatus::Succeeded ? "applied" :
            status == semantic::ResultStatus::Uncertain ? "observation_failed" :
            status == semantic::ResultStatus::Failed ? "owner_failed" :
            status == semantic::ResultStatus::Cancelled ? "cancelled_before_submission" : "not_executed";
        if (value.result->observed) output["effective_percent"] = value.result->observed->percent;
    } else {
        output["progress"] = value.progress == Progress::WaitingConfirmation ? "waiting_confirmation" :
            value.progress == Progress::Running ? "running" : "accepted";
    }
    return boost::json::serialize(output);
}
std::string_view brightness_mcp_tool()
{
    return R"({"name":"display.brightness.set","description":"Set display brightness. Requires local confirmation; discovery grants no permission.","inputSchema":{"type":"object","properties":{"percent":{"type":"number","minimum":0,"maximum":100}},"required":["percent"],"additionalProperties":false},"annotations":{"readOnlyHint":false,"destructiveHint":true,"openWorldHint":false}})";
}
std::string_view brightness_responses_tool()
{
    return R"({"type":"function","name":"display_brightness_set","description":"Set display brightness. Requires local confirmation; discovery grants no permission.","parameters":{"type":"object","properties":{"percent":{"type":"number","minimum":0,"maximum":100}},"required":["percent"],"additionalProperties":false},"strict":true})";
}
} // namespace espocket
