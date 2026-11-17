# Agent Team：项目启动配置

`setup-agent-team` 首次配置、`start-agent-team` 日常启动与恢复均以本文件为项目入口。Tech Lead 与 Orchestrator 是两个核心长期普通项目聊天。Device Lab 长期普通聊天已按用户决定退役；真机验证改由按需派发的 Device Operator 原生子 Agent 承接，用户设备反馈经 Tech Lead。其他专业执行职能按需使用原生子 Agent。

既有 Orchestrator 沿当前授权持续推进 ready、在途、交付、独立 review、唯一串行 integration、检查和 PR 的完整任务图；Tech Lead 持有用户目标、优先级和重大取舍，用户负责 PR merge。当前输入基线与历史收敛见[收敛记录](../../.scratch/035-035-product-settings-app/records/2026-11-09-current-develop-scope-convergence.md)，后续机制由040/07–08持有；新任务按[固定输入准入](assigned-inputs.md)验证 assigned 目录与固定规则。

自动模式复用原 espocket-orchestrator（15分钟）和 tech-lead（30分钟）heartbeat，历史 espocket-loop 保持停用。实际配置、原生 Goal 状态、当前加载与 after-turn 唤醒分别取证；当前已授权回合继续执行，配置不等于未来唤醒成功。当前能力与恢复证据见[Goal 与 heartbeat 收件](../../.scratch/040-testing-strategy/records/2026-11-09-workflow-goal-heartbeat-receipt.md)。CLI 沿原账本运行，不另建 daemon 或协调者。

手动启动指本次回合由用户触发，不表示逐票手动派工。启动不要求填写票号或历史交接编号：从根入口发现本配置，核对既有授权、暂停状态及交付，持续调度已授权且就绪的工作；在本项目内，`ready-for-agent` 就是用户授权执行信号，依赖、资源、暂停和唯一 Owner 仍是派工门槛。每次交付后重算可执行集合。无可执行工作时报告具体阻塞。任务调度循环与回合结束后的后台唤醒分别处理。

## 版本化准入与分支用法

`assigned` 是执行准入和领取状态，不是 Git 分支名。它表示 Orchestrator 已在权威输入中登记了任务、依赖和 Owner；它不会因为某个本地目录存在就自动成立。

需要执行的 ticket、Spec 和机制变更必须先进入 Git 可追踪版本。文件只存在于磁盘、处于未跟踪状态，或只在暂存区而未提交时，都不能作为派工输入；`ready-for-agent` 标签也不会把脏工作区变成正式版本。Orchestrator 的 `control sync` 只读取配置的权威工作区／引用和已提交内容，不扫描任意本地目录来猜测用户意图。

日常新需求和 SOP／机制修改从最新 `origin/develop` 创建 `feature/<effort>-<ticket>-<slug>` 分支，提交并推送该分支，以 `develop` 为 PR base；PR 合并后，Orchestrator 才以新的 develop 版本作为后续任务基线。`main` 用于已完成验收内容的发布晋升和归档，不作为日常需求登记或机制开发入口。项目没有名为 `assigned` 的特殊分支。

每次新版本提交、PR 合并或其他已确认的准入变化后，Orchestrator 在下一回合先运行 `control sync`，再重算 frontier、创建 claim 和派发 worker。heartbeat 只负责唤醒回合，不能替代版本化、同步或准入检查。若没有新的可读版本，必须返回具体的引用／提交缺口并保持 `WAITING_FOR_EVENT`，不能把计划消息当成已领取。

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
| 当前机制、持久控制与后台唤醒 | [040/07](../../.scratch/040-testing-strategy/issues/07-observation-port-attribution.md)、[040/08](../../.scratch/040-testing-strategy/issues/08-assigned-worktree-admission.md)、[持久控制接口](control.md) 与 [回合执行流程](execution-cycle.md)；后台唤醒沿本页指定的原生 heartbeat 核对 |

使用 execution-status 路由、只读 `overview --executions`、恢复 stale／blocked 或核对终态证据时，读取 [Execution Status 协议](execution-status.md)。原有 CLI 后端与概览仍按下述责任运行。

## 后端与写入责任

保留仓库 `scripts/agents/run.py` 及主 checkout 的 `.agent-runtime/state.sqlite3`，同仓 linked worktree 共用这一后端；`.gitignore` 已忽略其运行数据。启动时读取实际 owner、generation、授权 Effort、预约和交付，按协调协议核对原生活动。这里的容量含义沿用项目 CLI；不要套用通用技能 helper 的容量字段。

ESPocket 使用既有后端，不初始化通用技能附带的 `.agent-team/`。聊天绑定与编号回执沿 Tech Lead 协议及 039/09 的 records 交接；持久控制的收件、原生绑定、失败观察和退出 gate 见 [control.md](control.md)，其运行验收仍需真实 worker 证据。

Tech Lead 记录用户决定、查询证据和交接明确指令；Orchestrator 单写活动原票、共享 Spec／索引与执行状态。新聊天接入先核对既有授权及旧交接编号；缺回执保持待确认。共享写入、模型／推理、Agent 名额、worktree、集成、构建和设备规则均从上述协议及实际配置读取。

Device Lab 长期聊天已退役。Device Operator 原生子 Agent 按 [Device Lab 协议](device-lab.md)中保留的设备契约接收同一 Orchestrator 的设备任务与预算；受管命令产生的 attempt 和预约状态仍进入同一账本。Orchestrator 汇总证据、回填活动原票并安排修复。设备调度由同一 Orchestrator 按明确准入执行，不恢复历史 loop 或另设设备调度器；本轮设备后置。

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
使用 start-agent-team，以 Tech Lead 身份启动当前项目。
```

如需直接检查或手动恢复，也可在 Orchestrator 普通项目聊天发送，无需填写票号：

```text
使用 start-agent-team，以 Orchestrator 身份启动或恢复当前项目。
```

设备反馈由用户提交 Tech Lead；Orchestrator 按需派发 Device Operator 原生子 Agent，沿历史 [Device Lab 协议](device-lab.md)中的设备契约执行。

首次接入尚未收件时，从[配置记录](../../.scratch/039-parallel-delivery/records/2026-10-21-agent-team-project-setup.md#首次接入与手动恢复)发现待交接内容，沿用原编号；仅在消息工具不可用而需要人工转交时，给出该记录中的接入提示词，不把它作为日常启动参数。切换宿主或恢复不扩大原授权，具体接入与自动化状态以原票及新证据为准。
