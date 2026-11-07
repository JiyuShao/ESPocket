#pragma once

#include "weather_city.hpp"
#include <atomic>
#include <array>
#include <condition_variable>
#include <expected>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <optional>
#include <string>
#include <thread>

namespace espocket::weather {
struct HourSlot {
    std::string local_time; // Validated city-local ISO time; never a fabricated hour.
    std::optional<int> temperature_c;
    std::optional<int> precipitation_percent;
    std::string icon; // Empty means missing/unknown WMO, not clear weather.
    bool observation = false;
};
inline constexpr size_t hourly_slot_count = 8;
using HourlyForecast = std::array<HourSlot,hourly_slot_count>;
// Original0.2.0 display indices0,3,...21 for24 samples. Short input uses only
// available distinct samples; it never repeats the last timestamp or fills0%.
HourlyForecast compact_hourly(const std::vector<HourSlot> &samples);
struct DailyForecast {
    std::string local_date;
    std::optional<int> high_c, low_c, precipitation_percent;
    std::string icon;
};
struct Details {
    std::string observed_local, timezone, sunrise_local, sunset_local, air_observed_local;
    std::optional<double> apparent_c, wind_kmh, wind_degrees, visibility_m, pressure_hpa, uv_index;
    std::optional<double> us_aqi, pm25;
    std::string air_status = "missing";
    std::array<DailyForecast,7> daily{};
};
struct Snapshot {
    std::string city;
    std::string condition;
    std::string icon;
    int temperature_c = 0;
    int high_c = 0;
    int low_c = 0;
    int humidity_percent = 0;
    bool stale = false;
    std::string city_id;
    HourlyForecast hourly{};
    Details details{};
};
using Cancellation = std::shared_ptr<std::atomic_bool>;
using Clock = std::function<uint64_t()>;
uint64_t monotonic_ms();
class Source {
public:
    virtual ~Source() = default;
    virtual std::expected<Snapshot,std::string> fetch(const City &, const Cancellation &) = 0;
    std::expected<Snapshot,std::string> fetch() { return fetch(default_city(),std::make_shared<std::atomic_bool>(false)); }
    virtual std::expected<std::vector<City>,std::string> search(std::string_view, const Cancellation &)
    { return std::unexpected("weather_search_unavailable"); }
    // May be called by the owner while fetch/search is blocked. It never frees
    // the transport; the worker retains ownership until the request returns.
    virtual void cancel() noexcept {}
};
std::shared_ptr<Source> make_open_meteo_source();

class Worker {
public:
    enum class Status { Stopped, Loading, Ready, Failed };
    explicit Worker(std::shared_ptr<Source> source, Clock clock = monotonic_ms);
    ~Worker();
    Worker(const Worker &) = delete;
    Worker &operator=(const Worker &) = delete;
    std::expected<void,std::string> start(uint64_t generation, City city = default_city());
    std::expected<void,std::string> pause();
    std::expected<void,std::string> resume(uint64_t generation);
    std::expected<void,std::string> stop();
    void select(uint64_t generation, City city);
    void refresh(uint64_t generation);
    void warm(const std::vector<City> &favorites);
    void forget(std::string_view city_id);
    void search(uint64_t generation, std::string query);
    void cancel_search();
    std::expected<Snapshot,std::string> take_result(uint64_t generation);
    std::expected<std::vector<City>,std::string> take_search_result(uint64_t generation);
    Status status() const;
    std::optional<Snapshot> cached(std::string_view city_id) const;
    std::optional<Snapshot> cached(const City &city) const;
    uint64_t cache_revision() const;
private:
    struct Cache { City city; Snapshot snapshot; uint64_t fetched_at; };
    enum class Kind { Weather, Search, Warm };
    struct Job {
        Kind kind; uint64_t generation; uint64_t sequence;
        City city; std::string query;
        Cancellation cancelled = std::make_shared<std::atomic_bool>(false);
    };
    void request_locked();
    void cancel_active_locked(std::optional<Kind> kind = std::nullopt);
    void run() noexcept;
    std::shared_ptr<Source> source_;
    Clock clock_;
    mutable std::mutex mutex_;
    std::condition_variable wake_;
    std::thread thread_;
    bool stopping_ = false, paused_ = false;
    uint64_t generation_ = 0, weather_sequence_ = 0, search_sequence_ = 0;
    uint64_t completed_generation_ = 0, search_completed_generation_ = 0;
    City selected_ = default_city();
    std::map<std::string,Cache> cache_;
    std::optional<Job> pending_weather_, pending_search_, active_;
    std::vector<City> warming_;
    std::expected<Snapshot,std::string> result_ = std::unexpected("weather_result_pending");
    std::expected<std::vector<City>,std::string> search_result_ = std::unexpected("weather_search_pending");
    Status status_ = Status::Stopped;
    uint64_t cache_revision_ = 0;
};
}
