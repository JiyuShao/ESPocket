# 02 — 产品 Settings 统一构建与静音设备验收

**Status:** ready-for-agent

**Blocked by:** [03 Settings 长文本布局](03-settings-long-text-layout.md)；本轮构建、部署与自动回归已执行，Weather 导航快照和两次偶发输入失败仍待定位；物理触摸、音频与 BLE 主机互操作保持独立未验。

## Scope

以已验收普通候选 `80bafd5cd` 的冻结源码为基线，合入产品 Settings、System bridge 和可配置息屏消费者；保留五项表盘、既有 Native／Runtime App 与底部反馈。用户于 2026-10-18 进一步授权接管已完成源码交接的环形 Launcher，将 [034/01](../../034-radial-launcher/issues/01-radial-launcher.md)的交付纳入同一候选，替代此前四行 Launcher 的范围限制。

## Acceptance Criteria

- [x] 冻结输入并完整构建，核对产品 Settings 实际选中路径、锁定依赖、App 分区与资源预算，保留失败。
- [x] 核对旧设备身份并备份 App 与 LittleFS；仅更新 App 和 Settings 资源，逐文件验证其他 App／私人数据完整，保留 NVS、models、bootloader 和 partition table。
- [ ] 用真实 Owner 合成输入和实际帧检查新页面、Back／Home／Quick Settings、真实电池／设备信息、息屏设置及持久化；可逆设置结束后恢复。
- [ ] 静音复验既有表盘和 Native／Runtime 路径，记录实际重启结果、失败、未验项目及最终设备状态。
- [ ] 校准六槽环形 Launcher 的真实帧与合成点击；验证中央循环、左右松手切组及边界、任意组下拉 Home、顶部 Quick Settings、重新进入首组，以及全部可用 App 启动；物理触摸保持独立待验。
- [x] 完成仓库检查及本 Effort 记录；不提交代码，不把合成输入称为物理触摸或 PWR GPIO 验证。

## Testing Boundaries

恢复出厂只验证提示及取消，不清除真实设备的凭据／配对／用户设置；多 BLE 主机配对互操作和物理充放电状态变化单列。Developer mode 关闭会撤销 USB 测试准入，不能以当前远程链路无法观察后的推测记作通过；明确入口、当前开关呈现与导航可先验收。声音、实际 FPS、物理触摸和面板主观效果不在静音自动通过范围。

## Comments

构建、迁移和设备证据见 [2026-10-18 统一 Settings 验收记录](../records/2026-10-18-unified-settings-acceptance.md)。

2026-10-18：已读取「评估系统设置功能」并确认 completed／idle。其交付为源码及 Settings 定向检查，未产出完整固件候选。本票独立补齐构建与可自动完成的设备验收，不把前一张 registry Settings 固件冒充产品 Settings 通过。

2026-10-18：已读取「重设计 Launcher 交互」的完成交接。034 原任务不访问设备的边界继续作为历史事实；用户随后明确授权由本会话接管统一烧录验证。完整构建结果回链 034/01，设备验收只由本票持有，不另建重复验收票。设备仍待物理断电重启，不将交接授权当作该操作已完成。

环形整合的冻结来源、候选与检查结果，以及设备边界见[统一接管记录](../records/2026-10-18-launcher-unified-integration.md)。

2026-10-18 接续：用户确认彻底断电重启，v6 与纠正缓存后的 v7 均已启动、联网。v7 首次整合候选因复用缓存未重编变化的头文件依赖而被拒绝；刷新所有 product input 时间后，最短复现与完整 Launcher 合成输入回归通过。失败历史与准确镜像身份见统一接管记录。

2026-10-18 本轮收尾：最终 `755e7277b` 已 App-only 部署。22 组 348 host tests、3 skips；六套适用系统回归、Launcher、八项 Native、五张表盘、Companion 动作与角色循环通过，旧 App 中 2048／Flappy Bird 通过。Settings 安全操作、实际重启、静音与 30 秒息屏重启后持久化通过；最终亮度 20%、Developer On、精灵 Home。全部串口操作已退出。保留布局缺陷、Weather 快照异常与两次偶发输入失败，不关闭本票；首次 Native 静音复核遗漏不作全程静音通过。名称编辑、Advanced Debug 及静音排除 App 未验。完整失败、最终状态与证据索引见统一接管记录。

后续执行顺序：先完成 03 布局修复，再定位 Weather 页匹配与快照 invalid_state、保留原输入期限复现长按偶发失败，最后围绕修正候选做定向回归；既有通过证据保持属于 `755e7277b`，不能冒充新候选证据。

收尾检查：`python3 scripts/docs/check.py --markdown` 通过，当前共享工作区共 461 个 Markdown 文件；`git diff --check` 通过。本轮收尾只修改记录与本地辅助产物，未改变已通过 22 组／348 tests／3 skips 的最终 firmware 输入。71 张最终镜像设备帧已整理成 `build/product-settings-device-20261018/device-gallery.html`，明确标注视觉失败与未验边界；原始失败日志保留。
