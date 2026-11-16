#pragma once
using esp_err_t = int;
constexpr int ESP_OK = 0, ESP_FAIL = -1, ESP_ERR_NOT_SUPPORTED = 0x106;
inline const char *esp_err_to_name(int code) { return code == ESP_OK ? "ESP_OK" : "host unsupported hardware"; }
