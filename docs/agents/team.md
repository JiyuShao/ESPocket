# Agent Team：项目启动配置

`agent-team-setup` 首次配置、`agent-team-start` 日常启动与恢复均以本文件为项目入口。Tech Lead 与 Orchestrator 是两个核心长期普通项目聊天。Device Lab 长期普通聊天已按用户决定退役；真机验证改由按需派发的 Device Operator 原生子 Agent 承接，用户设备反馈经 Tech Lead。其他专业执行职能按需使用原生子 Agent。

当前使用原 Orchestrator 的纯工作流永久 Goal 持续执行与 Tech Lead 低频监督。Goal 的执行所有者是唯一 Orchestrator 原生聊天；Tech Lead 只负责用户入口、只读监督和带编号的恢复交接。Goal 只描述发现、核对、调度、收取、验证、推进和等待等工作流生命周期，不写入项目票据、Effort、仓库、PR、设备、CI、分支或发布策略；这些由当前项目 policy 和原票决定。用户主要在 Tech Lead 确认任务与优先级；具备实际工具和用户授权时，Tech Lead 复用 Orchestrator 并转交启动／恢复指令，无需用户分别操作两个入口。Orchestrator 沿原聊天的 active goal 使用 CLI 准入检查与原生 Agent 持续执行，不把 heartbeat 当作业务步骤。CLI 没有常驻 daemon 或独立 dispatch 进程。当前 `espocket-orchestrator` heartbeat 为 ACTIVE、每 15 分钟唤醒一次；历史 `espocket-loop` 不再是当前入口，不创建替代调度器。

原 `tech-lead` heartbeat 绑定 Tech Lead 聊天，每 30 分钟只读监督一次。健康活动回合不重复发送继续；明确外部阻塞无变化时不重试，恢复条件改变后才沿原 Orchestrator 接续。永久 Workflow Goal 在没有可执行动作时进入 `WAITING_FOR_EVENT`，不是完成；有新的 `ready-for-agent` 票、交付、失败后继或恢复条件变化时由同一 Orchestrator 接续。goal 的 blocked 表示阻塞，不表示完成。只有在原 Orchestrator 自己的原生工具回执中核实 active goal，才能认定它已接入 goal；Tech Lead 自己的 goal 不是执行侧证据。配置保存、实际回合加载与未来定时触发分别验收，见[本次配置记录](../../.scratch/039-parallel-delivery/records/2026-11-08-goal-execution-and-low-frequency-supervision.md)。

手动启动指本次回合由用户触发，不表示逐票手动派工。启动不要求填写票号或历史交接编号：从根入口发现本配置，核对既有授权、暂停状态及交付，持续调度已授权且就绪的工作；在本项目内，`ready-for-agent` 就是用户授权执行信号，依赖、资源、暂停和唯一 Owner 仍是派工门槛。每次交付后重算可执行集合。无可执行工作时报告具体阻塞。任务调度循环与回合结束后的后台唤醒分别处理。

## 项目契约

| 配置 | 权威位置 |
|---|---|
| 需求、任务、依赖和验收 | [Markdown tracker](issue-tracker.md)，原 Spec／ticket 持有状态 |
| 领域与决策读取 | [Domain docs](domain.md)，从 GLOSSARY 与相关 ADR 开始 |
| 用户讨论、授权与指令交接 | [Tech Lead 协议](tech-lead.md) |
| 唯一执行调度、资源与恢复 | [Orchestrator 协议](coordinator.md) |
| 专业子 Agent 任务包与交付 | [执行者协议](executor.md) |
| 真机验证、设备任务与反馈 | 按需派发 Device Operator 原生子 Agent；历史配置与首次接入由 [039/11](../../.scratch/039-parallel-delivery/issues/11-device-lab-chat.md)持有 |
| 接入回执与演练验收 | [039/09](../../.scratch/039-parallel-delivery/issues/09-tech-lead-orchestrator-handoff.md) |
| 回合内调度、持久控制与低频监督 | [039/08](../../.scratch/039-parallel-delivery/issues/08-continuous-loop-scheduling.md)、[持久控制接口](control.md) 与 [回合执行流程](execution-cycle.md)：按“计划动作→实际工具→结果→后继→退出”持续推进；原 goal 承接执行，Tech Lead 每 30 分钟监督 |
| 执行阶段、观察与资源闸门 | [Delivery Stage / Execution Observation](execution-status.md) 与 [ADR-0029](../adr/0029-delivery-stage-and-execution-observation.md)：独立于 Matt `Status:`，由 Orchestrator 单写并以 integration／serial-port 锁保证并行边界 |

## 后端与写入责任

保留仓库 `scripts/agents/run.py` 及主 checkout 的 `.agent-runtime/state.sqlite3`，同仓 linked worktree 共用这一后端；`.gitignore` 已忽略其运行数据。启动时读取实际 owner、generation、授权 Effort、预约和交付，按协调协议核对原生活动。这里的容量含义沿用项目 CLI；不要套用通用技能 helper 的容量字段。

