#pragma once
#include "espocket/water_simulation.hpp"
#include "water_stage_probe.hpp"
#include <condition_variable>
#include <expected>
#include <mutex>
#include <optional>
#include <string>
#include <thread>
namespace espocket::water {
// One App-owned worker, two bounded image slots and one coalesced pending update.
// No GUI or AppContext access occurs on the worker.
class Worker {
public:
    enum class Status { Stopped, Starting, Ready, Failed };
    Worker() = default;
    ~Worker();
    Worker(const Worker &) = delete;
    Worker &operator=(const Worker &) = delete;
    std::expected<void, std::string> start();
    std::expected<void, std::string> pause();
    std::expected<void, std::string> resume();
    std::expected<void, std::string> stop();
    void submit(uint64_t now_ms, Impulse, Gravity gravity = {});
    void cancel_input();
    std::shared_ptr<const Frame> take_frame();
    Status status() const;
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
    // Package-private diagnostic read; no transport/UI and no Worker mutex needed.
    stage_probe::Snapshot stage_snapshot() const { return probe_.snapshot(); }
#endif
private:
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
    stage_probe::Probe probe_;
    uint64_t latest_probe_generation_ = 0;
    uint64_t probe_run_ = 0;
    bool probe_summary_pending_ = false;
    void emit_joined_probe_summary();
#endif
    void run() noexcept;
    void request_stop();
    struct Update { uint64_t now_ms = 0; Impulse touch; Gravity gravity; };
    mutable std::mutex mutex_;
    std::condition_variable wake_, settled_;
    std::thread thread_;
    std::atomic_bool cancelled_{false};
    bool paused_ = false, stopping_ = false, busy_ = false;
    uint64_t generation_ = 0;
    Status status_ = Status::Stopped;
    std::optional<Update> pending_;
    std::shared_ptr<const Frame> latest_;
};
}
