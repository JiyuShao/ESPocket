# ADR-0033: 先以只读适配器迁移到 GitHub Issue

- Status: `accepted`
- Recorded: 2026-11-19
- Origin: 用户确认按计划迁移到纯净的 Matt + GitHub Issue 工作流

## 决定

ESPocket 采用分阶段的 Matt/GitHub Issue 迁移。第一阶段只读取 GitHub Issue，并以 `.scratch` ticket 的稳定路径标记建立映射。观察器输出缺失、重复、标题差异和状态差异，但不创建 Issue、不写回 label、不派工、不消费执行事件。

本阶段的入口是 `scripts/matt_github.py`，底层 REST 读取复用 `scripts/github_api.py`。GitHub 网络、认证和权限错误会以 `UNAVAILABLE` 返回，不能把网络失败解释成迁移完成。

## 原因

仓库现有任务图包含多个 Effort、ticket、依赖和历史 records。直接删除本地 tracker 会失去任务和验收的可追溯来源。只读观察可以先确认 GitHub 是否能完整表达任务图，并给出可复核的切换门槛。

## 后续门槛

只有所有 active ticket 都有唯一 Issue 映射，依赖和 Matt 状态都能重建，历史 records 有归档位置，并且完成一次删除本地缓存后的恢复演练，才允许切换任务权威并移除 `.scratch` 业务 tracker。Workflow Engine 继续保持停用，LoopX、云 CI 和真实设备操作不属于本迁移。
