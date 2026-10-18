# 02 — 黑白六宫格与系统控件统一

**What to build:** 实现用户选定的黑白六宫格和统一系统控件。

**Status:** resolved

**Blocked by:** 无。

## Scope

按用户批准的黑白方案实现六宫格 Launcher、黑白 Quick Settings、缩小表盘预览。复用 Core committed projection、Release 提交手势、真实 Display/AudioPlayback Owner。旧环形结果属于 01，不作为新版证据。

Quick Settings 保留 Wi-Fi、亮度和设置入口，新增静音；开发者开关继续位于 Settings。原型中的助手入口尚无可用产品接入，本次不提供无效按钮。App 自有图标与表盘内容保留原始颜色，系统底色、控件、分页与文字使用中性色；语义警告色不强行重写为普通状态色。

## Acceptance Criteria

- [x] 六宫格、末页固定槽位、底部分页点击与横滑可用，所有触控目标位于圆内且互不覆盖。
- [x] Quick Settings 亮度拖动合并为 Owner 写入；静音读取真实服务状态，失败不伪造成功；退出释放临时服务绑定。
- [x] 表盘选择缩小预览，标题、名称、确认提示互不遮挡；底部反馈与 Loading 保持原位置。
- [x] 启动失败、旧页面动作与服务失败由生产代码 host 回归覆盖；全仓检查通过。
- [x] 隔离构建记录来源、补丁、配置及镜像 identity。
- [x] 烧录后验证 Launcher 全部分组、Quick Settings、表盘选择及代表性 App；保留用户数据与当前设置，未测项明确列出。

## Validation Boundaries

USB 合成输入和截图可证明布局、导航与 Owner 状态，不能证明实体触摸、功耗、物理按键、真实 FPS 或语音效果。无需重复已经接受的声学验收；不自动播放语音或执行 HID。

## Comments

2026-10-18：用户明确选择「黑白可以的，帮我实现吧」。沿用本会话统一烧录测试授权，不把并行会话未完成能力纳入候选。

实施、隔离构建与设备结果见 [2026-10-18 验收记录](../records/2026-10-18-monochrome-system-ui.md)。

用户后续要求补齐图标；资源迁移和图标验收由 [03](03-launcher-icons.md) 负责，与本票统一部署。

## Resolution

`77f910e7c` 已统一部署；三组 Launcher、八个 App 的启动和恢复、Quick Settings 控件与表盘完整切换回归通过。选择页使用原尺寸 312px 预览，避免容器再次缩放；实际截图确认标题、名称与确认按钮无重叠。保留原用户文件和设置，静音测试不触发声音或 HID。旧 v11 超时保留为历史失败，最终固件本轮未复现。身份、日志与实体输入／声学未验边界见 [统一集成记录](../records/2026-10-18-launcher-icons-and-voice-integration.md)。
