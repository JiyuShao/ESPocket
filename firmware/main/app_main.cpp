#include "esp_heap_caps.h"
#include "esp_log.h"
#include "espocket/system.hpp"

namespace {
constexpr char TAG[] = "ESPocket.System";

void log_heap(const char *phase)
{
    constexpr uint32_t internal = MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT;
    constexpr uint32_t dma = internal | MALLOC_CAP_DMA;
    constexpr uint32_t psram = MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT;
    ESP_LOGI(TAG,
        "Heap phase=%s internal_free=%zu internal_min=%zu internal_largest=%zu "
        "dma_free=%zu dma_largest=%zu psram_free=%zu psram_min=%zu psram_largest=%zu",
        phase,
        heap_caps_get_free_size(internal), heap_caps_get_minimum_free_size(internal),
        heap_caps_get_largest_free_block(internal),
        heap_caps_get_free_size(dma), heap_caps_get_largest_free_block(dma),
        heap_caps_get_free_size(psram), heap_caps_get_minimum_free_size(psram),
        heap_caps_get_largest_free_block(psram));
}
}

extern "C" void app_main()
{
    static espocket::System system;

    log_heap("before_init");
    auto init_result = system.init();
    if (!init_result) {
        ESP_LOGE(TAG, "Fatal initialization failure: %s", init_result.error().c_str());
        system.report_startup_failure(init_result.error());
        return;
    }

    log_heap("after_init");
    auto start_result = system.start();
    if (!start_result) {
        ESP_LOGE(TAG, "Fatal startup failure: %s", start_result.error().c_str());
        system.report_startup_failure(start_result.error());
        return;
    }

    ESP_LOGI(TAG, "ESPocket started");
    log_heap("started");
}
