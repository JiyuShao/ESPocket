# 05 — 验证 cancellation 与 result 语义

**What to build:** Brightness tracer bullet 在 UI 与 Assistant caller 中区分 canceled-before-submit、committed、failed 与 uncertain 结果。

**Blocked by:** [04 原前置票](04-enforce-user-goal-authorization.md)。

**Status:** needs-triage

- [ ] PWR 或 caller cancellation 阻止尚未提交的工作。
- [ ] 已提交工作通过观察确认，不假定已回滚。
- [ ] 测试覆盖 Event delivery 与 Owner failure。

## Comments

2026-10-18：[036](../../036-assistant-system-capabilities/spec.md)已接受控制面板暂停收音/播报但不自动撤销已提交操作，关闭不自动开麦；息屏保留会话但不延长授权/确认期限。验收需区分停止音频、结束会话与取消具体 Action；确认过期、迟到回调和参数/Owner 变化不得复活旧授权。Provider 可信身份和音频代次由 08 接入，本票保持真实 Owner 提交/结果边界，不盲目重试未知副作用。

2026-10-18 契约提案：参考 [调用契约](../../../docs/development/ai-capability-contract.md)，分别验证请求进度、五类最终结果及操作声明的成功后置条件。保持现有亮度 Owner 归一语义，补 requested/effective 事实；读到任意合法值不扩大为用户整体目标已完成。需覆盖确认后参数/Owner/影响改变、撤销与提交竞态、重复回调/过期重放、提交后观察失败且不自动重试，以及事件观察权限独立于执行权限。

2026-10-18 分工提案：本票持有功能执行的提交排序、取消边界及结果不变量；与 08 共享最终亮度联调验收。离线 Brightness 验证与真实 Provider 结果保真分别记录，互不替代；见[调用契约](../../../docs/development/ai-capability-contract.md#首轮实现分工边界提案)。

### 2026-11-02 用户暂缓决定

用户明确暂缓该 Assistant 范围。该票移出当前派工，不代表已实现或已验收；未来重新启用时恢复具体 triage。

### 2026-11-09 当前契约边界

本票只处理查询亮度与设置绝对亮度：整数百分比，越界拒绝；查询失败返回 `Unavailable` 且不读缓存；设置后必须读回 `requested`、`effective`、`observed`，无法确认返回 `Uncertain`。Display Service 是唯一亮度 Owner，不新增 Assistant state 或 HAL 直连。06/07 仍暂停。

### 2026-11-10 统一 Owner 语义决定

按[统一 Owner 语义决定](../records/2026-11-10-unified-owner-semantics-decision.md)，同一资源的读写必须经过 Owner 执行序列；未提交旧 Invocation 可被新请求 supersede，终态为 `Cancelled`/`superseded_by_newer_invocation`，已提交操作不回滚，读回失败为 `Uncertain` 且不自动重试。Host fixture、独立复验和集成证据仍缺，当前 `needs-triage` 保持。
