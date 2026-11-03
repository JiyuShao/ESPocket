#pragma once
#include <cstddef>
struct esp_app_desc_t { const char *version; };
const esp_app_desc_t *esp_app_get_description();
int esp_app_get_elf_sha256(char*,size_t);
