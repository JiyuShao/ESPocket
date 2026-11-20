# ADR-0034: GitHub Issue 作为任务权威并退役本地 tracker

- Status: `accepted`
- Recorded: 2026-11-19
- Origin: 用户确认按计划把项目恢复为纯净 Matt + GitHub Issue 流程
- Supersedes: [ADR-0032](0032-disabled-workflow-engine-manual-matt-github.md) 中“暂不迁移或删除 `.scratch`”的临时边界

## Decision

GitHub Issue 是 ESPocket 的唯一业务任务来源。Matt 状态通过 Issue labels 表达，需求、范围、依赖和验收条件写入 Issue body，后续决定写入 Issue comments。代码、测试和文档留在 Git 仓库，Pull Request 保存审查与合并事实，构建、测试和设备原始日志使用 artifact 或明确链接。

历史 `.scratch` ticket、Spec 和 records 已完成到 GitHub Issue 的 201 条唯一映射，并通过 [迁移清单](../migrations/README.md) 以及 records SHA-256 清单留下路径、hash、Issue 编号和状态证据。删除前的完整仓库快照保存在 `pre-github-issue-migration` tag。工作树删除 `.scratch`，不再接受本地 ticket 创建或 records 作为业务状态输入。

Workflow Engine、scheduler loop 和 LoopX 继续停用。执行 runtime 中的 claim、owner、generation、lease 和资源占用只表示临时执行事实，不写回 Matt 业务状态，也不构成任务看板。

## 2026-11-20 退役更新

日常工作由用户发起，使用 GitHub Issue、开发分支、本地校验和人工合并的 PR。在仓库删除 Workflow Engine、事件 CLI 和项目 Stop hook。旧运行数据及设备预约、串口占用、备份与恢复继续由原设备工具管理。

## Consequences

- 新任务必须在 Matt/GitHub Issue 中创建和分诊。
- 本地没有第二套任务状态，也不会因本地文件变化触发派工。
- 需要恢复历史内容时，使用迁移 tag 和映射清单，不重新启用 `.scratch` tracker。
- GitHub API 认证、网络或权限失败时保持 fail closed，不能把失败解释为任务完成或状态变更。
