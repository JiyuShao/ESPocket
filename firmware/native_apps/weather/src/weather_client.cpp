#include "espocket/weather_client.hpp"

#include <chrono>
#include <algorithm>
#include <array>
#include <cmath>
#include <condition_variable>
#include <optional>
#include <utility>
#include <sstream>
#include <iomanip>

#ifdef ESP_PLATFORM
#include <boost/json.hpp>
#include "esp_http_client.h"
#include "esp_crt_bundle.h"
#include "lwip/sockets.h"
#endif

namespace espocket::weather {
namespace {
#ifdef ESP_PLATFORM
std::optional<double> number(const boost::json::value *value, double minimum, double maximum)
{
    if (!value || !value->is_number()) return std::nullopt;
    const auto result = value->to_number<double>();
    if (!std::isfinite(result) || result < minimum || result > maximum) return std::nullopt;
    return result;
}

// Open-Meteo WMO codes retain the original six Weather icon mappings.
struct WeatherVisual { std::string condition,icon; };
WeatherVisual weather_visual(int wmo)
{
    WeatherVisual visual;
    if (wmo == 0) { visual.condition = "晴"; visual.icon = "icon_clear"; }
    else if (wmo == 1 || wmo == 2) { visual.condition = "多云"; visual.icon = "icon_partly_cloudy"; }
    else if (wmo == 3) { visual.condition = "阴"; visual.icon = "icon_overcast"; }
    else if (wmo == 45 || wmo == 48) { visual.condition = "雾"; visual.icon = "icon_overcast"; }
    else if (wmo == 51 || wmo == 53 || wmo == 55 || wmo == 56 || wmo == 57) {
        visual.condition = "毛毛雨"; visual.icon = "icon_rain";
    } else if (wmo == 61 || wmo == 63 || wmo == 65 || wmo == 66 || wmo == 67 ||
               wmo == 80 || wmo == 81 || wmo == 82) { visual.condition = "雨"; visual.icon = "icon_rain"; }
    else if (wmo == 71 || wmo == 73 || wmo == 75 || wmo == 77 || wmo == 85 || wmo == 86) {
        visual.condition = "雪"; visual.icon = "icon_snow";
    } else if (wmo == 95 || wmo == 96 || wmo == 99) { visual.condition = "雷暴"; visual.icon = "icon_thunder"; }
    else { visual.condition = "未知天气"; visual.icon = "icon_partly_cloudy"; }
    return visual;
}
std::optional<int64_t> local_minute(std::string_view time)
{
    if (time.size()!=16 || time[4]!='-' || time[7]!='-' || time[10]!='T' || time[13]!=':') return std::nullopt;
    const auto decimal=[&](size_t at,size_t count)->int {
        int value=0;
        for(size_t i=0;i<count;++i) {
            if(time[at+i]<'0' || time[at+i]>'9') return -1;
            value=value*10+(time[at+i]-'0');
        }
        return value;
    };
    const int year=decimal(0,4),month=decimal(5,2),day=decimal(8,2),hour=decimal(11,2),minute=decimal(14,2);
    const auto date=std::chrono::year(year)/std::chrono::month(month)/std::chrono::day(day);
    if(year<1970 || !date.ok() || hour<0 || hour>23 || minute<0 || minute>59) return std::nullopt;
    return std::chrono::sys_days(date).time_since_epoch().count()*1440+hour*60+minute;
}
HourlyForecast parse_hourly(const boost::json::object &document,const City &city,const Snapshot &current,std::string_view observed)
{
    const auto *raw=document.if_contains("hourly"),*units=document.if_contains("hourly_units"),*zone=document.if_contains("timezone");
    const auto now=local_minute(observed);
    if(!now || !raw || !raw->is_object() || !units || !units->is_object() || !zone || !zone->is_string() || zone->as_string()!=city.timezone) return {};
    const auto &data=raw->as_object(); const auto &u=units->as_object();
    const auto unit=[&](const char *key,std::string_view expected) {
        const auto *v=u.if_contains(key);return v && v->is_string() && v->as_string()==expected;
    };
    if(!unit("time","iso8601")) return {};
    const auto *times=data.if_contains("time");
    if(!times || !times->is_array() || times->as_array().empty() || times->as_array().size()>24) return {};
    const auto value=[&](const char *key,size_t index,double low,double high)->std::optional<int> {
        const auto *v=data.if_contains(key);
        if(!v || !v->is_array() || index>=v->as_array().size()) return std::nullopt;
        const auto n=number(&v->as_array()[index],low,high);
        return n?std::optional<int>(static_cast<int>(std::lround(*n))):std::nullopt;
    };
    const auto temp_ok=unit("temperature_2m","°C"),rain_ok=unit("precipitation_probability","%"),code_ok=unit("weather_code","wmo code");
    std::vector<HourSlot> samples; std::optional<int> current_rain; std::optional<int64_t> previous;
    for(size_t i=0;i<times->as_array().size();++i) {
        const auto &entry=times->as_array()[i];
        if(!entry.is_string()) return {};
        const std::string text(entry.as_string());const auto minute=local_minute(text);
        if(!minute || (previous && *minute<=*previous)) return {}; // Do not realign data from malformed/duplicate times.
        previous=minute;
        if(*minute<=*now && *now-*minute<60 && rain_ok) current_rain=value("precipitation_probability",i,0,100);
        if(*minute<=*now || *minute-*now>24*60) continue;
        HourSlot hour;hour.local_time=text;
        if(temp_ok)hour.temperature_c=value("temperature_2m",i,-100,100);
        if(rain_ok)hour.precipitation_percent=value("precipitation_probability",i,0,100);
        if(code_ok) {
            const auto *codes=data.if_contains("weather_code");
            if(codes && codes->is_array() && i<codes->as_array().size()) {
                const auto code=number(&codes->as_array()[i],0,99);
                if(code && std::floor(*code)==*code) {
                    const auto visual=weather_visual(static_cast<int>(*code));
                    if(visual.condition!="未知天气")hour.icon=visual.icon;
                }
            }
        }
        samples.push_back(std::move(hour));
    }
    if(samples.empty()) return {};
    std::optional<int> observed_temperature;std::string observed_icon;
    const auto *current_units=document.if_contains("current_units");
    if(current_units && current_units->is_object()) {
        const auto *temperature=current_units->as_object().if_contains("temperature_2m");
        const auto *code=current_units->as_object().if_contains("weather_code");
        if(temperature && temperature->is_string() && temperature->as_string()=="°C")observed_temperature=current.temperature_c;
        if(code && code->is_string() && code->as_string()=="wmo code" && current.condition!="未知天气")observed_icon=current.icon;
    }
    samples.insert(samples.begin(),HourSlot{std::string(observed),observed_temperature,current_rain,observed_icon,true});
    if(samples.size()>24)samples.resize(24);
    return compact_hourly(samples);
}

bool unit_is(const boost::json::object &document,const char *group,const char *key,std::string_view expected)
{
    const auto *units=document.if_contains(group);
    if(!units || !units->is_object()) return false;
    const auto *value=units->as_object().if_contains(key);
    return value && value->is_string() && value->as_string()==expected;
}
bool same_zone(const boost::json::object &document,const City &city)
{
    const auto *zone=document.if_contains("timezone");
    return zone && zone->is_string() && zone->as_string()==city.timezone;
}
Details parse_details(const boost::json::object &document,const City &city,std::string_view observed)
{
    Details result;
    if(!same_zone(document,city) || !local_minute(observed) || !unit_is(document,"current_units","time","iso8601")) return result;
    result.observed_local=observed;result.timezone=city.timezone;
    const auto &current=document.at("current").as_object();const auto &daily=document.at("daily").as_object();
    const auto metric=[&](const char *key,std::string_view unit,double low,double high) {
        return unit_is(document,"current_units",key,unit)?number(current.if_contains(key),low,high):std::nullopt;
    };
    result.apparent_c=metric("apparent_temperature","°C",-100,100);
    result.wind_kmh=metric("wind_speed_10m","km/h",0,500);
    result.wind_degrees=metric("wind_direction_10m","°",0,360);
    result.visibility_m=metric("visibility","m",0,1000000);
    result.pressure_hpa=metric("surface_pressure","hPa",0,1500);
    const auto at=[&](const char *key,size_t i)->const boost::json::value* {
        const auto *values=daily.if_contains(key);
        return values && values->is_array() && i<values->as_array().size()?&values->as_array()[i]:nullptr;
    };
    const auto *dates=daily.if_contains("time");
    if(!dates || !dates->is_array() || dates->as_array().empty() || dates->as_array().size()>10 || !unit_is(document,"daily_units","time","iso8601")) return result;
    std::optional<int64_t> previous;
    for(size_t i=0;i<dates->as_array().size();++i) {
        const auto &date=dates->as_array()[i];
        if(!date.is_string() || date.as_string().size()!=10) return result;
        const std::string value(date.as_string());const auto minute=local_minute(value+"T00:00");
        if(!minute || (previous && *minute!=*previous+1440) || (i==0 && value!=observed.substr(0,10))) return result;
        previous=minute;
    }
    const auto first_metric=[&](const char *key,std::string_view unit,double low,double high) {
        return unit_is(document,"daily_units",key,unit)?number(at(key,0),low,high):std::nullopt;
    };
    result.uv_index=first_metric("uv_index_max","",0,50);
    const auto sun=[&](const char *key) {
        const auto *value=at(key,0);
        if(!unit_is(document,"daily_units",key,"iso8601") || !value || !value->is_string()) return std::string{};
        const std::string text(value->as_string());
        return local_minute(text) && text.substr(0,10)==observed.substr(0,10)?text:std::string{};
    };
    result.sunrise_local=sun("sunrise");result.sunset_local=sun("sunset");
    if(!result.sunrise_local.empty() && !result.sunset_local.empty() && result.sunrise_local>=result.sunset_local) {result.sunrise_local.clear();result.sunset_local.clear();}
    for(size_t i=0;i<std::min(result.daily.size(),dates->as_array().size());++i) {
        auto &day=result.daily[i];day.local_date=std::string(dates->as_array()[i].as_string());
        const auto value=[&](const char *key,std::string_view unit,double low,double high)->std::optional<int> {
            const auto n=unit_is(document,"daily_units",key,unit)?number(at(key,i),low,high):std::nullopt;
            return n?std::optional<int>(static_cast<int>(std::lround(*n))):std::nullopt;
        };
        day.high_c=value("temperature_2m_max","°C",-100,100);day.low_c=value("temperature_2m_min","°C",-100,100);
        if(day.high_c && day.low_c && *day.high_c<*day.low_c) {day.high_c.reset();day.low_c.reset();}
        day.precipitation_percent=value("precipitation_probability_max","%",0,100);
        const auto *code=at("weather_code",i);const auto n=unit_is(document,"daily_units","weather_code","wmo code")?number(code,0,99):std::nullopt;
        if(n && std::floor(*n)==*n) {const auto visual=weather_visual(static_cast<int>(*n));if(visual.condition!="未知天气")day.icon=visual.icon;}
    }
    return result;
}
void parse_air(std::string_view body,const City &city,Details &details)
{
    details.air_status="unavailable";
    if(details.observed_local.empty()) return;
    boost::system::error_code error;const auto value=boost::json::parse(body,error);
    if(error || !value.is_object()) return;
    const auto &document=value.as_object();const auto *current=document.if_contains("current");
    if(document.if_contains("error") || !same_zone(document,city) || !current || !current->is_object() || !unit_is(document,"current_units","time","iso8601")) return;
    const auto *time=current->as_object().if_contains("time");if(!time || !time->is_string()) return;
    const std::string text(time->as_string());const auto minute=local_minute(text),weather=local_minute(details.observed_local);
    if(!minute || !weather || *minute>*weather || *weather-*minute>=60) return;
    details.air_observed_local=text;
    if(unit_is(document,"current_units","us_aqi","USAQI")) details.us_aqi=number(current->as_object().if_contains("us_aqi"),0,1000);
    if(unit_is(document,"current_units","pm2_5","μg/m³") || unit_is(document,"current_units","pm2_5","µg/m³")) details.pm25=number(current->as_object().if_contains("pm2_5"),0,1000000);
    if(details.us_aqi || details.pm25) details.air_status="live";
}

std::expected<Snapshot, std::string> parse_response(std::string_view body, const City &city)
{
    boost::system::error_code error;
    const auto document = boost::json::parse(body, error);
    if (error || !document.is_object()) return std::unexpected("weather_invalid_response");
    const auto *current = document.as_object().if_contains("current");
    const auto *daily = document.as_object().if_contains("daily");
    if (!current || !current->is_object() || !daily || !daily->is_object())
        return std::unexpected("weather_fields_missing");
    const auto &now = current->as_object();
    const auto &day = daily->as_object();
    const auto first = [&day](const char *key) -> const boost::json::value * {
        const auto *values = day.if_contains(key);
        return values && values->is_array() && !values->as_array().empty() ?
            &values->as_array().front() : nullptr;
    };
    const auto temperature = number(now.if_contains("temperature_2m"), -100, 100);
    const auto humidity = number(now.if_contains("relative_humidity_2m"), 0, 100);
    const auto code = number(now.if_contains("weather_code"), 0, 1000);
    const auto high = number(first("temperature_2m_max"), -100, 100);
    const auto low = number(first("temperature_2m_min"), -100, 100);
    const auto *time = now.if_contains("time");
    const auto *date = first("time");
    if (!temperature || !humidity || !code || std::floor(*code) != *code || !high || !low ||
        *high < *low || !time || !time->is_string() || !date || !date->is_string() ||
        time->as_string().size() < 10 || date->as_string().size() != 10 ||
        std::string_view(time->as_string().data(), 10) != std::string_view(date->as_string()))
        return std::unexpected("weather_fields_missing");
    Snapshot result;
    result.city = city.name;
    result.city_id = city.id;
    result.temperature_c = static_cast<int>(std::lround(*temperature));
    result.high_c = static_cast<int>(std::lround(*high));
    result.low_c = static_cast<int>(std::lround(*low));
    result.humidity_percent = static_cast<int>(std::lround(*humidity));
    const auto visual=weather_visual(static_cast<int>(*code));
    result.condition=visual.condition;result.icon=visual.icon;
    result.hourly=parse_hourly(document.as_object(),city,result,std::string_view(time->as_string()));
    result.details=parse_details(document.as_object(),city,std::string_view(time->as_string()));
    return result;
}
#endif

class OpenMeteoSource final : public Source {
public:
    std::expected<Snapshot,std::string> fetch(const City &city, const Cancellation &cancelled) override
    {
        if (!valid_city(city)) return std::unexpected("weather_city_invalid");
#ifdef ESP_PLATFORM
        std::ostringstream url;
        url.imbue(std::locale::classic());
        url << std::setprecision(10) << "https://api.open-meteo.com/v1/forecast?latitude=" << city.latitude
            << "&longitude=" << city.longitude
            << "&current=temperature_2m,relative_humidity_2m,weather_code,apparent_temperature,wind_speed_10m,wind_direction_10m,visibility,surface_pressure&daily=temperature_2m_max,temperature_2m_min,weather_code,precipitation_probability_max,sunrise,sunset,uv_index_max&hourly=temperature_2m,precipitation_probability,weather_code&forecast_days=10&forecast_hours=24&temperature_unit=celsius&wind_speed_unit=kmh&timezone=" << encode_url_component(city.timezone);
        auto body=request(url.str(),cancelled);
        if(!body) return std::unexpected(body.error());
        auto snapshot=parse_response(*body,city);
        if(!snapshot) return snapshot;
        if(cancelled->load()) return std::unexpected("weather_request_cancelled");
        std::ostringstream air_url;air_url.imbue(std::locale::classic());
        air_url<<std::setprecision(10)<<"https://air-quality-api.open-meteo.com/v1/air-quality?latitude="<<city.latitude
               <<"&longitude="<<city.longitude<<"&current=us_aqi,pm2_5&forecast_days=1&timezone="<<encode_url_component(city.timezone);
        auto air=request(air_url.str(),cancelled);
        if(cancelled->load()) return std::unexpected("weather_request_cancelled");
        snapshot->details.air_status="unavailable";
        if(air) parse_air(*air,city,snapshot->details);
        return snapshot;
#else
        (void)cancelled; return std::unexpected("weather_network_requires_device");
#endif
    }
    std::expected<std::vector<City>,std::string> search(std::string_view query, const Cancellation &cancelled) override
    {
        const auto normalized=normalize_search_query(query);
        if (!normalized) return std::unexpected(normalized.error());
#ifdef ESP_PLATFORM
        auto body=request(geocoding_url(*normalized),cancelled);
        return body ? parse_geocoding(*body) : std::expected<std::vector<City>,std::string>(std::unexpected(body.error()));
#else
        (void)cancelled; return std::unexpected("weather_network_requires_device");
#endif
    }
    void cancel() noexcept override
    {
#ifdef ESP_PLATFORM
        std::lock_guard lock(transport_mutex_);
        // Only wake the connected socket. IDF cancel_request reconnects the
        // client and mutates HTTP state, which remains exclusively worker-owned.
        if (active_socket_>=0) ::shutdown(active_socket_,SHUT_RDWR);
#endif
    }
private:
#ifdef ESP_PLATFORM
    std::mutex transport_mutex_;
    int active_socket_ = -1;
    std::expected<std::string,std::string> request(const std::string &url, const Cancellation &cancelled)
    {
        if (cancelled->load()) return std::unexpected("weather_request_cancelled");
        constexpr size_t maximum_body=16*1024;
        esp_http_client_config_t config{};
        config.url=url.c_str(); config.timeout_ms=6000; config.buffer_size=1024;
        config.crt_bundle_attach=esp_crt_bundle_attach;
        auto *client=esp_http_client_init(&config);
        if (!client) return std::unexpected("weather_http_init_failed");
        struct Cleanup {
            OpenMeteoSource &owner; esp_http_client_handle_t client;
            ~Cleanup() {
                std::lock_guard lock(owner.transport_mutex_); owner.active_socket_=-1;
                esp_http_client_close(client); esp_http_client_cleanup(client);
            }
        } cleanup{*this,client};
        if (cancelled->load()) return std::unexpected("weather_request_cancelled");
        if (esp_http_client_open(client,0)!=ESP_OK) return std::unexpected("weather_network_unavailable");
        { std::lock_guard lock(transport_mutex_); active_socket_=esp_http_client_get_socket(client); }
        if (cancelled->load()) return std::unexpected("weather_request_cancelled");
        const auto fetched=esp_http_client_fetch_headers(client);
        if (fetched<0) return std::unexpected("weather_response_failed");
        const auto status=esp_http_client_get_status_code(client);
        if (status!=200) return std::unexpected("weather_http_status_"+std::to_string(status));
        if (fetched>static_cast<int64_t>(maximum_body)) return std::unexpected("weather_response_too_large");
        const auto deadline=monotonic_ms()+6000;
        std::string body; std::array<char,1024> buffer{};
        for (;;) {
            if (cancelled->load()) return std::unexpected("weather_request_cancelled");
            if (monotonic_ms()>=deadline) return std::unexpected("weather_response_timeout");
            const auto read=esp_http_client_read(client,buffer.data(),buffer.size());
            if (read<0) return std::unexpected("weather_response_failed");
            if (read==0) break;
            if (body.size()+read>maximum_body) return std::unexpected("weather_response_too_large");
            body.append(buffer.data(),read);
        }
        if (cancelled->load()) return std::unexpected("weather_request_cancelled");
        if (body.empty()) return std::unexpected("weather_empty_response");
        if (!esp_http_client_is_complete_data_received(client) || (fetched>0 && body.size()!=static_cast<size_t>(fetched)))
            return std::unexpected("weather_response_incomplete");
        return body;
    }
#endif
};
}

std::shared_ptr<Source> make_open_meteo_source() { return std::make_shared<OpenMeteoSource>(); }

HourlyForecast compact_hourly(const std::vector<HourSlot> &samples)
{
    HourlyForecast result{};
    for(size_t i=0;i<result.size();++i) {
        const size_t source=samples.size()<=result.size()?i:i*3;
        if(source<samples.size() && source<24)result[i]=samples[source];
    }
    return result;
}
uint64_t monotonic_ms()
{
    return std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();
}
Worker::Worker(std::shared_ptr<Source> source, Clock clock) : source_(std::move(source)), clock_(std::move(clock)) {}
Worker::~Worker() { stop(); }
void Worker::cancel_active_locked(std::optional<Kind> kind)
{
    if (active_ && (!kind || active_->kind==*kind)) {
        active_->cancelled->store(true);
        source_->cancel();
    }
}
void Worker::request_locked()
{
    ++weather_sequence_; completed_generation_=0;
    pending_weather_.reset(); cancel_active_locked(Kind::Weather);
    const auto cached=cache_.find(selected_.id);
    const auto now=clock_();
    if (cached!=cache_.end() && cached->second.city==selected_ && now>=cached->second.fetched_at && now-cached->second.fetched_at<network_refresh_ms) {
        result_=cached->second.snapshot; completed_generation_=generation_; status_=Status::Ready;
    } else {
        result_=std::unexpected("weather_result_pending"); status_=Status::Loading;
        pending_weather_=Job{Kind::Weather,generation_,weather_sequence_,selected_,{}};
        wake_.notify_one();
    }
}
std::expected<void,std::string> Worker::start(uint64_t generation, City city)
{
    std::lock_guard lock(mutex_);
    if (thread_.joinable()) return std::unexpected("weather_worker_already_started");
    if (!source_ || !valid_city(city) || generation==0) return std::unexpected("weather_city_invalid");
    stopping_=paused_=false; generation_=generation; selected_=std::move(city); cache_.clear();
    request_locked();
    try { thread_=std::thread([this]{run();}); }
    catch (...) { pending_weather_.reset(); status_=Status::Failed; return std::unexpected("weather_worker_create_failed"); }
    return {};
}
std::expected<void,std::string> Worker::pause()
{
    std::lock_guard lock(mutex_); paused_=true; ++weather_sequence_; ++search_sequence_;
    completed_generation_=search_completed_generation_=0;
    pending_weather_.reset(); pending_search_.reset(); warming_.clear(); cancel_active_locked(); return {};
}
std::expected<void,std::string> Worker::resume(uint64_t generation)
{
    std::lock_guard lock(mutex_);
    if (!thread_.joinable() || stopping_) return std::unexpected("weather_worker_stopped");
    paused_=false; generation_=generation; request_locked(); return {};
}
void Worker::select(uint64_t generation, City city)
{
    std::lock_guard lock(mutex_);
    if (!thread_.joinable() || stopping_ || paused_ || !valid_city(city)) return;
    if (generation_==generation && selected_==city && pending_weather_) return;
    if (generation_==generation && selected_==city && active_ && active_->kind==Kind::Weather &&
        !active_->cancelled->load() && active_->sequence==weather_sequence_) return;
    generation_=generation; selected_=std::move(city); request_locked();
}
void Worker::refresh(uint64_t generation)
{
    City city;
    { std::lock_guard lock(mutex_); city=selected_; }
    select(generation,std::move(city));
}
void Worker::warm(const std::vector<City> &favorites)
{
    std::lock_guard lock(mutex_);
    if (stopping_ || paused_) return;
    warming_.clear();
    for (const auto &city:favorites) {
        if (city.id==selected_.id || !valid_city(city) || warming_.size()>=max_favorites ||
            (active_ && active_->kind!=Kind::Search && active_->city.id==city.id && !active_->cancelled->load())) continue;
        const auto cached=cache_.find(city.id); const auto now=clock_();
        if (cached==cache_.end() || cached->second.city!=city || now<cached->second.fetched_at || now-cached->second.fetched_at>=network_refresh_ms)
            warming_.push_back(city);
    }
    wake_.notify_one();
}
void Worker::forget(std::string_view city_id)
{
    std::lock_guard lock(mutex_); cache_.erase(std::string(city_id)); ++cache_revision_;
    std::erase_if(warming_,[&](const auto &c){return c.id==city_id;});
    if (active_ && active_->kind==Kind::Warm && active_->city.id==city_id) cancel_active_locked();
}
void Worker::search(uint64_t generation, std::string query)
{
    std::lock_guard lock(mutex_);
    if (stopping_ || paused_) return;
    ++search_sequence_; search_completed_generation_=0; cancel_active_locked(Kind::Search);
    search_result_=std::unexpected("weather_search_pending");
    pending_search_=Job{Kind::Search,generation,search_sequence_,{},std::move(query)}; wake_.notify_one();
}
void Worker::cancel_search()
{
    std::lock_guard lock(mutex_); ++search_sequence_; search_completed_generation_=0;
    pending_search_.reset(); cancel_active_locked(Kind::Search);
}
std::expected<Snapshot,std::string> Worker::take_result(uint64_t generation)
{
    std::lock_guard lock(mutex_);
    if (!completed_generation_ || completed_generation_!=generation) return std::unexpected("weather_result_pending");
    auto result=result_;
    if (result) {
        const auto cached=cache_.find(result->city_id); const auto now=clock_();
        result->stale=cached==cache_.end() || now<cached->second.fetched_at || now-cached->second.fetched_at>=network_refresh_ms;
    }
    return result;
}
std::expected<std::vector<City>,std::string> Worker::take_search_result(uint64_t generation)
{
    std::lock_guard lock(mutex_);
    if (!search_completed_generation_ || search_completed_generation_!=generation) return std::unexpected("weather_search_pending");
    return search_result_;
}
std::optional<Snapshot> Worker::cached(std::string_view city_id) const
{
    std::lock_guard lock(mutex_); const auto it=cache_.find(std::string(city_id));
    if (it==cache_.end()) return std::nullopt;
    auto result=it->second.snapshot; const auto now=clock_();
    result.stale=now<it->second.fetched_at || now-it->second.fetched_at>=network_refresh_ms; return result;
}
std::optional<Snapshot> Worker::cached(const City &city) const
{
    std::lock_guard lock(mutex_); const auto it=cache_.find(city.id);
    if (it==cache_.end() || it->second.city!=city) return std::nullopt;
    auto result=it->second.snapshot; const auto now=clock_();
    result.stale=now<it->second.fetched_at || now-it->second.fetched_at>=network_refresh_ms; return result;
}
uint64_t Worker::cache_revision() const { std::lock_guard lock(mutex_); return cache_revision_; }
Worker::Status Worker::status() const { std::lock_guard lock(mutex_); return status_; }
std::expected<void,std::string> Worker::stop()
{
    { std::lock_guard lock(mutex_); stopping_=true; pending_weather_.reset(); pending_search_.reset();
      warming_.clear(); cancel_active_locked(); wake_.notify_all(); }
    if (thread_.joinable()) thread_.join();
    std::lock_guard lock(mutex_); cache_.clear(); active_.reset();
    completed_generation_=search_completed_generation_=0; status_=Status::Stopped; return {};
}
void Worker::run() noexcept
{
    for (;;) {
        Job job{Kind::Weather,0,0,{},{}};
        {
            std::unique_lock lock(mutex_);
            wake_.wait(lock,[this]{return stopping_ || (!paused_ && (pending_weather_ || pending_search_ || !warming_.empty()));});
            if (stopping_) return;
            if (pending_search_) { job=std::move(*pending_search_); pending_search_.reset(); }
            else if (pending_weather_) { job=std::move(*pending_weather_); pending_weather_.reset(); }
            else { job={Kind::Warm,generation_,0,warming_.front(),{}}; warming_.erase(warming_.begin()); }
            active_=job;
        }
        std::expected<Snapshot,std::string> weather=std::unexpected("weather_source_failed");
        std::expected<std::vector<City>,std::string> cities=std::unexpected("weather_search_failed");
        try {
            if (!job.cancelled->load()) {
                if (job.kind==Kind::Search) cities=source_->search(job.query,job.cancelled);
                else weather=source_->fetch(job.city,job.cancelled);
            }
        } catch (...) { /* Transport exceptions become a visible recoverable failure. */ }
        std::lock_guard lock(mutex_); active_.reset();
        if (stopping_ || paused_ || job.cancelled->load() || job.generation != generation_) continue;
        if (job.kind==Kind::Search) {
            if (job.sequence!=search_sequence_) continue;
            if (cities) {
                std::vector<City> filtered;
                for (const auto &city:*cities) if (valid_city(city) && filtered.size()<max_search_results &&
                    std::none_of(filtered.begin(),filtered.end(),[&](const auto &c){return c.id==city.id;})) filtered.push_back(city);
                cities=std::move(filtered);
            }
            search_result_=std::move(cities); search_completed_generation_=job.generation;
        } else {
            if (weather && (weather->city_id!=job.city.id || weather->city!=job.city.name)) weather=std::unexpected("weather_city_mismatch");
            if (job.kind==Kind::Weather && (job.sequence!=weather_sequence_ || job.city!=selected_)) continue;
            if (weather) { weather->stale=false; cache_.insert_or_assign(job.city.id,Cache{job.city,*weather,clock_()}); }
            else cache_.erase(job.city.id); // A failed refresh must not masquerade as live cached data.
            ++cache_revision_;
            // Selecting a city already being warmed shares that exact request.
            if (job.kind==Kind::Warm && pending_weather_ && pending_weather_->city==job.city && selected_==job.city) {
                pending_weather_.reset(); result_=weather; completed_generation_=generation_;
                status_=result_?Status::Ready:Status::Failed;
            }
            if (job.kind==Kind::Weather) {
                result_=std::move(weather); completed_generation_=job.generation;
                status_=result_?Status::Ready:Status::Failed;
            }
        }
    }
}
}
