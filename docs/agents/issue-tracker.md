# Issue tracker：Matt/GitHub Issue

项目的任务权威是 GitHub Issue。Matt 负责需求、分诊、状态和验收信息，代码仓库负责源码、测试和文档。当前 Workflow Engine 已停用，任务不会由本地 scheduler 自动派工。

## GitHub Issue 约定

每个可执行任务对应一个 GitHub Issue。Issue body 第一行使用稳定映射标记：

```text
<!-- espocket-ticket: .scratch/001-example/issues/01-task.md -->
```

迁移清单位于 [docs/migrations](../migrations/README.md)。标记中的 `.scratch` 路径是历史来源标识，不表示本地文件仍是任务入口。

Matt 状态使用一个同名 label：

- `needs-triage`
- `needs-info`
- `ready-for-agent`
- `ready-for-human`
- `wontfix`
- `resolved`

`ready-for-agent` 表示用户已授权 Agent 执行。依赖、资源、暂停和唯一 Owner 条件仍需满足。`ready-for-human` 只表示下一步需要人工或物理设备。

Issue body 保存需求、范围、依赖和验收条件。后续决定写入 Issue comments。代码交付、审查和合并写入 Pull Request。构建、测试和设备原始日志保存为 artifact 或明确链接。`claim`、`owner`、`generation`、`lease` 和资源占用属于执行事实，不写成 Matt 业务状态。

## 创建和更新任务

新需求先由 Matt 创建或更新 GitHub Issue，补齐标题、范围、依赖、验收条件和一个 Matt 状态 label。不得新建 `.scratch` ticket，也不得把本地 execution runtime 当作任务看板。

只读观察和迁移校验使用：

```bash
python3 scripts/matt_github.py --owner JiyuShao --repo ESPocket-Private --state all
```

需要导入历史 ticket 时使用迁移工具。默认只生成计划，只有明确的迁移操作才使用 `--write`：

```bash
python3 scripts/matt_github_migrate.py \
  --owner JiyuShao --repo ESPocket-Private --write
```

网络、认证或权限失败时保持 fail closed。失败不能被解释为任务不存在、迁移完成或状态已改变。

## 历史归档

迁移前的 `.scratch` 内容作为历史来源保留在 Git 历史和迁移清单中。迁移期间禁止修改旧 ticket 来伪造 GitHub 状态。完成链接迁移、归档核验和恢复演练后，才可以删除工作树中的 `.scratch` 目录和本地 tracker 脚手架。

历史 `records` 不再作为持续任务机制。需要保留的事实进入对应 GitHub Issue comment、Pull Request、artifact 或 ADR。迁移清单只用于审计映射，不承担当前状态。
