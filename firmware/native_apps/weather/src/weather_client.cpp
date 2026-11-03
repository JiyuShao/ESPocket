#include "espocket/weather_client.hpp"

#include <chrono>
#include <condition_variable>
#include <cstdlib>
#include <cstring>
#include <optional>
#include <utility>

#ifdef ESP_PLATFORM
#include "esp_http_client.h"
#endif

namespace espocket::weather {
namespace {
class OpenMeteoSource final : public Source {
public:
    std::expected<Snapshot, std::string> fetch() override
    {
#ifdef ESP_PLATFORM
        // The original package's city/cache contract is not present in this tree. Keep a
        // documented default city and use the same Open-Meteo endpoint found in the audit.
        constexpr char url[] = "https://api.open-meteo.com/v1/forecast?latitude=39.9042&longitude=116.4074&current=temperature_2m,relative_humidity_2m,weather_code&daily=temperature_2m_max,temperature_2m_min&timezone=auto";
        char body[2048]{};
        esp_http_client_config_t config{};
        config.url = url; config.timeout_ms = 6000; config.buffer_size = sizeof(body);
        auto *client = esp_http_client_init(&config);
        if (!client) return std::unexpected("weather_http_init_failed");
        const auto cleanup = [client] { esp_http_client_cleanup(client); };
        const auto opened = esp_http_client_open(client, 0);
        if (opened < 0) { cleanup(); return std::unexpected("weather_network_unavailable"); }
        const auto fetched = esp_http_client_fetch_headers(client);
        if (fetched < 0) { esp_http_client_close(client); cleanup(); return std::unexpected("weather_response_failed"); }
        const auto read = esp_http_client_read(client, body, sizeof(body) - 1);
        esp_http_client_close(client); cleanup();
        if (read <= 0) return std::unexpected("weather_empty_response");
        body[read] = '\0';
        auto number = [&body](const char *key) -> std::optional<int> {
            const auto *at = std::strstr(body, key); if (!at) return std::nullopt;
            at = std::strchr(at, ':'); if (!at) return std::nullopt;
            char *end = nullptr; const auto value = std::strtod(at + 1, &end);
            return end == at + 1 ? std::nullopt : std::optional<int>(static_cast<int>(value));
        };
        auto temperature = number("temperature_2m");
        auto humidity = number("relative_humidity_2m");
        if (!temperature || !humidity) return std::unexpected("weather_fields_missing");
        Snapshot result; result.city = "Beijing"; result.temperature_c = *temperature;
        result.humidity_percent = *humidity; result.high_c = *temperature; result.low_c = *temperature;
        result.condition = "当前天气"; result.icon = "☀"; return result;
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
    stopping_ = paused_ = false; pending_ = true; generation_ = generation; completed_generation_ = 0;
    result_ = std::unexpected("weather_not_loaded"); status_ = Status::Loading;
    try { thread_ = std::thread([this] { run(); }); }
    catch (...) { status_ = Status::Failed; return std::unexpected("weather_worker_create_failed"); }
    wake_.notify_one(); return {};
}
std::expected<void, std::string> Worker::pause() { std::lock_guard lock(mutex_); paused_ = true; pending_ = false; return {}; }
std::expected<void, std::string> Worker::resume(uint64_t generation) { std::lock_guard lock(mutex_); paused_ = false; generation_ = generation; pending_ = true; wake_.notify_one(); return {}; }
void Worker::refresh(uint64_t generation) { std::lock_guard lock(mutex_); if (!stopping_ && !paused_) { generation_ = generation; pending_ = true; status_ = Status::Loading; wake_.notify_one(); } }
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
        uint64_t generation;
        { std::unique_lock lock(mutex_); wake_.wait(lock, [this] { return stopping_ || (!paused_ && pending_); });
            if (stopping_) return; pending_ = false; generation = generation_; }
        auto result = source_->fetch();
        std::lock_guard lock(mutex_);
        if (stopping_ || paused_ || generation != generation_) continue;
        result_ = std::move(result); completed_generation_ = generation;
        status_ = result_ ? Status::Ready : Status::Failed;
    }
}
}
