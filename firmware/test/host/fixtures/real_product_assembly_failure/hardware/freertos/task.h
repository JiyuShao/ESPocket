#pragma once
#include "FreeRTOS.h"
void vTaskDelay(TickType_t);
BaseType_t xTaskCreate(void(*)(void*),const char*,uint32_t,void*,UBaseType_t,TaskHandle_t*);
void vTaskDelete(TaskHandle_t);
void xTaskNotifyGive(TaskHandle_t);
uint32_t ulTaskNotifyTake(BaseType_t,TickType_t);
TickType_t xTaskGetTickCount();
UBaseType_t uxTaskGetStackHighWaterMark(TaskHandle_t);
UBaseType_t uxTaskPriorityGet(TaskHandle_t);
void vTaskPrioritySet(TaskHandle_t,UBaseType_t);
