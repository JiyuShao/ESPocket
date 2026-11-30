# 迁移归档

`scratch-github-issue-map.json` 是 2026-11-19 生成的本地 ticket 到 GitHub Issue 的不可变映射清单。它保存每个 ticket 的源文件 SHA-256、公开 Matt 状态、Issue 编号和 GitHub 状态，用于迁移后的审计与历史恢复核对。

当前仓库已经完成 201 个 ticket 到 201 个 GitHub Issue 的唯一映射。这个清单是历史迁移证据，不承担任务状态，不替代 GitHub Issue，也不承担任务调度。

`.scratch`、本地 records 和 tracker 已从工作树移除，不再作为任务来源。删除前的完整仓库快照保存在 `pre-github-issue-migration` Git tag；映射清单与 records 归档清单支持恢复历史路径、内容 hash、Issue 编号和状态证据。需要恢复历史内容时使用 Git 历史、迁移 tag 和清单，不重新启用本地 tracker。

历史 records 的路径和 SHA-256 清单见 [records-archive-manifest.json](records-archive-manifest.json)。
