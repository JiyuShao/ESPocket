#pragma once

#if defined(ESP_PLATFORM)
#include "sdkconfig.h"
#endif

#if defined(CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST) && CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST
#include <atomic>
#include <cstdint>
#if defined(ESP_PLATFORM) && defined(__XTENSA__)
#include "esp_cpu.h"
#endif

// Private test-candidate storage. This is neither a command nor a product API.
namespace espocket::mario::fixture {
// GCC atomic load/store builtins are inline 32-bit operations under the actual
// ESP32-S3 -mdisable-hardware-atomics ABI. RMW uses the SDK internal-DRAM CAS.
// No target Trace may be allocated outside the one fixed DRAM_ATTR instance.
inline __attribute__((always_inline)) void publication_fence() noexcept {
#if defined(ESP_PLATFORM) && defined(__XTENSA__)
    asm volatile("memw" ::: "memory");
#else
    std::atomic_thread_fence(std::memory_order_seq_cst);
#endif
}
struct alignas(4) Word32 {
#if defined(ESP_PLATFORM) && defined(__XTENSA__)
    uint32_t value{0};
    inline __attribute__((always_inline)) uint32_t load(
            std::memory_order order = std::memory_order_acquire) const noexcept {
        if (order == std::memory_order_relaxed) return __atomic_load_n(&value, __ATOMIC_RELAXED);
        return __atomic_load_n(&value, __ATOMIC_ACQUIRE);
    }
    inline __attribute__((always_inline)) void store(uint32_t next,
            std::memory_order order = std::memory_order_release) noexcept {
        if (order == std::memory_order_relaxed) __atomic_store_n(&value, next, __ATOMIC_RELAXED);
        else __atomic_store_n(&value, next, __ATOMIC_RELEASE);
    }
    bool try_set(uint32_t expected, uint32_t next) noexcept {
        publication_fence();
        const bool acquired = esp_cpu_compare_and_set(&value, expected, next);
        publication_fence();
        return acquired;
    }
#else
    std::atomic<uint32_t> value{0};
    uint32_t load(std::memory_order order = std::memory_order_acquire) const noexcept {
        return value.load(order);
    }
    void store(uint32_t next, std::memory_order order = std::memory_order_release) noexcept {
        value.store(next, order);
    }
    bool try_set(uint32_t expected, uint32_t next) noexcept {
        return value.compare_exchange_strong(expected, next, std::memory_order_acq_rel);
    }
#endif
    operator uint32_t() const noexcept { return load(); }
    // Requires one serialized owner, or Trace writer admission. Not a shared RMW.
    uint32_t increment_owned() noexcept {
        const auto old = load(std::memory_order_relaxed);
        store(old + 1, std::memory_order_relaxed);
        return old;
    }
};
static_assert(sizeof(Word32) == 4 && alignof(Word32) == 4);
struct Writer {
    Word32 word;
    bool test_and_set(std::memory_order = std::memory_order_acquire) noexcept {
        return !word.try_set(0, 1);
    }
    void clear(std::memory_order = std::memory_order_release) noexcept {
        word.store(0, std::memory_order_release);
    }
};
constexpr uint32_t TRACE_CAPACITY = 256;
enum Event : uint32_t { DispatchEnter = 1, DispatchExit, SleepCallEnter, SleepCallExit,
                       FrameEnter, FrameExit, EmulateEnter, EmulateExit, Idle };
struct Slot {
    Word32 version{}, epoch{}, event{}, low_us{}, high_us{}, detail{};
};
struct Stamp {
    Word32 low_us{}, high_us{}, count{};
    void set(uint64_t us) noexcept {
        low_us.store(static_cast<uint32_t>(us), std::memory_order_relaxed);
        high_us.store(static_cast<uint32_t>(us >> 32), std::memory_order_relaxed);
        count.increment_owned();
    }
};
// Each lane has a source-backed serialized producer: SystemApp lifecycle;
// SvcNES0 dispatch/sleep; NES frame strand (may migrate between workers); CPU1
// Idle. Do not reuse a lane for a concurrent or recursive producer. Never reset
// on arm: late callbacks cannot lose a lifetime drop across an epoch boundary.
struct DropCounters {
    Word32 lifecycle{}, dispatch{}, frame{}, idle{};
    void increment_event(uint32_t event) noexcept {
        if (event == Idle) idle.increment_owned();
        else if (event <= SleepCallExit) dispatch.increment_owned();
        else frame.increment_owned();
    }
    uint32_t load() const noexcept {
        return lifecycle.load() + dispatch.load() + frame.load() + idle.load();
    }
    operator uint32_t() const noexcept { return load(); }
};
struct Trace {
    const uint32_t schema = 2, capacity = TRACE_CAPACITY;
    Word32 armed{}, epoch{}, freeze{}, registered{}, registration_error{};
    Word32 sequence{}, overwritten{};
    DropCounters dropped;
    Writer writer;
    Word32 writing{}; // Halted readers reject header stamps while nonzero.
    Stamp last_idle, dispatch_enter, dispatch_exit, frame_enter, frame_exit, emulate_enter, emulate_exit;
    Slot slots[TRACE_CAPACITY];

