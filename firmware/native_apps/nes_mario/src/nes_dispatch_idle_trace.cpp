#include "nes_dispatch_idle_trace.hpp"

#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
#include "esp_attr.h"
#include "esp_freertos_hooks.h"
#include "esp_timer.h"

using espocket::mario::fixture::Trace;
extern "C" {
constinit DRAM_ATTR Trace espocket_nes_trace_snapshot_v1;
}

namespace espocket::mario::fixture {
namespace {
bool idle() noexcept {
    auto &trace = espocket_nes_trace_snapshot_v1;
    const auto epoch = trace.epoch.load(std::memory_order_acquire);
    if (trace.armed.load(std::memory_order_acquire)) {
        trace.record(epoch, Idle, static_cast<uint64_t>(esp_timer_get_time()));
    }
    // Preserve the normal Idle wait-for-interrupt behavior; never feed TWDT.
    return true;
}
} // namespace

void stop() noexcept {
    auto &trace = espocket_nes_trace_snapshot_v1;
    trace.disarm();
    if (trace.registered.load(std::memory_order_acquire)) {
        trace.registered.store(0, std::memory_order_release);
        esp_deregister_freertos_idle_hook_for_cpu(idle, 1);
    }
    // Storage remains static even if an already-entered idle callback returns late.
}

void start() noexcept {
    stop();
    auto &trace = espocket_nes_trace_snapshot_v1;
    if (trace.freeze.load(std::memory_order_acquire)) return;
    const auto result = esp_register_freertos_idle_hook_for_cpu(idle, 1);
    trace.registration_error.store(static_cast<uint32_t>(result), std::memory_order_relaxed);
    if (result != 0) return; // Unavailable measurement, never starvation evidence.
    trace.registered.store(1, std::memory_order_release);
    if (!trace.arm()) stop();
}
} // namespace espocket::mario::fixture

// Private optional hook used only by the two patched components in test images.
extern "C" void espocket_nes_fixture_event(uint32_t event, uint32_t detail) noexcept {
    auto &trace = espocket_nes_trace_snapshot_v1;
    const auto epoch = trace.epoch.load(std::memory_order_acquire);
    if (trace.armed.load(std::memory_order_acquire) && xPortGetCoreID() == 1) {
        trace.record(epoch, event, static_cast<uint64_t>(esp_timer_get_time()), detail);
    }
}

// SDK weak ISR extension. Inline 32-bit store only; no logging, clocks or locks.
extern "C" void IRAM_ATTR esp_task_wdt_isr_user_handler(void) {
    espocket_nes_trace_snapshot_v1.freeze.store(1, std::memory_order_release);
}
#endif
