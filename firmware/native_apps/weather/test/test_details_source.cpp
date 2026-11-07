#include "espocket/weather_client.hpp"
#include "esp_http_client.h"
#include <boost/json.hpp>
#include <cassert>
#include <cstdio>
using namespace espocket::weather;
boost::json::object forecast()
{
    return boost::json::parse(R"({"timezone":"Asia/Shanghai",
      "current_units":{"time":"iso8601","apparent_temperature":"°C","wind_speed_10m":"km/h","wind_direction_10m":"°","visibility":"m","surface_pressure":"hPa"},
      "current":{"time":"2026-11-03T12:15","temperature_2m":20,"relative_humidity_2m":50,"weather_code":0,"apparent_temperature":18.5,"wind_speed_10m":12,"wind_direction_10m":90,"visibility":12500,"surface_pressure":1012.3},
      "daily_units":{"time":"iso8601","temperature_2m_max":"°C","temperature_2m_min":"°C","precipitation_probability_max":"%","weather_code":"wmo code","sunrise":"iso8601","sunset":"iso8601","uv_index_max":""},
      "daily":{"time":["2026-11-03","2026-11-04","2026-11-05","2026-11-06","2026-11-07","2026-11-08","2026-11-09"],"temperature_2m_max":[25,26,27,28,29,30,31],"temperature_2m_min":[15,16,17,18,19,20,21],"precipitation_probability_max":[0,10,20,30,40,50,60],"weather_code":[0,2,3,61,71,95,0],"sunrise":["2026-11-03T06:12"],"sunset":["2026-11-03T17:23"],"uv_index_max":[4.2]}})").as_object();
}
boost::json::object air()
{
    return boost::json::parse(R"({"timezone":"Asia/Shanghai","current_units":{"time":"iso8601","us_aqi":"USAQI","pm2_5":"μg/m³"},"current":{"time":"2026-11-03T12:00","us_aqi":42,"pm2_5":8.5}})").as_object();
}
int main()
{
    const auto source=make_open_meteo_source();auto normal=forecast();auto aq=air();
    const auto fetch=[&](const boost::json::object &body,const boost::json::object &quality) {
        transport::reset(boost::json::serialize(body));transport::air_body=boost::json::serialize(quality);
        auto result=source->fetch();assert(result);return result->details;
    };
    auto d=fetch(normal,aq);
    assert(d.observed_local=="2026-11-03T12:15" && d.timezone=="Asia/Shanghai");
    assert(d.apparent_c==18.5 && d.wind_kmh==12 && d.wind_degrees==90 && d.visibility_m==12500 && d.pressure_hpa==1012.3);
    assert(d.uv_index==4.2 && d.sunrise_local=="2026-11-03T06:12" && d.sunset_local=="2026-11-03T17:23");
    assert(d.air_status=="live" && d.us_aqi==42 && d.pm25==8.5 && d.air_observed_local=="2026-11-03T12:00");
    assert(d.daily[6].local_date=="2026-11-09" && d.daily[6].high_c==31 && d.daily[0].precipitation_percent==0);
    assert(d.daily[3].icon=="icon_rain" && d.daily[5].icon=="icon_thunder");
    assert(transport::urls.size()==2 && transport::urls[0].find("wind_speed_unit=kmh")!=std::string::npos);
    assert(transport::urls[1].find("air-quality-api.open-meteo.com")!=std::string::npos && transport::urls[1].find("current=us_aqi,pm2_5")!=std::string::npos);
    auto body=normal;body["current_units"].as_object()["wind_speed_10m"]="m/s";assert(!fetch(body,aq).wind_kmh);
    body=normal;body["current"].as_object()["visibility"]=nullptr;body["current"].as_object()["apparent_temperature"]=-200;
    d=fetch(body,aq);assert(!d.visibility_m && !d.apparent_c && d.pressure_hpa==1012.3);
    body=normal;body["daily_units"].as_object()["temperature_2m_max"]="°F";assert(!fetch(body,aq).daily[1].high_c);
    body=normal;body["daily"].as_object()["precipitation_probability_max"]=boost::json::array{nullptr};
    d=fetch(body,aq);assert(!d.daily[0].precipitation_percent && !d.daily[6].precipitation_percent);
    body=normal;body["daily"].as_object()["sunset"]=boost::json::array{"2026-11-03T05:00"};
    d=fetch(body,aq);assert(d.sunrise_local.empty() && d.sunset_local.empty());
    body=normal;body["daily"].as_object()["time"].as_array()[2]="2026-11-05T00:00";
    d=fetch(body,aq);assert(d.daily[0].local_date.empty() && !d.uv_index && d.wind_kmh==12);
    body=normal;body["timezone"]="UTC";d=fetch(body,aq);assert(d.observed_local.empty() && !d.apparent_c && d.air_status=="unavailable");
    body=normal;body["current_units"].as_object()["time"]="unixtime";assert(fetch(body,aq).observed_local.empty());
    for(const char *invalid:{"2026-11-03T11:15","2026-11-03T12:16","2026-11-02T12:00","bad"}) {
        auto quality=aq;quality["current"].as_object()["time"]=invalid;d=fetch(normal,quality);
        assert(d.air_status=="unavailable" && !d.us_aqi && !d.pm25);
    }
    auto quality=aq;quality["timezone"]="UTC";assert(fetch(normal,quality).air_status=="unavailable");
    quality=aq;quality["current_units"].as_object()["us_aqi"]="EAQI";quality["current_units"].as_object()["pm2_5"]="mg/m³";
    d=fetch(normal,quality);assert(d.air_status=="unavailable" && !d.us_aqi && !d.pm25);
    quality=aq;quality["current"].as_object()["us_aqi"]=0;quality["current"].as_object()["pm2_5"]=0;
    d=fetch(normal,quality);assert(d.us_aqi==0 && d.pm25==0 && d.air_status=="live");
    transport::reset(boost::json::serialize(normal));auto result=source->fetch();
    assert(result && result->details.air_status=="unavailable" && result->temperature_c==20); // AQ failure is partial, not fake demo or total failure.
    const auto cancelled=std::make_shared<std::atomic_bool>(true);assert(!source->fetch(default_city(),cancelled));
    std::puts("details real HTTP parsing: units/timezone/seven days/AQ partial failure/null/zero/invalid/cancel PASS");
}
