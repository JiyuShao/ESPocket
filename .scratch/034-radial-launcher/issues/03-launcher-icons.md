# 03 — Launcher 图标与资源归属

**What to build:** 去除大白边，补齐 Native App 图标并统一系统入口图标。

**Status:** resolved

**Blocked by:** 无。

## Scope

响应用户「icon 外面有大白边，而且有的没有 icon」：绘制项目自有黑白线条 SVG，生成透明 64px PNG；系统固定入口与 fallback 由 Shell 持有，七个 Native App 在各自 manifest 声明图标，通过原 Core 图标加载与 preload/release 路径显示。Runtime／Store App 已有图标保留。

深色承托底在两个主题下保持对比，72px 承托底内显示 64px 图标，替换原 48px 图标和白底。不建立 App identity 到图案的 Shell 特判表，不修改 Core、App 安装或信任规则。

## Acceptance Criteria

- [x] 七个 Native App 均有独立图标与 manifest 声明；Shell 四个固定入口与 fallback 使用自有图像。
- [x] 生成来源和字节摘要可核查，源 SVG 与输出均提交为维护资源。
- [x] 构建阶段校验 imageSet、PNG 尺寸与 staged 字节；损坏、缺失及多余资源会拒绝。
- [x] 全仓 host checks 与隔离 production 构建通过。
- [x] 从设备最新备份迁移图标，仅增加各 App 的图标资源，不覆盖其他文件或 NVS。
- [x] 真机核对所有分组图标、启动与 Quick Settings 恢复。

## Evidence

与 [02](02-monochrome-system-ui.md) 合并部署；构建、迁移与真机结果见[统一集成记录](../records/2026-10-18-launcher-icons-and-voice-integration.md)。

## Resolution

统一固件 `77f910e7c` 已部署，七个 Native 图标首次打开 App 前均可见；三个 Launcher 分组与八个代表性 App 的启动、Quick Settings 恢复和 Home 合成输入回归通过。由最新设备卷迁移 14 个图标文件，262 个既有文件字节不变，按 ADR-0019 作废八条派生验证记录。真实触摸、游戏性能和新语音听感仍按独立验收边界处理。
