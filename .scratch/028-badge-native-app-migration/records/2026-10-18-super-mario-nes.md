# 2026-10-18 — Super Mario NES Native App

本轮为 ESP32-S3 Touch AMOLED 1.75C 增加可见的 `espocket.app.nes_mario` Native App。NES 服务读取设备上的合法 ROM，不将 ROM 或存档提交仓库。视频配置为 466×466 圆屏内的 348×304 安全区域；QMI8658 的屏幕右方向加速度映射左右，上半屏触摸映射 A，下半屏映射 B，IMU 不可用时左右边缘触摸作为回退。PWR/Home、Quick Settings、暂停恢复和退出保存继续由 System/Core 负责。

离线证据：`firmware/native_apps/nes_mario/test/test_mario_input.py` 通过；使用临时 System Core API 适配头单独编译 `__idf_nes_mario` 通过。未套用产品补丁的普通构建会因仓库现有 `bubble_wrap` 缺少 `brookesia/gui_lvgl/native_content.hpp` 停止，且未物化的上游 System Core 不含本仓库维护的 `execution_state()`／`report_user_activity()` API；这两个阻塞与 Mario 源码无关。真机 ROM、画面裁切、帧率、触摸与倾斜方向、暂停恢复及存档仍未验收。

交互优化：将输入映射改为有状态的 `InputMapper`。倾斜左右使用 260 mg 进入、150 mg 退出的回差，减少临界值抖动；单点触摸从 B 区向 A 区滑动时锁存 B 并触发 A，支持跑动跳跃，直接从 A 区起手仍保持普通跳跃。该状态在松手、暂停、恢复和停止时清零。

