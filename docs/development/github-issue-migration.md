# GitHub Issue 迁移观察器

当前项目处于手动 Matt/GitHub 迁移的观察阶段。`.scratch` 仍是现行任务来源，Workflow Engine 已停用，观察器不会创建、修改或关闭 GitHub Issue。

## 稳定映射

每个本地 ticket 对应一个 GitHub Issue。Issue body 需要包含一行稳定标记：

```text
<!-- espocket-ticket: .scratch/001-example/issues/01-task.md -->
```

GitHub Issue 的 labels 使用 Matt triage 状态：`needs-triage`、`needs-info`、`ready-for-agent`、`ready-for-human`、`wontfix` 和 `resolved`。同一 Issue 只能有一个 Matt 状态 label。PR 会从 Issue 列表中过滤掉，不会被当作任务。

## 只读检查

需要 `GITHUB_TOKEN`。观察器只读仓库 Issue，并输出 JSON 报告：

```bash
python3 scripts/matt_github.py \
  --root . \
  --owner JiyuShao \
  --repo ESPocket-Private \
  --state all
```

输出状态为 `OBSERVED` 时，报告包含本地 ticket 数量、GitHub Issue 数量、未映射 Issue、重复映射，以及标题和 Matt 状态差异。网络、权限、认证或 GitHub 返回异常时输出 `UNAVAILABLE`，不会退回到猜测或自动修改本地状态。

## 迁移门槛

在 GitHub 能完整重建本地任务图前，不删除 `.scratch`、`scripts/tracker` 或历史 records。切换权威需要先解决所有缺失映射、重复映射、状态冲突和未表达的依赖。切换后，Issue 保存需求、依赖、验收和公开状态，代码仓库保存源码、测试和文档，构建与设备原始日志保存为 artifact 或明确链接。