    bool arm() noexcept {
        armed.store(0, std::memory_order_release);
        if (writer.test_and_set(std::memory_order_acquire)) {
            dropped.lifecycle.increment_owned();
            return false;
        }
        if (freeze.load(std::memory_order_acquire) ||
                epoch.load(std::memory_order_relaxed) == UINT32_MAX ||
                sequence.load(std::memory_order_relaxed) >= 0x3fffffffU) {
            writer.clear(std::memory_order_release);
            return false;
        }
        writing.store(1, std::memory_order_relaxed);
        publication_fence();
        // Monotonic sequence/epoch; old slots are never relabeled as new data.
        epoch.increment_owned(); // Freeze is terminal for this boot; never clear it here.
        last_idle.count.store(0, std::memory_order_relaxed);
        dispatch_enter.count.store(0, std::memory_order_relaxed);
        frame_enter.count.store(0, std::memory_order_relaxed);
        emulate_enter.count.store(0, std::memory_order_relaxed);
        dispatch_exit.count.store(0, std::memory_order_relaxed);
        frame_exit.count.store(0, std::memory_order_relaxed);
        emulate_exit.count.store(0, std::memory_order_relaxed);
        armed.store(1, std::memory_order_release);
        writing.store(0, std::memory_order_release);
        writer.clear(std::memory_order_release);
        return true;
    }
    void disarm() noexcept { armed.store(0, std::memory_order_release); }
    void record(uint32_t observed_epoch, uint32_t event, uint64_t us, uint32_t detail = 0) noexcept {
        if (!armed.load(std::memory_order_acquire) || freeze.load(std::memory_order_relaxed)) return;
        if (writer.test_and_set(std::memory_order_acquire)) {
            dropped.increment_event(event);
            return;
        }
        if (!armed.load(std::memory_order_relaxed) || freeze.load(std::memory_order_relaxed) ||
                observed_epoch != epoch.load(std::memory_order_relaxed)) {
            writer.clear(std::memory_order_release);
            return;
        }
        if (sequence.load(std::memory_order_relaxed) >= 0x3fffffffU) {
            (void)freeze.try_set(0, 2); // Exhaustion cannot overwrite a TWDT freeze=1.
            writer.clear(std::memory_order_release);
            return;
        }
        writing.store(1, std::memory_order_relaxed);
        publication_fence();
        if (event == Idle) last_idle.set(us);
        if (event == DispatchEnter) dispatch_enter.set(us);
        if (event == FrameEnter) frame_enter.set(us);
        if (event == EmulateEnter) emulate_enter.set(us);
        if (event == DispatchExit) dispatch_exit.set(us);
        if (event == FrameExit) frame_exit.set(us);
        if (event == EmulateExit) emulate_exit.set(us);
        // Idle watermark updates every callback; ring entries are throttled.
        if (event == Idle && last_idle.count.load(std::memory_order_relaxed) % 100 != 1) {
            writing.store(0, std::memory_order_release);
            writer.clear(std::memory_order_release);
            return;
        }
        const uint32_t next = sequence.increment_owned() + 1;
        if (next > TRACE_CAPACITY) overwritten.increment_owned();
        auto &slot = slots[(next - 1) % TRACE_CAPACITY];
        slot.version.store(next * 2 + 1, std::memory_order_relaxed);
        publication_fence(); // Publish invalid marker before any payload can change.
        slot.epoch.store(observed_epoch, std::memory_order_relaxed);
        slot.event.store(event, std::memory_order_relaxed);
        slot.low_us.store(static_cast<uint32_t>(us), std::memory_order_relaxed);
        slot.high_us.store(static_cast<uint32_t>(us >> 32), std::memory_order_relaxed);
        slot.detail.store(detail, std::memory_order_relaxed);
        slot.version.store(next * 2, std::memory_order_release);
        writing.store(0, std::memory_order_release);
        writer.clear(std::memory_order_release);
    }
};
static_assert(sizeof(Trace) <= 12 * 1024);
void start() noexcept;
void stop() noexcept;
} // namespace espocket::mario::fixture
extern "C" espocket::mario::fixture::Trace espocket_nes_trace_snapshot_v1;
#endif
