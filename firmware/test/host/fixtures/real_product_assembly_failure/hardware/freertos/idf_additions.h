#pragma once
#include "task.h"
BaseType_t xTaskCreateWithCaps(void(*)(void*),const char*,uint32_t,void*,UBaseType_t,TaskHandle_t*,unsigned);
void vTaskDeleteWithCaps(TaskHandle_t);
