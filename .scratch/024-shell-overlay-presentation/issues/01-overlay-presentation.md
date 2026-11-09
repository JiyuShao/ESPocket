# 01 — 呈现 implementation 与真实 interface 回归

**What to build:** 在 CircularShell 内集中呈现、清理重试与结果交付；测试通过真实 interface 运行连续场景。

**Blocked by:** 真机覆盖恢复与触摸验收待设备返回。

**Status:** wontfix

## Acceptance

- [x] 覆盖／恢复／PWR／撤销／GUI 失败的真实实现连续场景通过。
- [x] 实际 Shell 声明与完整 implementation 编译，无源码片段抽取或假的 Shell 重声明。
- [x] 原有必要 host 回归、Markdown 与隔离完整构建通过。
- [ ] 真机视觉、触摸、显示状态与恢复验收完成。

## Comments

保留前置 021／022／023 工作与候选证据；本票不关闭启动长阶段响应缺口。

[离线结果与候选 identity](../records/2026-10-08-offline-presentation.md)。真机条件未满足，票保持开放。

2026-10-17：设备报告点击普遍失效，已定位到 SystemTop 上 Quick Settings 关闭占位页截获点击；修复及合成输入证据由[点击透传与 Native Launcher 记录](../records/2026-10-17-click-passthrough-and-native-launcher.md)持有。本轮不替代尚未取得的物理触摸、键盘／Dialog 视觉恢复整体验收。

### 2026-11-02 用户完成决定

用户确认 Shell Overlay 需求已完成，后续不再继续；既有离线实现、物理限制和失败证据保留。 未完成验收不再执行；原历史证据保留，不能据此反推新的测试通过。
