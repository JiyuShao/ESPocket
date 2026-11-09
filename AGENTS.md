# ESPocket Agent 指南

## 主动校验与冲突处理

Agent 对用户需求、设计与执行方案保持主动校验。发现指令与当前有效的需求、设计、验收条件、代码契约或可验证运行事实存在实质冲突时：

- 先核对来源与时效：当前会话中用户明确确认的目标或决定、现行 Spec／ticket／ADR、已验证的代码行为与运行事实、历史 records；旧代码和历史记录是证据，不自动构成否决依据。
- 只对有证据且可能影响正确性、兼容性、安全性、架构一致性或验收的冲突提出异议；纯风格和个人偏好按用户选择处理。
- 说明问题、依据、已确认事实与推测、潜在影响、推荐方案和可行替代方案；不静默改写需求。
- 可能改变范围、公开契约、数据或安全边界、架构决策或验收条件的变更，在用户决定前不执行依赖该决定的动作；与冲突无关且已获授权的工作可以继续。
- 用户了解影响后仍坚持时，在更高优先级约束允许的范围内遵循其决定；范围、设计或验收发生变化时回填原 Spec／ticket／ADR。授权范围内的常规实现选择不额外增加确认门槛。

## Agent 工作入口

### Issue tracker

Spec 与 ticket 以版本化 Markdown 保存在 `.scratch/`。规则见 [issue tracker 指南](docs/agents/issue-tracker.md)。

### Triage labels

使用五个规范 Matt triage role。定义见 [triage labels](docs/agents/triage-labels.md)。

### Domain docs

本仓库使用单一 context。修改某个领域前，先阅读 `CONTEXT.md` 和 `docs/adr/` 中的相关记录。读取顺序见 [domain docs](docs/agents/domain.md)。

### 协调与并行执行

Agent Team 首次配置、启动或恢复前，读取[项目启动配置](docs/agents/team.md)。

Tech Lead 负责用户讨论、方案、状态解释和明确指令交接，先读取 [Tech Lead 协议](docs/agents/tech-lead.md)。Orchestrator 负责唯一执行调度，分派子 Agent、接收交付、集成或安排真机验收前，读取 [Orchestrator 协议](docs/agents/coordinator.md)。本项目内，`ready-for-agent` 即表示用户已授权执行；对已就绪且范围独立的多项任务，按协议领取后使用原生子 Agent 并行执行，仍受依赖、资源、暂停和唯一 Owner 条件约束。子 Agent 和派生任务共用预算。用户继续通过 Matt 提需求与设计，原票持有状态与验收。

作为执行、测试／审查、集成或设备 Agent 收到任务包时，读取 [执行者协议](docs/agents/executor.md)，核对共享状态路径、代次和独立 worktree。设备操作由受派 Device Operator 原生子 Agent 通过统一预约入口运行；[Device Lab 协议](docs/agents/device-lab.md)仅作为历史配置与证据索引。

## 文档工作流

按照 `docs/README.md` 将每类含义写入对应权威位置。工作范围与状态写入 `.scratch/<effort>/spec.md`；可执行工作、依赖与验收条件写入 `issues/`；有日期的证据与历史结果写入同一 Effort 的 `records/`。

修改文档后运行 `python3 scripts/docs/check.py --markdown`。
修改架构 SVG、图生成器或图布局检查器后，另运行 `python3 scripts/docs/check.py --diagrams`；CI 通过 `python3 scripts/check.py --diagrams` 执行统一检查。

修改 firmware 源码、资源或结构后运行 `python3 scripts/check.py`；完整构建与真机验收按对应 ticket 独立执行。Host checks 的环境准备与目录规则见 [Firmware README](firmware/README.md)。
