#pragma once

#include <exception>
#include <expected>
#include <optional>
#include <string>
#include <thread>
#include <type_traits>

#include "esp_heap_caps.h"
#include "esp_pthread.h"

namespace espocket::mario {

// LittleFS reads and writes disable the Flash cache. Core callbacks use PSRAM
// stacks, so run only the file operation on a temporary internal stack and join
// before returning. No worker or internal stack remains during normal frames.
template<class Operation>
auto file_io(Operation operation) -> std::invoke_result_t<Operation>
{
    using Result = std::invoke_result_t<Operation>;
    auto previous = esp_pthread_get_default_config();
    (void)esp_pthread_get_cfg(&previous);
    auto config = esp_pthread_get_default_config();
    config.stack_size = 12 * 1024;
    config.prio = 3;
    config.thread_name = "mario-file-io";
    config.stack_alloc_caps = MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT;
    if (esp_pthread_set_cfg(&config) != ESP_OK) {
        return std::unexpected("Cannot configure NES file IO stack");
    }

    std::optional<Result> result;
    std::thread worker;
    try {
        worker = std::thread([&] {
            try {
                result.emplace(operation());
            } catch (const std::exception &error) {
                result.emplace(std::unexpected(std::string("NES file IO failed: ") + error.what()));
            }
        });
    } catch (const std::exception &) {
        (void)esp_pthread_set_cfg(&previous);
        return std::unexpected("Cannot allocate NES file IO stack");
    }
    (void)esp_pthread_set_cfg(&previous);
    worker.join();
    return std::move(*result);
}

} // namespace espocket::mario
