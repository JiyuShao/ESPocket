#include "espocket/weather_client.hpp"
#include "esp_http_client.h"
#include <cassert>
#include <string>
#include <thread>
#include <chrono>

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
    assert(result->icon == "icon_rain" && result->condition == "雨");
    assert(result->city == "上海");
    assert(transport::received.front() == response.size() && transport::closed && transport::cleaned);
    assert(transport::tls);
    assert(transport::urls.front().find("forecast_days=10") != std::string::npos);
    assert(transport::urls.front().find("latitude=31.2304&longitude=121.4737") != std::string::npos);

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
    result = source->fetch(); assert(result && result->condition == "未知天气" && result->icon == "icon_partly_cloudy");
    for (const auto &[code, icon] : {
        std::pair{0, "icon_clear"}, {1, "icon_partly_cloudy"}, {2, "icon_partly_cloudy"},
        {3, "icon_overcast"}, {45, "icon_overcast"}, {48, "icon_overcast"},
        {51, "icon_rain"}, {53, "icon_rain"}, {55, "icon_rain"}, {56, "icon_rain"}, {57, "icon_rain"},
        {61, "icon_rain"}, {63, "icon_rain"}, {65, "icon_rain"}, {66, "icon_rain"}, {67, "icon_rain"},
        {71, "icon_snow"}, {73, "icon_snow"}, {75, "icon_snow"}, {77, "icon_snow"},
        {80, "icon_rain"}, {81, "icon_rain"}, {82, "icon_rain"},
        {85, "icon_snow"}, {86, "icon_snow"}, {95, "icon_thunder"}, {96, "icon_thunder"}, {99, "icon_thunder"},
    }) {
        transport::reset(replace(response, "\"weather_code\":63", "\"weather_code\":" + std::to_string(code)));
        result = source->fetch(); assert(result && result->icon == icon);
    }
    // The production source uses the requested city's coordinates and identity.
    transport::reset(response);const auto beijing=espocket::weather::builtin_cities()[0];
    auto cancellation=std::make_shared<std::atomic_bool>(false);
    result=source->fetch(beijing,cancellation);
    assert(result && result->city=="北京" && result->city_id=="beijing");
    assert(transport::urls.front().find("latitude=39.9042&longitude=116.4074")!=std::string::npos);
    transport::reset(R"({"results":[{"id":1808926,"name":"杭州","latitude":30.2741,"longitude":120.1551,"country_code":"CN"},
        {"id":9,"name":"Foreign","latitude":30,"longitude":120,"country_code":"US"}]})");
    auto cities=source->search("Hangzhou &",cancellation);
    assert(cities && cities->size()==1 && cities->front().id=="geo_1808926");
    assert(transport::url.find("name=Hangzhou%20%26")!=std::string::npos && transport::url.find("countryCode=CN")!=std::string::npos);
    transport::reset(response);cancellation->store(true);assert(!source->fetch(beijing,cancellation));assert(!transport::cleaned);
    cancellation->store(false);transport::reset(response);transport::block_read=true;
    std::thread request([&]{assert(!source->fetch(beijing,cancellation));});
    {std::unique_lock lock(transport::mutex);assert(transport::changed.wait_for(lock,std::chrono::seconds(2),[]{return transport::read_entered;}));}
    cancellation->store(true);source->cancel();request.join();assert(transport::canceled && transport::closed && transport::cleaned);

}
