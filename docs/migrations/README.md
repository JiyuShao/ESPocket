# 迁移归档

`scratch-github-issue-map.json` 是 2026-11-19 生成的本地 ticket 到 GitHub Issue 的不可变映射清单。它保存每个 ticket 的源文件 SHA-256、公开 Matt 状态、Issue 编号和 GitHub 状态，用于切换权威后的审计与恢复演练。

当前仓库已经完成 201 个 ticket 到 201 个 GitHub Issue 的唯一映射。这个清单是迁移证据，不承担任务状态，不替代 GitHub Issue，也不重新启用本地 Workflow Engine。

`.scratch` 在完成文档链接迁移和删除本地缓存后的恢复演练前继续保留。完成演练后，历史内容通过 Git 历史和该映射清单保持可追溯。

历史 records 保存在 `pre-github-issue-migration` Git tag 的完整仓库快照中，当前工作树不再包含本地 records。路径和 SHA-256 清单见 [records-archive-manifest.json](records-archive-manifest.json)。
