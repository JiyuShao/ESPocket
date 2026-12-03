# ADR-0033: 先以只读适配器迁移到 GitHub Issue

- Status: `superseded`
- Recorded: 2026-11-19
- Superseded: 2026-11-24 by [ADR-0034](0034-github-issues-authoritative-local-tracker-retired.md)
- Origin: 用户确认按计划迁移到纯净的 Matt + GitHub Issue 工作流

## 决定

ESPocket 采用分阶段的 Matt/GitHub Issue 迁移。第一阶段只读取 GitHub Issue，并以 `.scratch` ticket 的稳定路径标记建立映射。观察器输出缺失、重复、标题差异和状态差异，但不创建 Issue、不写回 label、不派工、不消费执行事件。

本阶段的入口是 `scripts/matt_github.py`，底层 REST 读取复用 `scripts/github_api.py`。GitHub 网络、认证和权限错误会以 `UNAVAILABLE` 返回，不能把网络失败解释成迁移完成。

## 原因

仓库现有任务图包含多个 Effort、ticket、依赖和历史 records。直接删除本地 tracker 会失去任务和验收的可追溯来源。只读观察可以先确认 GitHub 是否能完整表达任务图，并给出可复核的切换门槛。

## 完成证据

迁移门槛已满足：映射清单记录 201 个 ticket 到 201 个 GitHub Issue 的唯一映射；依赖和 Matt 状态由 Issue 与迁移清单表达；records 已由 `records-archive-manifest.json` 固定路径与 SHA-256，并可从 `pre-github-issue-migration` tag 恢复。当前工作树不包含 `.scratch`、本地 records 或 tracker，因此本 ADR 的只读观察阶段已由 ADR-0034 的 GitHub Issue 权威决策取代。

## 后续门槛

本 ADR 的后续门槛已完成并不再作为当前切换门槛。日常任务必须使用 GitHub Issue、开发分支和人工合并的 PR；需要恢复历史内容时使用迁移 tag 和清单，不重新启用 `.scratch` 业务 tracker。本地调度器不会参与，LoopX、云 CI 和真实设备操作不属于本迁移。
