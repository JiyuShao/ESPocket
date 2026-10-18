# 03 — 修复 Settings 长文本与标题布局

**Status:** ready-for-agent

**Blocked by:** None

## Problem

统一候选 `755e7277b` 的真实设备帧显示两处布局缺陷：My device 中设备类型／名称长字符串与左侧标签重叠；Display & brightness 标题侵入返回按钮。页面采集与导航成功不代表视觉验收通过。

## Scope

修复产品 Settings 的行布局和页面标题约束，保留完整状态数据及既有返回、编辑、Owner 和持久化职责；不缩短真实板卡标识来掩盖布局问题，不修改上游 managed_components。

## Acceptance Criteria

- [ ] 检查共享页面标题和设备信息行的资源／布局约束，明确适合圆屏的换行、宽度或省略策略。
- [ ] 长板卡名、设备名与 Display & brightness 标题均不覆盖其他内容，返回按钮保持独立可点击区域。
- [ ] 验证名称编辑及取消保留原值，其他 Settings 页面与 Back／Home／Quick Settings 无回归。
- [ ] 通过所需 host/resource checks；完整构建与设备帧验证回链 02，不能使用旧镜像帧宣称修复通过。

## Evidence

来源：[统一接管记录](../records/2026-10-18-launcher-unified-integration.md)的 Settings 安全操作与重启后持久化部分。本地原始帧：`build/product-settings-device-20261018/my-device-v8/my-device.png` 和 `timeout-v8-after-settings-restart-verified/display-header.png`。

## Comments

本票只持有布局修复；[02 统一验收](02-unified-build-device-acceptance.md)继续持有候选与统一设备验收，不重复分配同一验收条件。
