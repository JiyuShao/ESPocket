#pragma once
#include <cstdint>
#include <cstddef>
struct HostTask;
struct HostQueue;
struct HostSemaphore;
using TaskHandle_t = HostTask *;
using QueueHandle_t = HostQueue *;
using SemaphoreHandle_t = HostSemaphore *;
using TickType_t = uint32_t;
using UBaseType_t = unsigned;
using BaseType_t = int;
using StackType_t = uint32_t;
constexpr int pdTRUE=1,pdFALSE=0,pdPASS=1,pdFAIL=0;
constexpr TickType_t portMAX_DELAY = UINT32_MAX;
constexpr unsigned portTICK_PERIOD_MS = 1;
#define pdMS_TO_TICKS(value) (value)
