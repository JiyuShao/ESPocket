#pragma once
#include "esp_err.h"
enum esp_reset_reason_t { ESP_RST_UNKNOWN,ESP_RST_POWERON,ESP_RST_EXT,ESP_RST_USB };
esp_reset_reason_t esp_reset_reason();
void esp_restart();
