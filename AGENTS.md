# ESPocket Agent 指南

## 当前入口

项目使用手动 Matt + GitHub Issue + Pull Request 流程。先读取 [项目启动配置](docs/agents/team.md) 和 [Tech Lead 协议](docs/agents/tech-lead.md)。

GitHub Issue 保存需求、范围、依赖、验收条件和状态。Pull Request 保存代码交付、审查和合并事实。`.scratch`、本地 ticket、records 和 Workflow Engine 不属于当前业务入口。

## 任务执行

只有带 `ready-for-agent` 的 Issue 才进入 Agent 执行。Tech Lead 负责分诊、范围和验收条件。执行 Agent 负责实现、检查和提交固定 commit。用户负责最终审核和合并 PR。

串行小任务使用临时开发分支。确实需要并行时才创建独立 worktree。`develop` 只用于集成和当前项目基线。

## 领域与校验

修改某个领域前，按 [领域文档规则](docs/agents/domain.md)读取 GLOSSARY 和相关 ADR。修改 Markdown 后运行：

```bash
python3 scripts/docs/check.py --markdown
```

修改架构 SVG、图生成器或布局检查器后，再运行：

```bash
python3 scripts/docs/check.py --diagrams
```

修改 firmware 源码、资源或结构后运行：

```bash
python3 scripts/check.py
```

真机操作只能通过受管 Device Operator 入口执行。设备身份、单串口保护、适用的备份与恢复要求和原始证据必须保留。
