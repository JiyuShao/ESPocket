#pragma once
void host_log(const char*,const char*,const char*,...);
#define ESP_LOGI(tag,...) host_log("I",tag,__VA_ARGS__)
#define ESP_LOGW(tag,...) host_log("W",tag,__VA_ARGS__)
#define ESP_LOGE(tag,...) host_log("E",tag,__VA_ARGS__)
#define ESP_LOGD(tag,...) host_log("D",tag,__VA_ARGS__)
