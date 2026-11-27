#pragma once
#include <cstddef>
#include <cstdint>
struct esp_app_desc_t {
    const char *version;
    std::uint8_t app_elf_sha256[32]{};
};
const esp_app_desc_t *esp_app_get_description();
int esp_app_get_elf_sha256(char*,size_t);
