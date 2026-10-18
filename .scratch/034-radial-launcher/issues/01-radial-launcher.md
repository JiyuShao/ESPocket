# 01 — 固定环形 Launcher 与离线验证

**What to build:** 实现原固定环形 Launcher 及离线验证。

**Status:** resolved

**Blocked by:** 无。后续设备验收由 [035/02](../../035-035-product-settings-app/issues/02-unified-build-device-acceptance.md)持有，不作为本源码与离线构建票的关闭条件。

## Scope

实现用户选定的原环形 Launcher：每组六个固定位置、中央点击循环切组、左右滑动 Release 切组、任意组内容下拉返回 Watch Face；沿用真实 Core projection 与明暗主题。

## Acceptance Criteria

- [x] 六个有界、不相交的触摸入口适配 466px 圆屏，末组保持槽位；图标失败有 fallback，长名称不滚动。
- [x] 中央点击可循环，左右滑动到边界停留，短滑与取消不切组；顶部 Quick Settings、模态输入及 Home 规则保持正确。
- [x] 切组只更新前后两组；旧固定入口、隐藏动态入口、卸载与 retired view 点击不能启动目标。
- [x] Core reconciliation 失败保留完整 view，成功替换和 stop 释放图标 lease。
- [x] 受影响回归与完整 host checks 通过，完成隔离 production 固件构建。
- [x] 交接记录包含改动位置、检查结果、候选信息和未验证边界。

## Validation Boundary

用户于 2026-10-18 明确要求不需要真机验证。此次不访问设备、不烧录，也不宣称刷新率、物理触摸或整机资源预算已实测通过。

## Resolution

环形实现与交接时的 Shell 32 项 host 回归、四个 C++ translation unit 编译完成。接管后在 Settings v6 冻结来源上合入，完整 `scripts/check.py` 单次通过：22 组、347 tests、3 skips；最初完整构建 `d362ac046` 在后续统一设备测试中发现复用缓存导致的新旧 object 混用，已拒绝并保留历史。刷新 product input 时间、实际重编依赖后产出 `354bf60ec`，App 14,554,288 bytes，分区剩余 125,776 bytes，最短复现及完整 Launcher 合成输入回归通过。随后仅修正缺字的默认图标，最终统一构建 `755e7277b` 通过，相同 App 大小与分区余量；全仓检查 22 组、348 tests、3 skips 通过。新增设备操作归属 035/02，物理触摸与真实 FPS 未验。完整候选身份与交接边界见 [035 统一记录](../../035-035-product-settings-app/records/2026-10-18-launcher-unified-integration.md)；此前失败仍保存在 [034 原始交接记录](../records/2026-10-18-radial-launcher.md)。

## Comments

2026-10-18：用户随后授权统一验收会话接管本任务。原会话不访问设备的约定保留；新增统一构建及设备操作由 035/02 持有，构建结果回链本票，真机结果不重复持有。此前 Settings 来源已产出完整候选，整合从该冻结来源叠加环形交接字节；不整包覆盖共享 checkout。
