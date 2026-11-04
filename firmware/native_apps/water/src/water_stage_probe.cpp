#include "water_stage_probe.hpp"
#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
#include "esp_timer.h"
#include <algorithm>
#include <limits>
#include <cinttypes>
#include <cstdio>
namespace espocket::water::stage_probe {
namespace {
thread_local Probe *active = nullptr;
thread_local uint64_t active_generation = 0;
}
size_t format_summary(char *buffer, size_t size, const Snapshot &s, uint64_t run, uint64_t generation)
{
    const auto &solver = s.totals[static_cast<size_t>(Stage::solver)];
    const auto &raster = s.totals[static_cast<size_t>(Stage::raster)];
    const auto &pool = s.totals[static_cast<size_t>(Stage::pool_wait)];
    const auto count = [&](Stage stage) { return s.totals[static_cast<size_t>(stage)].count; };
    // No event-ring dump or allocation. Wall spans include scheduling waits;
    // publish/take are worker boundaries, never display or visible-frame counts.
    const int length = std::snprintf(buffer, size,
        "water_probe lifetime_cumulative run=%" PRIu64 " generation=%" PRIu64
        " seq=%" PRIu64 " overwritten=%" PRIu64 " saturated=%" PRIu64
        " submit=%" PRIu64 " coalesced=%" PRIu64 " submit_rejected=%" PRIu64
        " publish=%" PRIu64 " take=%" PRIu64 " publish_rejected=%" PRIu64
        " solver_wall_us(n,sum,max)=%" PRIu64 ",%" PRIu64 ",%" PRIu64
        " raster_wall_us(n,sum,max)=%" PRIu64 ",%" PRIu64 ",%" PRIu64
        " pool_wait_wall_us(n,sum,max)=%" PRIu64 ",%" PRIu64 ",%" PRIu64,
        run, generation, s.sequence, s.overwritten, s.saturated_additions,
        count(Stage::submitted), count(Stage::coalesced), count(Stage::submit_rejected),
        count(Stage::published), count(Stage::taken), count(Stage::publish_rejected),
        solver.count, solver.duration_us, solver.maximum_us,
        raster.count, raster.duration_us, raster.maximum_us,
        pool.count, pool.duration_us, pool.maximum_us);
    return length < 0 ? 0 : static_cast<size_t>(length);
}
uint64_t Probe::monotonic_us() { return static_cast<uint64_t>(esp_timer_get_time()); }
void Probe::add(uint64_t &target, uint64_t value)
{
    constexpr auto limit = std::numeric_limits<uint64_t>::max();
    if (value > limit - target) {
        target = limit;
        if (state_.saturated_additions != limit) ++state_.saturated_additions;
    } else target += value;
}
void Probe::append(Stage stage, uint64_t generation, uint64_t end, uint64_t duration, uint32_t flags)
{
    const auto index = static_cast<size_t>(stage);
    if (index >= state_.totals.size()) return;
    std::lock_guard lock(mutex_);
    add(state_.sequence, 1);
    auto &total = state_.totals[index];
    add(total.count, 1); add(total.duration_us, duration);
    total.maximum_us = std::max(total.maximum_us, duration);
    if (state_.size == capacity) add(state_.overwritten, 1);
    else ++state_.size;
    state_.events[next_] = {stage, state_.sequence, generation, end, duration, flags};
    next_ = (next_ + 1) % capacity;
}
void Probe::record(Stage stage, uint64_t generation, uint32_t flags)
{
    append(stage, generation, now(), 0, flags);
}
void Probe::finish(Stage stage, uint64_t generation, uint64_t start, uint32_t flags)
{
    const auto end = now();
    append(stage, generation, end, end >= start ? end - start : 0,
           flags | (end < start ? Flags::clock_reversed : 0u));
}
Snapshot Probe::snapshot() const
{
    std::lock_guard lock(mutex_);
    auto result = state_;
    const auto first = state_.size == capacity ? next_ : 0;
    for (size_t i = 0; i < state_.size; ++i) result.events[i] = state_.events[(first + i) % capacity];
    return result;
}
Binding::Binding(Probe &probe, uint64_t generation)
    : previous_(active), previous_generation_(active_generation)
{
    active = &probe; active_generation = generation;
}
Binding::~Binding() { active = previous_; active_generation = previous_generation_; }
Span::Span(Stage stage)
    : probe_(active), stage_(stage), generation_(active_generation), start_(probe_ ? probe_->now() : 0) {}
Span::~Span() { if (probe_) probe_->finish(stage_, generation_, start_); }
}
#endif
