#pragma once

#include "esp_err.h"
#include <cstdint>

struct esp_partition_t;

// The Host assembly has no flash partition to attest.
inline esp_err_t esp_partition_get_sha256(const esp_partition_t *, std::uint8_t *)
{
    return ESP_ERR_NOT_SUPPORTED;
}
