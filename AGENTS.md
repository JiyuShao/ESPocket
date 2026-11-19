# ESPocket Agent 指南

## Agent 工作入口

启动或恢复 Agent Team 前先读取[项目启动配置](docs/agents/team.md)；Tech Lead 负责用户需求、方案和明确指令交接，协议见 [Tech Lead 协议](docs/agents/tech-lead.md)。用户明确确认 `ready-for-agent` 后，Orchestrator 才按协调协议领取并执行对应就绪票据。

### Issue tracker

需求、任务、状态、依赖与验收以 Matt/GitHub Issue 为权威。迁移清单和历史来源见 [issue tracker 指南](docs/agents/issue-tracker.md)。

### Triage labels

使用五个规范 Matt triage role。定义见 [triage labels](docs/agents/triage-labels.md)。

### Domain docs

本仓库以 `GLOSSARY.md` 作为术语唯一权威；修改某个领域前，按 [domain docs](docs/agents/domain.md) 先读 GLOSSARY 和相关 ADR。

### 协调与并行执行

协调需求／设计、分派子 Agent、接收交付、集成或安排真机验收前，读取 [Orchestrator 协议](docs/agents/coordinator.md)。对用户已授权、已就绪且范围独立的多项任务，按协议领取后使用原生子 Agent 并行执行；子 Agent 和派生任务共用预算。用户继续通过 Matt 提需求与设计，原票持有状态与验收。

作为执行、测试／审查、集成或设备 Agent 收到任务包时，读取 [执行者协议](docs/agents/executor.md)，核对共享状态路径、代次和独立 worktree。设备操作通过统一预约入口运行。

## 文档工作流

按照 `docs/README.md` 将每类含义写入对应权威位置。工作范围、依赖与验收写入 GitHub Issue；决定写入 Issue comments，代码交付写入 Pull Request，测试和设备原始证据写入 artifact。旧 `.scratch` 只作为迁移前历史归档，不再创建新文件。

修改文档后运行 `python3 scripts/docs/check.py --markdown`。
修改架构 SVG、图生成器或图布局检查器后，另运行 `python3 scripts/docs/check.py --diagrams`；CI 通过 `python3 scripts/check.py --diagrams` 执行统一检查。

修改 firmware 源码、资源或结构后运行 `python3 scripts/check.py`；完整构建与真机验收按对应 ticket 独立执行。Host checks 的环境准备与目录规则见 [Firmware README](firmware/README.md)。
