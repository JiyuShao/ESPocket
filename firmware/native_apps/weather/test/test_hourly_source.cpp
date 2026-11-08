#include "espocket/weather_client.hpp"
#include "esp_http_client.h"
#include <boost/json.hpp>
#include <cassert>
#include <cstdio>
#include <string>
using namespace espocket::weather;
boost::json::object forecast()
{
    boost::json::array times,temperatures,rain,codes;
    for(int i=0;i<24;++i) {
        const int hour=(12+i)%24;
        times.push_back(boost::json::value(std::string(i<12?"2026-11-03T":"2026-11-04T")+(hour<10?"0":"")+std::to_string(hour)+":00"));
        temperatures.push_back(i-12);rain.push_back(i*4);codes.push_back(61);
    }
    return {{"timezone","Asia/Shanghai"},
        {"current_units",{{"temperature_2m","°C"},{"relative_humidity_2m","%"},{"weather_code","wmo code"}}},
        {"current",{{"time","2026-11-03T12:15"},{"temperature_2m",12.6},{"relative_humidity_2m",81},{"weather_code",63}}},
        {"daily",{{"time",boost::json::array{"2026-11-03"}},{"temperature_2m_max",boost::json::array{18.7}},{"temperature_2m_min",boost::json::array{4.2}}}},
        {"hourly_units",{{"time","iso8601"},{"temperature_2m","°C"},{"precipitation_probability","%"},{"weather_code","wmo code"}}},
        {"hourly",{{"time",times},{"temperature_2m",temperatures},{"precipitation_probability",rain},{"weather_code",codes}}}};
}
int main()
{
    auto source=make_open_meteo_source();
    const auto fetch=[&](const boost::json::object &body) {transport::reset(boost::json::serialize(body));auto r=source->fetch();assert(r);return *r;};
    auto normal=forecast();auto s=fetch(normal);
    assert(s.hourly[0].observation && s.hourly[0].local_time=="2026-11-03T12:15");
    assert(s.hourly[0].temperature_c==13 && s.hourly[0].precipitation_percent==0);
    assert(s.hourly[1].local_time=="2026-11-03T15:00" && s.hourly[1].temperature_c==-9 && s.hourly[1].precipitation_percent==12);
    assert(s.hourly[7].local_time=="2026-11-04T09:00" && s.hourly[7].temperature_c==9);
    assert(transport::urls.front().find("forecast_hours=24")!=std::string::npos);
    assert(transport::urls.front().find("hourly=temperature_2m,precipitation_probability,weather_code")!=std::string::npos);
    assert(transport::urls.front().find("timezone=Asia%2FShanghai")!=std::string::npos && transport::urls.front().find("temperature_unit=celsius")!=std::string::npos);
    for(const auto &[code,icon]:{std::pair{0,"icon_clear"},{2,"icon_partly_cloudy"},{3,"icon_overcast"},{45,"icon_overcast"},
          {51,"icon_rain"},{61,"icon_rain"},{71,"icon_snow"},{95,"icon_thunder"},{99,"icon_thunder"}}) {
        auto body=normal;body["hourly"].as_object()["weather_code"].as_array()[3]=code;
        assert(fetch(body).hourly[1].icon==icon);
    }
    auto body=normal;auto &h=body["hourly"].as_object();
    h["temperature_2m"].as_array()[3]=nullptr;h["precipitation_probability"].as_array()[3]=nullptr;h["weather_code"].as_array()[3]=nullptr;
    s=fetch(body);assert(!s.hourly[1].temperature_c && !s.hourly[1].precipitation_percent && s.hourly[1].icon.empty());
    body=normal;body["hourly"].as_object()["temperature_2m"].as_array()[3]=0;body["hourly"].as_object()["precipitation_probability"].as_array()[3]=0;
    s=fetch(body);assert(s.hourly[1].temperature_c==0 && s.hourly[1].precipitation_percent==0);
    for(const auto &invalid: {boost::json::value(999),boost::json::value(61.5),boost::json::value("rain")}) {
        body=normal;body["hourly"].as_object()["weather_code"].as_array()[3]=invalid;assert(fetch(body).hourly[1].icon.empty());
    }
    body=normal;body["hourly_units"].as_object()["temperature_2m"]="°F";
    s=fetch(body);assert(!s.hourly[1].temperature_c && s.hourly[0].temperature_c==13);
    body=normal;body["hourly_units"].as_object()["precipitation_probability"]="mm";
    s=fetch(body);assert(!s.hourly[0].precipitation_percent && !s.hourly[1].precipitation_percent);
    body=normal;body["timezone"]="UTC";assert(fetch(body).hourly[0].local_time.empty());
    body=normal;body["hourly_units"].as_object()["time"]="unixtime";assert(fetch(body).hourly[0].local_time.empty());
    body=normal;body.erase("hourly");assert(fetch(body).hourly[0].local_time.empty());
    body=normal;body["hourly"].as_object()["time"]=boost::json::array{};assert(fetch(body).hourly[0].local_time.empty());
    body=normal;body["hourly"].as_object()["time"].as_array().resize(2);s=fetch(body);
    assert(s.hourly[1].local_time=="2026-11-03T13:00" && s.hourly[2].local_time.empty()); // no last-item repetition
    body=normal;body["hourly"].as_object()["temperature_2m"]=boost::json::array{12};s=fetch(body);
    assert(s.hourly[1].local_time=="2026-11-03T15:00" && !s.hourly[1].temperature_c);
    for(const char *invalid:{"2026-11-32T15:00","2026-11-03T25:00","2026-11-03T12:00","bad"}) {
        body=normal;body["hourly"].as_object()["time"].as_array()[3]=invalid;assert(fetch(body).hourly[0].local_time.empty());
    }
    // A different CN city's own timezone is requested and respected, never host-local conversion.
    City city={"geo_1529102",1529102,"乌鲁木齐",43.8,87.6,"Asia/Urumqi","中国","新疆"};
    body=normal;body["timezone"]="Asia/Urumqi";
    transport::reset(boost::json::serialize(body));auto r=source->fetch(city,std::make_shared<std::atomic_bool>(false));
    assert(r && r->city_id==city.id && r->hourly[0].local_time=="2026-11-03T12:15");
    assert(transport::urls.front().find("timezone=Asia%2FUrumqi")!=std::string::npos);
    std::puts("actual HTTP hourly: original8slots/24h/CNtimezone/units/WMO/zero/missing/short/empty/malformed PASS");
}
