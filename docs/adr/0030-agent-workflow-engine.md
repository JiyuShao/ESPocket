# ADR-0030: Agent Workflow Engine 统一多项目工作流边界

- Status: `superseded`
- Superseded by: [ADR-0032](0032-disabled-workflow-engine-manual-matt-github.md)
- Recorded: 2026-11-09
- Extends: [ADR-0029](0029-delivery-stage-and-execution-observation.md)
- Origin: 用户确认采用宽泛的、业务无关的自动看板流转，并完成 `grill-with-docs` 设计审查

ESPocket 需要持续推进 ready 工作、保留人工 merge、支持 Host 与设备资源并行，并避免 heartbeat、多个 Agent 和历史账本形成重复调度。决定采用一个统一的 `Agent Workflow Engine`：它包含 `Event Ingress`、`Workflow Board`、唯一的 `Scheduler Loop` 和 `Resource Manager`；当前项目继续由原 Orchestrator 承担 Scheduler Loop，未来其他调度实现必须先通过同一接口验证后再替换，不能并行调度同一项目。

## Decision

- Engine 以事件驱动工作流为入口，接收 ready、PR merge、Worker result、检查结果、设备恢复和 heartbeat；事件至少送达一次，使用幂等身份，重复事件只能产生一次效果。
- `Workflow Board` 是持久化任务事实源，保存每次 `TaskExecution` 的依赖、负责人、执行者、资源需求、交付阶段、执行观察、证据和下一动作。任务重试或修复后继创建新的 `TaskExecution`，旧记录保留。
- `TaskExecution` 的依赖采用显式有向无环图；依赖满足与资源可用同时成立后才准入。资源等待（Worker、build、integration、串口或设备 lease）不等同于任务依赖。
- `Resource Manager` 管理容量和独占资源。独立 Worker、Review 和下一批准备可以并行；integration、production build 和同一 serial port 各自单持有。stale、blocked、failed 保留未知资源占用，只有同一 Scheduler 核对恢复或安全点后才释放。
- 用户可见主阶段继续遵循 ADR-0029 的 `Delivery Stage`，后台事实继续使用 `Execution Observation`；blocked、stale、failed 和等待对象不创建第三套主状态。
- 人工 merge 是明确门槛。项目 Policy 决定任务是否需要 Candidate、设备验收或其他额外门槛；Engine 不把所有任务强制成同一种发布流程。
- Tech Lead 负责用户交互、决策和只读监督；Orchestrator 是当前唯一执行写入者和 Scheduler Loop Owner。没有真实 Worker binding 证据时，任务不能被视为 running。
- Autoloop 只允许先做只读 shadow、再做单票试运行和故障演练；通过幂等、恢复、权限、资源和证据验证后，才可替换现有 Scheduler Loop。
- 第一版本机实现位于 `scripts/agents/workflow_engine.py`，复用现有 `Store`、事件收件、Delivery Stage／Execution Observation 和资源锁；它提供一次 Scheduler Loop 迭代，不启动独立后台调度器。

## Consequences

- 多项目共享一套工作流语言和事件边界，项目差异收敛在 Project Policy；每个项目仍保留独立状态、owner/generation 和资源边界。
- ready 票、PR merge 和设备恢复可以自动触发后继，正常运行不需要用户逐票“继续”。无动作时 Scheduler Loop 进入 `WAITING_FOR_EVENT`，heartbeat 只负责唤醒。
- 看板能够区分“有人负责”“Worker 已绑定”“任务当前阶段”和“资源正在等待”，避免用 active claim 掩盖没有实际执行者的情况。
- 当前本机实现可渐进迁移：`run.py control` 对应 Event Ingress，`.agent-runtime/state.sqlite3` 对应 Workflow Board，原 Orchestrator 对应 Scheduler Loop；不创建第二聊天、第二调度器或恢复 Device Lab。

## Rejected alternatives

- 同时运行 Orchestrator 和 Autoloop：会重复领取任务、争用 worktree、build 或串口，并破坏单一 Owner。
- 把 `Event Ledger`、`Task State Store`、`Run`、`active claim` 作为用户可见核心概念：它们混合了事件、存储、尝试、租约和状态，难以解释并行与恢复。
- 将设备操作画成独立看板子任务：设备是资源与验收条件，独立卡片会把资源阻塞误报成业务任务阻塞。
- 让 heartbeat 直接代表执行成功：唤醒只证明定时触发，不能证明 Worker binding、代码交付、候选或设备证据。

## Removal note

The mechanism described here was removed by the current manual GitHub Issue and Pull Request process. This ADR remains as historical decision evidence only; it is not an implementation or entry point.
