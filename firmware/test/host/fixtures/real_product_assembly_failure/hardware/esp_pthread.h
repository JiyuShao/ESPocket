#pragma once
#include <cstddef>
#include "esp_err.h"
// Host pthreads provide execution; ESP stack-capability/priority policy is not emulated.
struct esp_pthread_cfg_t {size_t stack_size=0;int prio=0;const char *thread_name=nullptr;unsigned stack_alloc_caps=0;};
inline thread_local esp_pthread_cfg_t host_pthread_config;
inline esp_pthread_cfg_t esp_pthread_get_default_config(){return {};}
inline esp_err_t esp_pthread_get_cfg(esp_pthread_cfg_t *out){*out=host_pthread_config;return ESP_OK;}
inline esp_err_t esp_pthread_set_cfg(const esp_pthread_cfg_t *config){host_pthread_config=*config;return ESP_OK;}
