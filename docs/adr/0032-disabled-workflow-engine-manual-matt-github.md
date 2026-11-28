# ADR-0032: 暂停 Workflow Engine，恢复手动 Matt/GitHub 流程

- Status: `superseded`
- Superseded by: [ADR-0034](0034-github-issues-authoritative-local-tracker-retired.md)
- Recorded: 2026-11-18
- Origin: 用户明确要求先停用 Workflow Engine，恢复纯手动 Matt/GitHub 流程
- Supersedes: 当前自动 Workflow Engine 的运行入口，不删除其代码或历史证据

以下为停用时的历史决定。引擎及其 CLI 后续已退役。

## Decision

项目当前进入手动 Matt/GitHub 模式。`.codex/config.toml` 中的
`[workflow_engine].enabled = false` 是运行开关；缺少或无法解析该开关时也必须
fail closed。`scripts/agents/run.py workflow-engine` 和直接调用
`workflow_engine.py` 在停用状态下只返回 `DISABLED`，不消费事件、不创建
`TaskExecution`、不 claim、不绑定 worker，也不推进调度。

Workflow Engine 的代码、测试和历史 ADR 保留，供后续重新设计或离线诊断使用；它
不代表当前项目已经启用自动执行。Matt/GitHub 作为需求、任务和公开状态的目标入口，
人工协调和人工合并仍是当前操作方式。迁移前阶段暂不迁移或删除 `.scratch`，后续切换决定见 [ADR-0034](0034-github-issues-authoritative-local-tracker-retired.md)。此次变更也不改变设备
权限、未知占用、owner/generation 或云 CI 策略。

## Consequences

- 当前不会因 heartbeat 或事件入口自动派工。
- 现有 claim、lease 和 runtime 数据不被删除，便于恢复和审计。
- 需要自动执行时，必须显式重新启用并完成回归、恢复和资源边界验收。
- 停用期间的 CLI 结果是正常的 `DISABLED` 状态，不应被当成故障或完成。

后续迁移观察规则见 [ADR-0033](0033-read-only-github-issue-migration.md)。

## Removal note

The disabled compatibility implementation has now been removed. This ADR remains as historical migration evidence only.
