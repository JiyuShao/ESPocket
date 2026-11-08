# 04 — 执行 user-goal authorization

**What to build:** Action 执行取已确认 User Intent 或 Scoped Grant 与 caller、risk、Owner 和 framework admission 的交集。

**Blocked by:** [03 原前置票](03-add-local-assistant-entry.md)。

**Status:** needs-triage

- [ ] App 或 Agent 文本本身永远不能授权 Action。
- [ ] Denied 与 high-impact path 明确。
- [ ] Post-submit 结果未知时不盲目重试。

## Comments

2026-10-18：[036 最终方案](../../036-assistant-system-capabilities/spec.md)明确执行策略归 System，Owner 声明并复核能力事实；首版固定产品规则，高影响操作仅本机触屏确认，Wi-Fi/BLE 变更、恢复出厂及开发诊断不开放 AI 写入。本票实施时逐项落实参数范围、风险阈值及确认期限；参数依据未确定的路径保持拒绝/不可用，不能因页面可操作或模型自报同意就放行。设计范围与具体阈值验证分别记录。

2026-10-18 契约提案：用户确认功能基线并进入 [调用契约](../../../docs/development/ai-capability-contract.md) 设计。现有 Access 看不到具体参数，实施需扩展 Owner 的类型化校验/影响事实到 System 策略，不让模型提交 Caller/Permission/confirmed。确认消费、撤销与最后提交需在真实 Owner 执行序列内定义顺序，不能仅在产品线程预检查后无条件排队写入。本提案不修改现有类型或关闭后的 01–02 历史证据。

2026-10-18 分工提案：本票持有系统功能执行的参数化策略、亮度待决操作、确认绑定及单次消费；可信会话来源由 03/08 的 System 接入提供，关联存在不表示获准。见[调用契约](../../../docs/development/ai-capability-contract.md#首轮实现分工边界提案)。边界接受后将整票依赖 03 细化为具体可信接入契约，使离线授权实现可独立推进；当前 blocker 未变。

2026-10-19：已实现强类型参数、逐次产品准入、30 秒绑定真实 Dialog 的本机确认与 lease→Owner claim；所有远端写均需确认，不从模型文本或旧历史构造授权，不承诺网络重传去重。生产代码 host 已覆盖拒绝、过期和撤权竞争，真实联调仍待验收。 见[集成记录](../records/2026-10-19-system-capabilities-integration.md)；代码、host、构建和真机分别判定，本票不提前关闭。
