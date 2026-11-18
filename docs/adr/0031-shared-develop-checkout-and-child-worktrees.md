# ADR-0031: 共享 develop 集成 checkout 与子任务 worktree 隔离

- Status: `accepted`
- Recorded: 2026-11-18
- Extends: [ADR-0030](0030-agent-workflow-engine.md)
- Origin: 用户确认 Tech Lead 与 Orchestrator 使用同一个 `develop` checkout，只有子任务进入独立 worktree。

ESPocket 需要让 Tech Lead 和 Orchestrator 观察同一份集成代码，同时保留并行子任务之间的文件隔离。原有“组合交付使用独立 integration worktree”的规则增加了入口切换和状态可见性成本，与当前单一 Scheduler Loop 的职责边界不一致。

## Decision

- 项目保留一个共享的 `develop` checkout，作为 Tech Lead 与 Orchestrator 的共同代码观察和唯一集成写入位置。
- Orchestrator 持有 `integration-lock` 时，Integrator 在该共享 checkout 中串行合入已经接受的交付、运行组合检查并推进候选。
- 每个开发、研究、测试和审查子任务仍从固定 `develop` commit 创建独立 `feature/<effort>-<ticket>-<slug>` 分支和 worktree；子任务不得直接写共享 `develop` checkout。
- Tech Lead 可以在安全交接点修改 Spec、ticket、ADR 和 records；Orchestrator 继续独占活动执行状态、集成状态和运行账本的写入。Orchestrator 集成或更新执行状态期间，Tech Lead 只读共享 checkout。
- 任务 claim、owner/generation、`integration-lock`、设备 lease、PR 和人工合并门槛保持不变。共享 checkout 只改变集成位置，不改变准入、审查、验收或发布策略。
- 迁移期间先确认现有集成 worktree clean、没有正在运行的写入者，再把它登记为共享 `develop` checkout；未确认安全点前不移动或删除旧目录。

## Consequences

- Tech Lead 与 Orchestrator 看到同一个 `develop` commit 和文件状态，减少入口切换造成的版本误判。
- 集成线少一个分支和 worktree，提交谱系更直接；并行隔离仍由子任务 worktree 提供。
- 共享 checkout 需要严格遵守唯一写入者和 `integration-lock`。Tech Lead 的需求编辑与 Orchestrator 的代码／运行状态写入必须按安全交接顺序进行。
- 生产候选仍从固定版本建立，`develop` 合入不等于设备或发布验收通过。

## Rejected alternatives

- Tech Lead 与 Orchestrator 各自使用不同的集成 worktree：状态可见性较差，且增加切换和同步成本。
- 所有任务直接在共享 `develop` 上开发：会失去并行任务的隔离、固定输入和独立复验边界。
- 允许多个 Agent 同时写共享 checkout：会破坏单一 Owner、组合版本和证据谱系。
