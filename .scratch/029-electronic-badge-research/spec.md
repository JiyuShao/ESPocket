# 电子吧唧开源调研与 App 方案

Sequence: 029

Status: resolved
Blocked by: None.

## Problem Statement

用户希望查找 ESP32 电子吧唧开源仓库，分析可复用实现，并为 ESPocket 设计一个吧唧 App。用户随后明确要求“先给设计，先不要动代码”。仅列举项目名称不足以判断传图、显示和动画链路是否可用。

## Solution

完成公开一手仓库检索与源码核查，形成项目对比、ESPocket 适配判断和统一展示/互动的页面、角色状态与传图草案。该 Effort 的交付范围是调研与设计建议，App 实现另行定义。

## User Stories

1. 用户能比较相关 ESP32 圆屏吧唧项目，了解各自实际传图方式、显示能力、许可与缺口。
2. 用户能评审吧唧 App 的展示、素材管理、手机导图和分阶段范围，并区分已有能力与后续开发。

## Implementation Decisions

- 只读核查公开仓库及本地源码，不修改 firmware、不构建、不访问设备。
- 用户明确一个 App、一个统一角色画面；内容以一个或多个状态和事件切换规则表达，不设置“展示 / 互动”模式切换。
- 提案采用独立 Native App，首版以单/多状态静图、轻点/计时回应与 BLE 导入验证统一体验；最终实现范围仍待收敛。
- 沿用真实 GUI、Storage、BLE 与电源 Owner；关键缺口写入调研记录，不伪装现成能力。

## Testing Decisions

- 关键项目结论引用作者说明及固定 commit 源码，区分本次源码核查和作者实测报告。
- 修改 Markdown 后运行 `python3 scripts/docs/check.py --markdown`；本次不执行 firmware 检查或设备验收。

## Out of Scope

- 实现、构建、安装或刷写吧唧 App 与手机客户端。
- 宣称开源候选在本机或目标板通过验证。
- 冻结最终协议、动画格式、帧率、容量或续航指标。

## Tickets

- [01 — 开源调研与设计草案](issues/01-research-and-design.md)

## Further Notes

- [2026-10-17 调研记录与设计草案](records/2026-10-17-electronic-badge-research.md)
- [App 产品契约](../../docs/design/product/04-app-contract.md)
- [Native 与 Runtime 共同契约](../../docs/adr/0003-native-and-runtime-share-the-system-core-contract.md)
