#pragma once
#include "esp_err.h"
esp_err_t esp_board_periph_ref_handle(const char*,void**);
esp_err_t esp_board_periph_unref_handle(const char*);