ESPocket 使用既有后端，不初始化通用技能附带的 `.agent-team/`。聊天绑定与编号回执沿 Tech Lead 协议及 039/09 的 records 交接；持久控制的收件、原生绑定、失败观察和退出 gate 见 [control.md](control.md)，其运行验收仍需真实 worker 证据。

Tech Lead 记录用户决定、查询证据和交接明确指令；Orchestrator 单写活动原票、共享 Spec／索引与执行状态。新聊天接入先核对既有授权及旧交接编号；缺回执保持待确认。共享写入、模型／推理、Agent 名额、worktree、集成、构建和设备规则均从上述协议及实际配置读取。

Device Lab 长期聊天已退役。Device Operator 原生子 Agent 接收同一 Orchestrator 的设备任务与预算；原票及最新轻量刷机决定优先，[Device Lab 协议](device-lab.md)保留的高级恢复契约只在适用模式执行，不恢复已被替代的默认刷机门槛。受管命令的 attempt 和预约状态仍进入同一账本。Orchestrator 沿原 goal 按需调度，汇总证据、回填活动原票并安排修复，不另设设备调度器或定时器；本配置不扩大设备授权。

## 两端读取与能力核对

两端共用根 `AGENTS.md` 及本配置，按用户要求不另设 `CLAUDE.md`。`.codex/agents/` 是 Codex 的角色配置；Claude 的专业子 Agent 通过实际可用工具领取同一职责与任务包。工作流正文共用，实际加载、原生工具、权限和会话 ID 分别核对。

普通项目聊天可以由原生工具建立，不要求用户亲手创建。Tech Lead 优先复用当前已确认的本机 Orchestrator `01a153ef-5bce-7053-bb82-44315bc10c87`；只有不存在可复用入口、用户明确授权创建且宿主工具允许时，才创建新的普通项目聊天。绑定仍须核对实际项目、宿主、职责与执行权；新建聊天不自动接管现有 owner。发送启动／恢复指令沿用明确用户授权并核对目标回执；能力缺失时才提供人工步骤。

历史 Device Lab 聊天 `01a16d72-faa2-7741-9d03-6ad6282a0d12` 已进入退役安全点；不再派发新任务或创建替代长期聊天。设备预约、备份、恢复与历史证据继续复用同一账本，由按需 Device Operator 接管。配置与首检事实见 [Device Lab 配置记录](../../.scratch/039-parallel-delivery/records/2026-10-24-device-lab-setup.md)。

每次启动核对当前项目、宿主、普通聊天身份、现有 owner／generation 和资源，复用已验证绑定。日期证据及本机候选会话引用见[本次配置记录](../../.scratch/039-parallel-delivery/records/2026-10-21-agent-team-project-setup.md)；复制仓库不复制有效绑定。单一工作授权在同一时刻只有一个执行权威，跨工具或换机先安全收敛旧执行，再按协调协议交接。

活动回合按已授权 frontier 继续推进，回合结束时保存现场和下一步。跨会话消息不可用或没有回执时，Tech Lead 给出待转交原文，用户在既有 Orchestrator 聊天粘贴，沿用原编号。

自动模式使用动态需求队列：用户在 Tech Lead 明确要求新增功能、修复问题或实施已确认方案后，由 Tech Lead 补齐 Spec／ticket 与验收条件，达到 `ready-for-agent` 的票自动进入派工前沿，无需逐票交接或等待下一次定时器。纯讨论、备选设想和存在实质目标／成本／验收冲突的事项先完成必要决定；`ready-for-human`、`needs-info`、`needs-triage` 和 `wontfix` 不进入编码派工。自动唤醒无可执行变化时保持安静并继续定时核查，只有明确停止要求或具体运行故障才暂停并记录。授权与交接事实见[自动唤醒授权记录](../../.scratch/039-parallel-delivery/records/2026-10-22-automatic-wake-authorization.md)。

## 日常入口

在 Tech Lead 普通项目聊天发送：

```text
使用 agent-team-start，以 Tech Lead 身份启动当前项目。
```

如需直接检查或手动恢复，也可在 Orchestrator 普通项目聊天发送，无需填写票号：

```text
使用 agent-team-start，以 Orchestrator 身份启动或恢复当前项目。
```

设备反馈由用户提交 Tech Lead；Orchestrator 按需派发 Device Operator 原生子 Agent，沿历史 [Device Lab 协议](device-lab.md)中的设备契约执行。

首次接入尚未收件时，从[配置记录](../../.scratch/039-parallel-delivery/records/2026-10-21-agent-team-project-setup.md#首次接入与手动恢复)发现待交接内容，沿用原编号；仅在消息工具不可用而需要人工转交时，给出该记录中的接入提示词，不把它作为日常启动参数。切换宿主或恢复不扩大原授权，具体接入与自动化状态以原票及新证据为准。
