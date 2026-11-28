#pragma once

#include <cstddef>
#include <cstdint>
#include <atomic>
#include <expected>
#include <functional>
#include <mutex>
#include <optional>
#include <string>
#include <vector>

#include "espocket/test_input_queue.hpp"

namespace espocket {

struct TouchInputStep {
    int32_t x = 0;
    int32_t y = 0;
    uint32_t elapsed_ms = 0;
    bool pressed = true;
};

struct TouchInputContext {
    uint64_t foreground_token = 0;
    uint64_t cancellation_epoch = 0;
};

// start() admits requests from other tasks; only the input worker calls
// tick(), cancel(), and release_delivered(). It may also start a trace itself.
// After that worker has joined, its owner may cancel any remaining trace.
// The shared queue arbitrates against System PWR. No callback holds the admission lock.
// Sink sends raw input; cleanup must remove the override before releasing the slot.
class TouchInputSequence {
public:
    using Sink = std::function<std::expected<void, std::string>(const TouchInputStep &, bool first)>;
    using Cleanup = std::function<std::expected<void, std::string>(bool cancelled)>;
    using Prepare = std::function<std::expected<void, std::string>(const TouchInputStep &)>;
    static constexpr uint32_t MIN_STEP_MS = 40;
    static constexpr uint32_t MAX_DURATION_MS = 2'000;
    static constexpr uint32_t DEADLINE_GRACE_MS = 500;

    TouchInputSequence(TestInputQueue &queue, Sink sink, Cleanup cleanup, Prepare prepare = {});
    std::expected<void, std::string> start(std::vector<TouchInputStep> steps,
                                         int32_t width, int32_t height, uint64_t now_ms,
                                         TouchInputContext context = {});
    std::expected<void, std::string> tick(uint64_t now_ms);
    std::expected<void, std::string> cancel();
    bool active() const;
    TouchInputContext context() const;
    bool release_delivered() const;

private:
    std::expected<void, std::string> clean();
    void consume_pending();
    struct Pending {
        std::vector<TouchInputStep> steps;
        uint64_t started_ms;
    };
    TestInputQueue &queue_;
    Sink sink_;
    Cleanup cleanup_;
    Prepare prepare_;
    mutable std::mutex admission_mutex_;
    std::optional<Pending> pending_;
    TouchInputContext context_;
    std::atomic_bool active_ = false;
    // Execution state below belongs exclusively to the input worker.
    std::vector<TouchInputStep> steps_;
    size_t next_ = 0;
    unsigned prepared_ = 0;
    uint64_t started_ms_ = 0;
    uint64_t delivered_ms_ = 0;
    bool cleaning_ = false;
    bool cancelled_ = false;
};

} // namespace espocket
