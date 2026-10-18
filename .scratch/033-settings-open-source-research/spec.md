# ESP32 开源系统设置页调研与复用决策

Sequence: 033

Status: resolved
Blocked by: None.

## Problem Statement

ESP32 项目的设置页形态差异很大：有的把菜单、驱动和配置模型写在同一固件里，有的把设置放在浏览器 Web UI。若只看功能截图就直接移植，ESPocket 会引入不匹配的导航事实源、持久化边界和许可证义务，当前已有的 ESP-Brookesia Settings 适配也会产生回归。

## Solution

基于第一方仓库、官方文档和许可证，比较 Meshtastic、Tasmota、WLED、Bruce、LilyGO T-Watch、LVGL 与 ESP-Brookesia。输出可复核的能力清单、UI 形态、许可证与适配成本，并决定优先扩展现有 ESP-Brookesia Settings。研究只提供决策依据，不在本 Effort 内实现页面或修改 managed component。

## User Stories

1. 维护者能从固定版本的第一方来源复核候选项目的功能、UI 形态和许可证。
2. 维护者能按 ESPocket 的真实 Owner、导航归属和产品优先级决定复用边界，而不是按页面外观移植。
3. 用户能得到有明确优先级的 Settings 功能补充清单。

## Implementation Decisions

- 保留 ESP-Brookesia Settings 的导航事实源，继续通过其 GUI、Service 和 System Core contract 扩展。
- 将 Meshtastic/Bruce 用作设备内能力分组参考，将 Tasmota/WLED 用作配网、备份恢复、升级的信息架构参考；不直接移植它们的页面栈或配置模型。
- P0 为息屏超时、电池/充电详情、设备名称、关于本机、重启和恢复出厂；P1 再评估 BLE 管理、Files、SoftAP 配网与 OTA。
- 如果官方 Settings 扩展点无法承载跨多个 ESPocket Service 的事务流程，再创建复用 Brookesia/LVGL 的 ESPocket 自有 Settings App，并遵守 ADR-0012。

## Testing Decisions

- 调研记录必须包含第一方来源、许可证链接、固定 commit 和本地 ESP-Brookesia 版本证据。
- 修改 Markdown 后运行 `python3 scripts/docs/check.py --markdown`。
- 本 Effort 不宣称外部仓库的最新状态、构建通过或许可证法律意见；正式引入前重新锁定目标 commit 并做合规审查。

## Out of Scope

- 不实现 Settings 页面、配网向导、BLE 配对、Files、OTA 或恢复出厂流程。
- 不修改 `firmware/managed_components` 中的生成依赖。
- 不把第三方页面截图、未固定分支或匿名下载接口当作可复用实现证据。

## Tickets

本 Effort 为调研与决策记录，暂不创建实现 ticket；后续实现应按 P0/P1 优先级另立 ticket。

## Further Notes

本次调研记录：[2026-10-17 ESP32 开源设置页调研](records/2026-10-17-open-source-settings-survey.md)。

相关 ADR、产品契约和架构约束见 [ADR-0012](../../docs/adr/0012-official-settings-keeps-its-navigation-owner.md)。

## Resolution

结论是扩展现有 ESP-Brookesia Settings。外部项目提供能力分组和 Web 配置的信息架构参考；没有一个能直接替换 ESPocket 的导航、Service 和圆屏 Native App contract。
