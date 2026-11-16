#pragma once

#include <atomic>
#include <cstdint>
#include <expected>
#include <string>

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

namespace espocket {

class PowerKeyMonitor {
public:
    PowerKeyMonitor() = default;
    ~PowerKeyMonitor();

    PowerKeyMonitor(const PowerKeyMonitor &) = delete;
    PowerKeyMonitor &operator=(const PowerKeyMonitor &) = delete;

    std::expected<void, std::string> start();
    void stop();
    bool take_short_press();
    bool take_ai_press();

private:
    static void task_entry(void *arg);
    void run();
    bool read_pressed(bool &pressed);

    std::atomic<TaskHandle_t> task_ = nullptr;
    std::atomic_bool running_ = false;
    std::atomic<uint32_t> pending_short_presses_ = 0;
    std::atomic_bool pending_ai_press_ = false;
};

} // namespace espocket
