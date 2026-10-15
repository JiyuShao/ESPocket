#pragma once
#include <cstddef>
#define ESP_OK 0
struct esp_pthread_cfg_t {size_t stack_size=4096;int prio=1;const char*thread_name=nullptr;unsigned stack_alloc_caps=0;};
inline esp_pthread_cfg_t esp_pthread_get_default_config(){return {};}
inline int esp_pthread_get_cfg(esp_pthread_cfg_t*){return 0;}
inline bool test_pthread_config_failure = false;
inline int esp_pthread_set_cfg(const esp_pthread_cfg_t*){return test_pthread_config_failure ? -1 : 0;}
