# 09 — 接通已接受的系统能力

**What to build:** 将 036 已确认范围接入现有系统 Assistant，沿真实 Owner 执行；不导出任意 Service、GUI automation 或连接/恢复出厂写入。

**Blocked by:** 整票关闭仍依赖 [08 Provider 接入](08-connect-a-voice-provider.md)的真实云端联调，以及同一最终固件的独占设备验收与资源证据；这些门槛不阻止主协调继续统一构建和静音设备验收。

**Status:** ready-for-agent

当前阶段：离线实现与针对性 host 验证完成，源码已交主协调冻结；下一步由独占设备 Agent 完成统一完整构建、静音设备门禁与关闭 fixture 后的普通候选复验。现有步骤与输入足以继续执行，不需要补充需求信息，因此保留 `ready-for-agent`。安静环境下后置真实云端 MCP，不将其记为通过，也不因静音用例通过而关闭整票。

- [x] 设备、Display、Audio、非联网设置、导航、Watch Face、Card 及重启有明确强类型请求和结果。
- [x] 固定白名单、严格参数、所有写本机确认、提交点 lease 检查及有界资源。
- [x] Service/Storage 不在 Core 等待；晚到 Owner 完成与会话交付分离。
- [x] 生产代码 host 覆盖受理/到达、确认撤销、排队取消、提交后结果、持久化顺序及原始参数错误。
- [ ] 最终完整构建并核对镜像 Flash、内部 RAM/DMA、PSRAM、worker 栈预算。
- [ ] 独占设备运行固定静音验收，核对真实显示/设置/导航/存储效果，恢复原有效值。
- [ ] 最终刷回验收 fixture 关闭候选，复验普通入口及资源路径。
- [ ] 真正 Provider MCP 调用联调；本轮安静环境后置，不能由 host、Activate-only 或固定本地用例代替。

## Comments

2026-10-19：用户授权独立 Agent 托管《梳理 AI 可调用能力》，并要求静音自动验收后接入已接受的系统范围。实现状态与测试分层见[集成记录](../records/2026-10-19-system-capabilities-integration.md)。本票持有扩展 Owner 矩阵与统一静音门槛，03/04/05/08 仍分别持有入口、授权、取消结果和 Provider/音频历史，不重复关闭这些票。036 保持设计交付，不充当 firmware 完成证明。

2026-10-19 状态核对：交接摘要中的 `needs-info` 是此前阶段的旧描述，以本票当前状态为准。离线实现完成并不等于最终完整构建、静音真机或真实云端 MCP 已通过；后续只按各自证据勾选，不提前关闭。


2026-10-19：v51 静音设备用例在 Tiger 表盘后仍发生输入 timeout；Card Owner 后续成功不能覆盖原失败。GUI 锁实测等待约 1.6–1.77 秒，新增既有图像 Owner 的 compact cache 与 pinned entry 生命周期候选及真实 host 回归。统一 A/B 与普通候选仍待设备协调者执行；范围与证据见[图像缓存记录](../records/2026-10-19-image-cache-gui-latency.md)，不提前勾选整票验收。


2026-10-19：真实 runtime 离线 RED/GREEN 后将 Voice lease 改为明确 start/resume 时取得；本地 Session/能力/历史路径不提前绑定或轮询 Agent。新增 fixture-only、On/Off host 覆盖的 worker/heap probe 和实际本地 End 排空观测，包含结果已从队列取出但仍在 Core 发布的窗口；临时 GUI trace 已移除。正式源码针对性检查通过，来源与限制见[集成记录](../records/2026-10-19-system-capabilities-integration.md#本地-session-的-voice-按需绑定与-fixture-资源观测)。这减少无 Voice 需求的负担，不认定真实 Voice 使用后的 Service 超时或最终设备验收已经解决；上方设备与云验收勾选保持未完成。
