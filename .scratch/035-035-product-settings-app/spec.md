# ESPocket 产品设置应用

Sequence: 035

Status: active
Blocked by: [03 Settings 长文本布局](issues/03-settings-long-text-layout.md)；[02 统一设备验收](issues/02-unified-build-device-acceptance.md)已完成本轮自动测试，仍保留 Weather 导航与偶发输入未解决项。

## Problem Statement

managed_components 中的官方 Settings 副本不能承载 ESPocket 的产品设置需求，也不能直接修改。
设备需要一个由产品 System Owner 驱动的 Settings App，覆盖息屏、电源、设备身份、系统操作和
连接管理；否则设置页会继续显示演示值，且重启、恢复出厂和 BLE 配对没有统一入口。

## Solution

复制锁定的 ESP-Brookesia Settings 0.8.3 到产品组件 `firmware/components/espocket_settings`，
保留 System Core/GUI/Service contract，并通过 `ProductSettingsBridge` 接入 ESPocket System。
产品 Settings 负责页面和交互，System 负责真实状态、持久化和副作用；不修改
`firmware/managed_components`，也不提交代码。

## User Stories

1. 用户可以设置息屏时间，并在重启后保持设置。
2. 用户可以查看电池百分比、充电状态、电源来源、电压、VBUS 和充电器配置。
3. 用户可以看到真实板卡名称、编辑设备名称、查看关于本机、重启或恢复出厂。
4. 用户可以从明确的开发者选项入口开关 Developer mode，并管理 BLE 配对设备。

## Implementation Decisions

- Settings App 继续使用 ESP-Brookesia 的 JSON Screen/Flow 和 System Core 生命周期。
- 息屏和设备名称持久化在 `espocket.prod`；恢复出厂清除产品设置、应用设置、Wi-Fi 和开发者模式。
- BLE Remote 与 Settings 共用同一 HID Endpoint；BLE 操作通过 System bridge 转发。
- Debug 页面从 Developer options 的明确入口进入，移除旧的三击隐藏入口。

## Testing Decisions

- 必须通过 Settings 相关 host/resource checks、Markdown checks、Settings adapter tests 和 JSON 解析；全仓 host suite 的既有失败单独记录。
- Settings C++ 源文件使用 ESP32-S3 Xtensa 编译器逐个通过；完整 ESP-IDF build 状态单独记录，不能以 host checks 代替。

## Out of Scope

BLE 主机互操作、OTA、Files、SoftAP 配网和新的 Settings 扩展 API。完整固件 Build Candidate 和静音真机验收由后续授权的 02 承接。

## Tickets

- [01 — 产品 Settings App 与 P0/P1 功能](issues/01-product-settings-app.md)
- [02 — 产品 Settings 统一构建与静音设备验收](issues/02-unified-build-device-acceptance.md)
- [03 — 修复 Settings 长文本与标题布局](issues/03-settings-long-text-layout.md)

## Further Notes

调研依据：[033 Settings 开源调研](../033-settings-open-source-research/spec.md)。
实现证据：[2026-10-18 实现与验证记录](records/2026-10-18-settings-app.md)。

## Resolution

产品 Settings 组件、System bridge、页面资源、构建入口和产品范围验证已完成；全仓 host suite 和完整固件构建的既有环境/共享工作区限制保持单独记录。

用户随后授权本会话接管统一烧录与测试，由 02 持有独立候选、静音设备证据及未验边界；01 的源码交付不作为完整构建或真机通过。

统一候选 `755e7277b` 已完整构建并部署；最终镜像的自动导航、Settings 安全操作与重启持久化、Launcher、五张表盘、八项 Native 和部分旧 App 有实际设备证据。布局缺陷、Weather 快照及偶发输入未解决，02 保持未关闭，物理和音频验收不继承自动结果。详见 [2026-10-18 统一接管记录](records/2026-10-18-launcher-unified-integration.md)。代码未提交。


## 当前授权的 Host 文档后继

[04 — Settings Native 与蓝牙配对](issues/04-settings-native-app-and-bluetooth-pairing.md)仅开放其当前声明的develop-based Host文档／PR收敛后继；固定输入与边界见[2026-11-10当前Host固定输入](records/2026-11-10-current-host-fixed-inputs.md)。源码迁移、production和设备验收按原票分别取证，历史迁移不重复实施。

本轮实际命令与结果由[2026-11-10当前Host执行记录](records/2026-11-10-current-host-recovery.md)持有；初始状态为未执行，不构成通过。
