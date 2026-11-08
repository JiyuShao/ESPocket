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

2026-10-19：已实现 End/Provider retirement 取消未提交、排队与真实 Owner claim 排序；已提交结果继续发布且不进入新 Session。生产 Runtime/Brightness/Display/Watch Face/Card 的 host 覆盖对应竞态，未替代真实 Provider 与设备结果。 见[集成记录](../records/2026-10-19-system-capabilities-integration.md)；代码、host、构建和真机分别判定，本票不提前关闭。
