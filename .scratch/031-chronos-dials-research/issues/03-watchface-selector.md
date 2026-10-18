# 03 — Watch Face 渲染与表盘选择器

**What to build:** 在现有 Circular Shell 的 Watch Face Surface 上呈现构建时生成的表盘，并实现首波表盘选择器交互。

**Blocked by:** 无；真实三张资源与预览已提供，设备结果由 [04](04-watchface-acceptance.md) 记录。

**Status:** resolved

- [x] 为每个成功表盘提供静态 descriptor：稳定 ID、名称、成功序号、创建/刷新/销毁入口，以及时间、日期、电量更新入口；不引入步数、运动、健康或天气依赖。
- [x] 将 descriptor 挂载到现有 Watch Face/Circular Shell 生命周期，保持系统 Surface、息屏/唤醒和资源回收归现有 Owner 管理。
- [x] Watch Face 长按约 600ms 进入选择器；长按期间明显移动取消，避免和左右滑动混淆。
- [x] 选择器只显示构建 manifest 中成功且通过预览验收的表盘，按成功序号排列并标记当前 ID。
- [x] 左右滑动立即切换、应用和持久化表盘 ID；点击表盘卡片和短按 PWR 都确认并退出；不提供取消和 Edge Back。
- [x] 启动或重启时恢复最后一次已持久化 ID；ID 无效时选择 manifest 中第一个成功项。
- [x] 没有可用表盘时显示 Watch Face 诊断错误页；长按不进入选择器，PWR 仍可息屏/唤醒。
- [x] 为长按移动取消、左右切换、即时持久化、点击/PWR 退出、重启恢复、无表盘错误页和旧 descriptor 清理编写 host 回归；运行 `python3 scripts/check.py`。

## 完成条件

选择器在成功项集合变化时不会展示失败项；任何退出路径都不留下旧表盘的 timer、回调或触摸状态。基础信息在当前表盘切换和恢复后继续正确刷新。

## 当前结果

选择状态、实例挂载/销毁、SNTP/Device 状态投影、Storage 持久化、手势和 PWR 确认已经编码，并用生产模块的 host harness 验证。GUI 创建/替换失败显式反馈并有限重试，不引入独立任务或 timer。真实三张授权资源已提供并通过预览审查，显示和物理交互继续由 [04](04-watchface-acceptance.md) 验收；当前勾选表示代码/host 条件，不能替代这项验收。证据见 [实施记录](../records/2026-10-17-watchface-implementation.md)。

## Resolution

2026-10-17：代码/host 条件完成，且候选 `c98a86687` 已取得普通设备路径的合成输入和截图证据，包括三张循环切换、Quick Settings 返回、PWR/点击确认、移动取消及硬件复位后的稳定 ID 恢复；见 [设备记录](../records/2026-10-17-watchface-device-acceptance.md)。物理触摸、最终面板色彩、跨日/电量变化与故障 catalog 专用镜像保持在 04 验收票，不因本实现票完成而关闭。
