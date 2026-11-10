# 10 — PR 可合并性接入工作流门禁

**Status:** ready-for-agent

**Blocked by:** None.

## Goal

让 Agent Workflow Engine 在交付与推进 PR 时核对当前 base/head 和 Git 可合并性，发现冲突或未知时给出明确后继，避免把无冲突、测试通过和可供用户合并混为一谈。

## Authorization

用户此前确认“引擎里要关注 PR 是否可以合并”，并于 2026-11-10 明确要求“P0 -P3 帮我完成”。本票是该明确范围的独立后继，不恢复已暂缓的 040/01–06 测试平台范围，不借用 040/08 或设备修复票。完整授权边界见[执行决定](../records/2026-11-10-p0-p3-execution-authorization.md)。

## Scope

- 沿现有 GitHub 读取入口、PR evidence、Project Policy、原后端与 Engine 适配层实现；唯一 Orchestrator 负责调度和集成，不新增定时器或第二套状态源。
- 固定观察 repository、PR、base/head ref 与 SHA、open/closed/merged、draft、mergeable、mergeable_state 及观察时间。输入发生变化时重新核对，不沿用旧 head/base 的结果。
- 覆盖当前 `mark_pr_ready`／交付规划入口；云 CI 被用户停用时，也不能由 `user_disabled` 直接推出全部 readiness 通过。
- 冲突、API 未完成计算、读取失败、过期或身份漂移均保留可解释结果和下一动作；无变化遵守退避，不高频重试。
- Git 无文本冲突只是单项事实；当前独立审查、Host 检查、语义／范围核对与适用验收仍按原票判断。draft 是可转换的交付状态，不应因检查当前 draft 而永久阻断合法的 ready 转换。

## Acceptance Criteria

- [ ] 实际原入口获取并绑定精确 PR repository/number/base/head/status，原始观察和来源可追溯；不以聊天消息或本地分支名替代远端结果。
- [ ] dirty/conflicted、mergeable=null/UNKNOWN、API 失败、身份或版本不一致不能被计划为已满足 Git 合并门槛；输出原因、受影响 PR 与具体后继。
- [ ] head/base 任一改变使旧可合并性判断失效；重复相同观察不造成重复动作，远端未知状态采用有界重查与退避。
- [ ] 对 clean 的描述明确只证明当前文本合并能力，不冒充测试、独立 review、产品验收、云 CI 或人工 merge 通过；保留 `user_disabled` / `ci_passed=false` 的真实语义。
- [ ] 回归测试覆盖 clean、dirty、未知、API 错误、远端更新、draft 转换、已合并／关闭、重复事件及云 CI 停用路径，并验证真实 planner／readiness 消费接口。
- [ ] 固定提交经不同作者独立审查、受影响 backend/Host 和 Markdown 检查；唯一 writer 集成后复验组合，真实 PR 交付并给出当前可供用户执行的下一步。

## Boundaries

不直接合并 PR、不写 develop/main、不绕过独立审查或数据条件、不恢复云 CI、不操作设备，不改变已暂缓／取消的业务授权。冲突修复沿各自合法原票和分支进行，本票不自动整体合入 PR21。

## Comments

2026-11-10：Tech Lead 建立本新票；接收后由唯一 Orchestrator 补活动 Spec 索引、固定上下文、领取并绑定真实 Worker。当前已有 Tech Lead 定时只读冲突监控，不代表本引擎门禁已实现。
