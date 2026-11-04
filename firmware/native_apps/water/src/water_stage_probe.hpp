#pragma once
#if defined(ESP_PLATFORM) && __has_include("sdkconfig.h")
#include "sdkconfig.h"
#endif
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
#include <array>
#include <cstddef>
#include <cstdint>
#include <mutex>
namespace espocket::water::stage_probe {
// Internal worker/solver events only: neither displayed frames nor panel/DMA completion.
enum class Stage : uint8_t {
    submitted, coalesced, submit_rejected, pool_wait_begin, pool_wait, solver, raster,
    published, taken, publish_rejected, input_cancelled, pause_requested, resumed,
    stop_requested, stopped, count
};
enum Flags : uint32_t {
    not_painted = 1, cancelled = 2, paused = 4, stopping = 8,
    generation_changed = 16, unavailable = 32, clock_reversed = uint32_t{1} << 31
};
inline constexpr size_t capacity = 64;
struct Event {
    Stage stage{};
    uint64_t sequence = 0, generation = 0, end_us = 0, duration_us = 0;
    uint32_t flags = 0;
};
struct Totals { uint64_t count = 0, duration_us = 0, maximum_us = 0; };
struct Snapshot {
    // Events are oldest first. Counters/sequence saturate, never wrap. Once full,
    // the ring overwrites the oldest event; overwritten counts those replacements.
    std::array<Event, capacity> events{};
    std::array<Totals, static_cast<size_t>(Stage::count)> totals{};
    size_t size = 0;
    uint64_t overwritten = 0, sequence = 0, saturated_additions = 0;
};
// Private stopped-worker summary: all totals span this Worker lifetime and all
// cancellation generations. Run is a saturating successful-start index; generation
// identifies the final stop request, not the attribution of cumulative totals.
// Returns required bytes excluding NUL (snprintf semantics), never allocates.
inline constexpr size_t summary_capacity = 1024;
size_t format_summary(char *buffer, size_t size, const Snapshot &, uint64_t run, uint64_t generation);
class Probe {
public:
    using Clock = uint64_t (*)();
    explicit Probe(Clock clock = monotonic_us) : clock_(clock) {}
    uint64_t now() const { return clock_(); }
    void record(Stage, uint64_t generation, uint32_t flags = 0);
    void finish(Stage, uint64_t generation, uint64_t start_us, uint32_t flags = 0);
    Snapshot snapshot() const;
private:
    static uint64_t monotonic_us();
    void append(Stage, uint64_t, uint64_t end_us, uint64_t duration_us, uint32_t);
    void add(uint64_t &, uint64_t);
    Clock clock_;
    mutable std::mutex mutex_;
    Snapshot state_{};
    size_t next_ = 0;
};
// A binding is confined to the thread executing advance(), including exceptional
// unwinding. Standalone Simulation callers have no binding and produce no events.
class Binding {
public:
    Binding(Probe &, uint64_t generation);
    ~Binding();
    Binding(const Binding &) = delete;
    Binding &operator=(const Binding &) = delete;
private:
    Probe *previous_;
    uint64_t previous_generation_;
};
class Span {
public:
    explicit Span(Stage);
    ~Span();
    Span(const Span &) = delete;
    Span &operator=(const Span &) = delete;
private:
    Probe *probe_;
    Stage stage_;
    uint64_t generation_, start_;
};
}
#endif
