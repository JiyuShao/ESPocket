# Delivery Stage / Execution Observation 执行机制

Sequence: 042
Status: resolved
Blocked by: None.

## Problem Statement

Matt ticket 的 `Status:` 持有产品与 triage 语义，不能表达每项 Host、集成、设备或人工工作的实际执行进度。需要独立、可追溯的执行状态，避免把计划、交付、候选或设备通过混为一谈。

## Solution

在既有执行后端增加独立模块、CLI、测试和权威协议；用户只看到一条 Delivery Stage 主轴，后台以 Execution Observation 记录事实、证据和等待对象。Matt Status、原有账本、设备预约和调度器各自保留其权威。

## User Stories

1. Orchestrator 可以记录和查询具体任务的执行状态，Tech Lead 可以只读监督。
2. 状态转换拒绝失效代次、过期前态和无准入或证据的执行主张。
3. 阻塞和 stale 保留原因与恢复条件，不释放任何既有资源。

## Implementation Decisions

- 2026-11-08 用户授权独立执行状态模块、CLI、测试与协议；本 Effort 不重开已退役 039。
- 2026-11-09 用户确认主阶段为“待开发 → 执行中 → 待合并 → 待生成候选 → 待验收 → 验收中 → 完成”，另设“已暂停／已取消”；阻塞、待用户、stale、失败下沉为 Execution Observation 字段，详见 [ADR-0029](../../../../docs/adr/0029-delivery-stage-and-execution-observation.md)。
- 2026-11-09 用户进一步确认移除旧 `execution_status`／`resume_status` 逻辑和数据；共享运行账本核对为空，直接采用纯新字段，不保留兼容别名。
- 复用主 checkout 的现有 Store 和 journal；不创建数据库、调度器或设备执行器。
- 既有主工作区草稿只作待评审输入，未加载到当前固定集成版本，不视为已交付。
- 独立开发、独立 review、唯一集成线串行组合；不批量引入主 checkout 的未版本化后端。

## Testing Decisions

隔离临时 Git/SQLite fixture 验证成功和失败时旧行、ticket 字节不变；验证 owner/generation、CAS、准入、证据、并发及 CLI；执行相关 Host 回归及 Markdown 检查。已有全量文档缺口单列，不能弱化 gate。

## Out of Scope

产品固件、设备操作、旧记录迁移或回填、Matt Status 自动映射、资源释放、新调度器、收费云 CI、145 份历史文档导入。

## Tickets

- [01：实现并独立复验执行状态机制](issues/01-execution-status.md)
- [02：run 与 overview 安全接入](issues/02-safe-cli-overview.md)

## Further Notes

沿用 [ADR-0026](../../../../docs/adr/0026-development-integration-and-verified-release-promotion.md) 和 [Orchestrator 协议](../../../../docs/agents/coordinator.md)。

当前顺序与设计以[只追加机制优先决定](records/2026-11-08-append-only-first-decision.md)、[Delivery Stage 设计变更记录](records/2026-11-09-delivery-stage-redesign.md)及[移除旧字段决定](records/2026-11-09-remove-legacy-execution-fields.md)为准；主目录旧发布阶段／新增锁草稿不采用。

安全入口独立审查发现索引别名，按[失败与后继记录](records/2026-11-08-index-alias-review-failure.md)修复共享校验，旧交付不接入。

## Resolution

042的窄范围机制与安全入口已独立审查、串行集成并在实际worktree加载；[实际加载记录](records/2026-11-08-safe-entry-integration.md)持有完整版本和58项结果。旧账本、Matt Status与设备占用保留。全局文档缺口／PR和发布验收仍属原范围，本Effort关闭不表示项目goal、候选或真机完成。

当前组合完整门禁的输入恢复与保留失败见[完整检查恢复记录](records/2026-11-09-combined-gate-input-recovery.md)，机制通过不替代该门禁。
