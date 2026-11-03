#pragma once

#include <expected>
#include <functional>
#include <condition_variable>
#include <memory>
#include <mutex>
#include <string>
#include <thread>

namespace espocket::weather {
struct Snapshot {
    std::string city;
    std::string condition;
    std::string icon; // Original Weather image resource ID (e.g. icon_rain).
    int temperature_c = 0;
    int high_c = 0;
    int low_c = 0;
    int humidity_percent = 0;
    bool stale = false;
};

class Source {
public:
    virtual ~Source() = default;
    virtual std::expected<Snapshot, std::string> fetch() = 0;
};

std::shared_ptr<Source> make_open_meteo_source();

class Worker {
public:
    enum class Status { Stopped, Loading, Ready, Failed };
    explicit Worker(std::shared_ptr<Source> source);
    ~Worker();
    Worker(const Worker &) = delete;
    Worker &operator=(const Worker &) = delete;
    std::expected<void, std::string> start(uint64_t generation);
    std::expected<void, std::string> pause();
    std::expected<void, std::string> resume(uint64_t generation);
    std::expected<void, std::string> stop();
    void refresh(uint64_t generation);
    std::expected<Snapshot, std::string> take_result(uint64_t generation);
    Status status() const;
private:
    void run() noexcept;
    std::shared_ptr<Source> source_;
    mutable std::mutex mutex_;
    std::condition_variable wake_;
    std::thread thread_;
    bool stopping_ = false;
    bool paused_ = false;
    bool pending_ = false;
    uint64_t generation_ = 0;
    uint64_t request_ = 0;
    uint64_t completed_generation_ = 0;
    std::expected<Snapshot, std::string> result_ = std::unexpected("weather_not_loaded");
    Status status_ = Status::Stopped;
};
}
