#include "espocket/weather_client.hpp"
#include "esp_http_client.h"
#include <cassert>
#include <string>

// Unit metadata precedes real observations, matching Open-Meteo's response shape.
static const std::string response = R"({
 "current_units":{"temperature_2m":"°C","relative_humidity_2m":"%","weather_code":"wmo code"},
 "current":{"time":"2026-11-03T12:15","temperature_2m":12.6,"relative_humidity_2m":81,"weather_code":63},
 "daily":{"time":["2026-11-03"],"temperature_2m_max":[18.7],"temperature_2m_min":[4.2]}
})";

int main()
{
    auto source = espocket::weather::make_open_meteo_source();
    transport::reset(response);
    auto result = source->fetch();
    assert(result && "valid fragmented JSON with unit metadata must succeed");
    assert(result->temperature_c == 13 && result->humidity_percent == 81);
    assert(result->high_c == 19 && result->low_c == 4);
    assert(result->icon != "☀" && result->condition == "雨");
    assert(transport::offset == response.size() && transport::closed && transport::cleaned);
    assert(transport::tls);
    assert(transport::url.find("forecast_days=1") != std::string::npos);

    auto fails = [&source](const char *error) {
        const auto failed = source->fetch();
        assert(!failed && failed.error() == error);
        assert(transport::cleaned);
    };
    transport::reset(response); transport::status = 503; fails("weather_http_status_503");
    transport::reset(response); transport::open_error = 0x8001; fails("weather_network_unavailable");
    transport::reset(response); transport::headers = -1; fails("weather_response_failed");
    transport::reset(response); transport::complete = false; fails("weather_response_incomplete");
    transport::reset(response); transport::read_error_at = 40; fails("weather_response_failed");
    transport::reset(""); fails("weather_empty_response");
    transport::reset(response.substr(0, response.size() - 2)); fails("weather_invalid_response");
    transport::reset(response + "{}"); fails("weather_invalid_response");
    transport::reset(std::string(16385, ' ')); fails("weather_response_too_large");
    transport::reset(std::string(16385, ' ')); transport::headers = 0; fails("weather_response_too_large");
    transport::reset(response); transport::headers = 0; // chunked response
    assert(source->fetch());

    auto replace = [](std::string text, const std::string &old, const std::string &next) {
        const auto at = text.find(old); assert(at != std::string::npos); text.replace(at, old.size(), next); return text;
    };
    for (const auto &text : {
        replace(response, "18.7", "null"), replace(response, "[4.2]", "[]"),
        replace(response, "\"relative_humidity_2m\":81", "\"relative_humidity_2m\":101"),
        replace(response, "\"weather_code\":63", "\"weather_code\":63.5"),
        replace(response, "\"2026-11-03\"]", "\"2026-11-04\"]"),
        replace(response, "18.7", "-10"), replace(response, "12.6", "\"12.6\""),
    }) { transport::reset(text); fails("weather_fields_missing"); }
    transport::reset(replace(response, "\"weather_code\":63", "\"weather_code\":95"));
    result = source->fetch(); assert(result && result->condition == "雷暴");
    transport::reset(replace(response, "\"weather_code\":63", "\"weather_code\":999"));
    result = source->fetch(); assert(result && result->condition == "未知天气" && result->icon == "?");
}
