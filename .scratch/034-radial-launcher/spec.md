# Launcher 与黑白系统界面

Sequence: 034

Status: resolved
Blocked by: 无；后续统一真机验收归属 [035/02](../035-035-product-settings-app/issues/02-unified-build-device-acceptance.md)。

## Problem Statement

用户在已完成的环形 Launcher 基础上重新选择黑白六宫格，并希望 Quick Settings、表盘选择与 Launcher 具有统一的系统视觉。应在真实 CircularShell 实现，保持 App 发现、启动与服务状态的权威来源。

## Solution

466px 圆屏每组六项，三列两行，底部分页点击循环切组；左右滑动松手切组，内容区下拉返回 Watch Face。系统使用黑白中性色，Quick Settings 提供 Wi-Fi、静音、亮度滑条和设置；表盘选择显示缩小预览、名称及底部确认提示。App 自有图标与表盘内容保留颜色。

## User Stories

1. 点按应用直接启动，底部分页按钮可单手循环切换分组。
2. 手势只在松手后提交；滑动不能误点旧位置的应用。
3. 安装变化、图标不可用或启动失败后，Launcher 仍保持完整、可操作。

## Implementation Decisions

- 固定产品入口占前四个槽位，其后顺序填入 Core 动态投影；每组六项，末组保持固定槽位，不拉伸或重新居中。
- 底部分页点击循环；左右滑动在边界停留。每次重新进入 Launcher 从第一组开始；任意组下拉都能返回 Watch Face，顶部边缘仍优先打开 Quick Settings。
- 仅更新前后两组的可见性；静止时不引入逐帧动画、专属 timer、线程、缓存或整帧缓冲。图标沿用原 GUI preload/release 生命周期。
- 保持 ADR-0005 与 ADR-0020；失败保留上一份完整投影，启动时重新解析 manifest identity。
- 隔离构建须复制现有资源校验读取的生成器，并将其字节纳入 frozen inputs 与候选归档；不依赖 checkout 外的可变文件。

## Testing Decisions

- 执行 Launcher reconciliation/action gate、手势与布局回归，以及完整 `python3 scripts/check.py`。
- 使用 production 补丁入口进行隔离完整 ESP-IDF 构建，记录候选身份和大小。
- 01 原始离线范围及其设备豁免作为历史保留；02 使用本会话后续统一烧录授权，验证新布局的合成输入、截图与真实 Owner 状态。物理触摸、真实 FPS 和功耗保持独立未验。

## Out of Scope

App 排序编辑、自定义分组、App 身份与信任规则变更、助手新能力及发布。

## Tickets

- [01 — 环形布局、切组与离线验证](issues/01-radial-launcher.md)
- [02 — 黑白六宫格与系统控件统一](issues/02-monochrome-system-ui.md)
- [03 — Launcher 图标与资源归属](issues/03-launcher-icons.md)

## Further Notes

[App 发现契约](../../docs/design/product/06-application-discovery.md)、[系统交互](../../docs/design/product/03-interaction-model.md)、[ADR-0005](../../docs/adr/0005-launcher-projects-core-committed-app-state.md)、[ADR-0020](../../docs/adr/0020-shell-navigation-commits-on-release.md)。

[2026-10-18 离线交接与验证记录](records/2026-10-18-radial-launcher.md)。

## Current Result

环形 Launcher 源码与离线交付完成。原会话的完整构建失败与源码编译证据保留在交接记录；后续接管已完成全仓 host checks（最终 348 tests、3 skips）及隔离 production 构建。最初 `d362ac046` 因缓存 object 混用被拒绝；刷新 product input 时间后 `354bf60ec` 的 Launcher 合成输入回归通过。默认图标缺字再修正后的最终统一候选为 `755e7277b`。来源、输入指纹、App 大小与未验边界见 [035 统一记录](../035-035-product-settings-app/records/2026-10-18-launcher-unified-integration.md)。本 Effort 的离线条件已满足；不把候选构建通过等同于真机通过。

2026-10-18 后续授权：用户要求由统一验收会话接管烧录验证。原会话的设备豁免保留为交接边界；新增构建与真机验收归属 035/02，结果分别记录，不将旧源码编译证据当作新固件已通过。

## Approved Follow-up

用户在「重设计 Launcher 交互」会话选定黑白六宫格，并授权本会话实施。以 02 为当前范围：替换环形布局，统一 Quick Settings 与表盘选择 chrome；01 的历史验收继续保留。底部状态提示与 Loading 的位置不变。代码、隔离构建与设备合成输入分别记录；物理触摸与功耗不由合成输入替代。

02、03 已由统一固件 `77f910e7c` 完成实现、隔离构建、保留用户数据的迁移和静音设备回归。包含七个 Native 自有图标及 031 的最新精灵录音；三组 Launcher、八个 App、Quick Settings 和表盘切换通过。新录音听感、实体触摸及真实游戏性能保持独立未验，详见 [2026-10-18 统一集成记录](records/2026-10-18-launcher-icons-and-voice-integration.md)。

### 2026-11-02 用户完成决定

用户确认环形 Launcher 已完成，后续不再继续；既有实现和统一验收引用保留。 Spec 进入 resolved 终态；未完成票不再派工。记录：[用户完成决定](records/2026-11-02-user-completion-decision.md).
