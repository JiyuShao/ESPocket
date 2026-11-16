#pragma once
#include "esp_err.h"
#include "freertos/FreeRTOS.h"
#include "lvgl.h"
constexpr UBaseType_t ESP_LV_ADAPTER_DEFAULT_TASK_PRIORITY=5;
esp_err_t esp_lv_adapter_lock(int);
void esp_lv_adapter_unlock();
