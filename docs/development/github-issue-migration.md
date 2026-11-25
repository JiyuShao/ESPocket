# GitHub Issue 迁移观察器

项目已完成从本地 `.scratch` tracker 到手动 Matt/GitHub Issue 工作流的切换。GitHub Issue 是当前唯一的业务任务来源；本地调度器已移除，观察器仅保留只读核对能力，不会创建、修改或关闭 GitHub Issue。

## 稳定映射

迁移期间每个本地 ticket 对应一个 GitHub Issue。Issue body 需要包含一行稳定标记：

```text
<!-- espocket-ticket: .scratch/001-example/issues/01-task.md -->
```

这些 `.scratch` 路径只用于历史映射和审计，不表示当前工作树仍存在本地 ticket。GitHub Issue 的 labels 使用 Matt triage 状态：`needs-triage`、`needs-info`、`ready-for-agent`、`ready-for-human`、`wontfix` 和 `resolved`。同一 Issue 只能有一个 Matt 状态 label。PR 会从 Issue 列表中过滤掉，不会被当作任务。

## 只读检查

需要 `GITHUB_API_TOKEN`。观察器只读仓库 Issue，并输出 JSON 报告：

```bash
python3 scripts/matt_github.py \
  --root . \
  --owner JiyuShao \
  --repo ESPocket-Private \
  --state all
```

输出状态为 `OBSERVED` 时，报告包含迁移映射中的 ticket 数量、GitHub Issue 数量、未映射 Issue、重复映射，以及标题和 Matt 状态差异。网络、权限、认证或 GitHub 返回异常时输出 `UNAVAILABLE`，不会退回到猜测或自动修改本地状态。

## 当前边界

历史 `.scratch` ticket、Spec 和 records 不再作为任务来源。历史映射保存在 `docs/migrations/scratch-github-issue-map.json`，records 的路径和 SHA-256 保存在 `docs/migrations/records-archive-manifest.json`，删除前完整仓库快照保存在 `pre-github-issue-migration` Git tag。需要恢复历史内容时使用 Git 历史、迁移 tag 和清单，不重新启用本地 tracker。切换后的 Issue 保存需求、依赖、验收和公开状态，代码仓库保存源码、测试和文档，构建与设备原始日志保存为 artifact 或明确链接。
