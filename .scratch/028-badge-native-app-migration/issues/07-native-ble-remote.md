# 07 — 迁移蓝牙遥控 Native App

**What to build:** 一个蓝牙遥控 Native App 提供触控板和空中鼠标两种模式，使用现有导航、GUI、IMU 与 BLE Owner。

**Blocked by:** [10 自绘与多点接入](10-native-content-and-pointer-seam.md)； [02 源码/GUI/触摸核查](02-source-and-gui-boundary.md)、[03 生命周期/活动](03-system-lifecycle-and-activity.md)、[04 IMU](04-imu-capability.md)、[05 HID](05-ble-hid-capability.md)。

**Status:** resolved

- [x] 原作鼠标交互经 02 的公开触摸能力适配：移动、点击、拖动、滚动及两种模式；中文界面、连接状态与重试入口保持可操作，不迁入原作 Home handle。
- [x] 首次手动配对，后续打开 App 尝试重连已配对电脑；开机不自动启动遥控。保留主机切换和按电脑保存灵敏度，设备管理以明确入口/确认忘记配对，取消隐藏长按清空。
- [x] Quick Settings 暂停输入、释放持有状态并保留连接；息屏/Home 释放输入并断开。原因在 Paused 期间变化也生效，不能只依赖第一次 on_pause。
- [x] 恢复同次 App 时保留模式，清除移动队列、拖动/长按状态和旧采样；必要校准期间不发送运动，不补发暂停期间输入。息屏恢复尝试重连，连接失败可重试。
- [x] 全局系统手势优先，待决下拉不产生 HID 输入；取消/丢失触摸、模式切换、主机切换与实例停止不会留下按键或旧鼠标报告。
- [x] 仅有效前台遥控输入报告活动；IMU 不可用时明确提示并可切回触控板，不注入模拟值。App 不关闭 Wi-Fi，不创建新的蓝牙/采样 Owner。
- [x] on_stop 和失败清理撤销订阅、timer 与资源，迟到连接或输入不会作用于新实例；不增加 AI 鼠标/配对操作接口或后台遥控。
- [x] host 验证上述输入状态与失败路径，运行 firmware 检查。macOS/Windows 实际体验归 [09](09-device-acceptance.md)。

## Comments

2026-10-09：原作 LVGL timers 不由 Core Paused 自动冻结，需显式适配。重连不是强制电脑接入，配对与 HID 报告需独立硬件证据。

2026-10-12：自绘与经过系统仲裁的多点接入由 [10](10-native-content-and-pointer-seam.md) 持有，属于本票实施前置。不得直接编入原作全局 LVGL/driver_data 路径来绕过该依赖。

2026-10-15：已交付离线 Native App、触控板/空中鼠标状态机和受控输入清理；标准 HID endpoint 尚不可用，因此不会发送伪造 GATT 数据。实现边界见 [蓝牙遥控 README](../../../firmware/native_apps/ble_remote/README.md)，实际连接与主机验收仍归 [09](09-device-acceptance.md)。

2026-10-15：核对当前实现，拖动持键、主机切换/持久灵敏度、配对管理/重试 UI 和按不同暂停原因处理连接尚未完成，不能归类为仅差真机。后端接入边界及 Endpoint 需要补充的 readiness/释放结果见 [Owner 核查](../records/2026-10-15-hid-owner-integration.md)。当前 host 中命名含 drag 的测试只覆盖移动，不是按住拖动证据。

## Resolution

2026-10-15：交付真实 Endpoint 接入、触控板／gyro 模式、长按持键拖动、校准、主机切换／持久灵敏度、明确配对和确认忘记；Quick Settings 保留连接、息屏／Home 断开，暂停原因升级及旧实例输入均有实际 App 代码回归。实际主机效果仍由 09 验收。最终检查与候选身份见 [硬件后端与离线收尾记录](../records/2026-10-15-hardware-backends-and-offline-closure.md)。本结论替代 Comments 中早期“尚未实现”的阶段状态，不改写历史记录。
