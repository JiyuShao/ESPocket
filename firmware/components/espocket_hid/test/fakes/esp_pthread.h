#pragma once
#include <cstddef>
#include <string_view>
#define ESP_OK 0
struct esp_pthread_cfg_t {size_t stack_size=4096;int prio=1;const char*thread_name=nullptr;unsigned stack_alloc_caps=0;};
inline esp_pthread_cfg_t esp_pthread_get_default_config(){return {};}
inline int esp_pthread_get_cfg(esp_pthread_cfg_t*){return 0;}
inline bool test_pthread_config_failure = false;
inline unsigned test_hid_owner_stack_caps = 0;
inline int esp_pthread_set_cfg(const esp_pthread_cfg_t* config){
 if(test_pthread_config_failure) return -1;
 if(config->thread_name && std::string_view(config->thread_name)=="hid-owner")
  test_hid_owner_stack_caps=config->stack_alloc_caps;
 return 0;
}
