#include "espocket/weather_client.hpp"

#include <chrono>
#include <array>
#include <cmath>
#include <condition_variable>
#include <optional>
#include <utility>

#ifdef ESP_PLATFORM
#include <boost/json.hpp>
#include "esp_http_client.h"
#include "esp_crt_bundle.h"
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

std::expected<Snapshot, std::string> parse_response(std::string_view body)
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
    result.city = "上海";
    result.temperature_c = static_cast<int>(std::lround(*temperature));
    result.high_c = static_cast<int>(std::lround(*high));
    result.low_c = static_cast<int>(std::lround(*low));
    result.humidity_percent = static_cast<int>(std::lround(*humidity));
    // WMO interpretation codes from the requested Open-Meteo current observation.
    // Resource IDs match Weather 0.2.0 weatherVisual; retain its colored PNG artwork.
    const auto wmo = static_cast<int>(*code);
    if (wmo == 0) { result.condition = "晴"; result.icon = "icon_clear"; }
    else if (wmo == 1 || wmo == 2) { result.condition = "多云"; result.icon = "icon_partly_cloudy"; }
    else if (wmo == 3) { result.condition = "阴"; result.icon = "icon_overcast"; }
    else if (wmo == 45 || wmo == 48) { result.condition = "雾"; result.icon = "icon_overcast"; }
    else if (wmo == 51 || wmo == 53 || wmo == 55 || wmo == 56 || wmo == 57) {
        result.condition = "毛毛雨"; result.icon = "icon_rain";
    } else if (wmo == 61 || wmo == 63 || wmo == 65 || wmo == 66 || wmo == 67 ||
               wmo == 80 || wmo == 81 || wmo == 82) { result.condition = "雨"; result.icon = "icon_rain"; }
    else if (wmo == 71 || wmo == 73 || wmo == 75 || wmo == 77 || wmo == 85 || wmo == 86) {
        result.condition = "雪"; result.icon = "icon_snow";
    } else if (wmo == 95 || wmo == 96 || wmo == 99) { result.condition = "雷暴"; result.icon = "icon_thunder"; }
    else { result.condition = "未知天气"; result.icon = "icon_partly_cloudy"; }
    return result;
}
#endif

class OpenMeteoSource final : public Source {
public:
    std::expected<Snapshot, std::string> fetch() override
    {
#ifdef ESP_PLATFORM
        // Weather 0.2.0 defaults to Shanghai (lifecycle.js currentCityId).
        // Persisted city selection and cache migration remain owned by tickets 04/07.
        constexpr char url[] = "https://api.open-meteo.com/v1/forecast?latitude=31.2304&longitude=121.4737&current=temperature_2m,relative_humidity_2m,weather_code&daily=temperature_2m_max,temperature_2m_min&forecast_days=1&timezone=auto";
        constexpr size_t maximum_body = 16 * 1024;
        esp_http_client_config_t config{};
        config.url = url;
        config.timeout_ms = 6000;
        config.buffer_size = 1024;
        config.crt_bundle_attach = esp_crt_bundle_attach;
        auto *client = esp_http_client_init(&config);
        if (!client) return std::unexpected("weather_http_init_failed");
        struct Cleanup {
            esp_http_client_handle_t client;
            ~Cleanup() { esp_http_client_close(client); esp_http_client_cleanup(client); }
        } cleanup{client};
        const auto opened = esp_http_client_open(client, 0);
        if (opened != ESP_OK) return std::unexpected("weather_network_unavailable");
        const auto fetched = esp_http_client_fetch_headers(client);
        if (fetched < 0) return std::unexpected("weather_response_failed");
        const auto status = esp_http_client_get_status_code(client);
        if (status != 200) return std::unexpected("weather_http_status_" + std::to_string(status));
        if (fetched > static_cast<int64_t>(maximum_body)) return std::unexpected("weather_response_too_large");
        std::string body;
        std::array<char, 1024> buffer{};
        while (true) {
            const auto read = esp_http_client_read(client, buffer.data(), buffer.size());
            if (read < 0) return std::unexpected("weather_response_failed");
            if (read == 0) break;
            if (body.size() + read > maximum_body) return std::unexpected("weather_response_too_large");
            body.append(buffer.data(), read);
        }
        if (body.empty()) return std::unexpected("weather_empty_response");
        if (!esp_http_client_is_complete_data_received(client) ||
            (fetched > 0 && body.size() != static_cast<size_t>(fetched)))
            return std::unexpected("weather_response_incomplete");
        return parse_response(body);
#else
        return std::unexpected("weather_network_requires_device");
#endif
    }
};
}

std::shared_ptr<Source> make_open_meteo_source() { return std::make_shared<OpenMeteoSource>(); }

Worker::Worker(std::shared_ptr<Source> source) : source_(std::move(source)) {}
Worker::~Worker() { stop(); }

std::expected<void, std::string> Worker::start(uint64_t generation)
{
    std::lock_guard lock(mutex_);
    if (thread_.joinable()) return std::unexpected("weather_worker_already_started");
    stopping_ = paused_ = false; pending_ = true; generation_ = generation; ++request_; completed_generation_ = 0;
    result_ = std::unexpected("weather_not_loaded"); status_ = Status::Loading;
    try { thread_ = std::thread([this] { run(); }); }
    catch (...) { status_ = Status::Failed; return std::unexpected("weather_worker_create_failed"); }
    wake_.notify_one(); return {};
}
std::expected<void, std::string> Worker::pause() { std::lock_guard lock(mutex_); paused_ = true; pending_ = false; ++request_; return {}; }
std::expected<void, std::string> Worker::resume(uint64_t generation) { std::lock_guard lock(mutex_); paused_ = false; generation_ = generation; ++request_; completed_generation_ = 0; pending_ = true; status_ = Status::Loading; wake_.notify_one(); return {}; }
void Worker::refresh(uint64_t generation) { std::lock_guard lock(mutex_); if (!stopping_ && !paused_) { generation_ = generation; ++request_; completed_generation_ = 0; pending_ = true; status_ = Status::Loading; wake_.notify_one(); } }
std::expected<Snapshot, std::string> Worker::take_result(uint64_t generation)
{
    std::lock_guard lock(mutex_);
    if (!completed_generation_ || completed_generation_ != generation) return std::unexpected("weather_result_pending");
    return result_;
}
Worker::Status Worker::status() const { std::lock_guard lock(mutex_); return status_; }
std::expected<void, std::string> Worker::stop()
{
    { std::lock_guard lock(mutex_); stopping_ = true; pending_ = false; wake_.notify_all(); }
    if (thread_.joinable()) thread_.join();
    std::lock_guard lock(mutex_); status_ = Status::Stopped; return {};
}
void Worker::run() noexcept
{
    for (;;) {
        uint64_t generation, request;
        {
            std::unique_lock lock(mutex_);
            wake_.wait(lock, [this] { return stopping_ || (!paused_ && pending_); });
            if (stopping_) return;
            pending_ = false;
            generation = generation_;
            request = request_;
        }
        auto result = source_->fetch();
        std::lock_guard lock(mutex_);
        if (stopping_ || paused_ || generation != generation_ || request != request_) continue;
        result_ = std::move(result); completed_generation_ = generation;
        status_ = result_ ? Status::Ready : Status::Failed;
    }
}
}
