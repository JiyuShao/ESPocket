# ADR-0029: Delivery Stage 与 Execution Observation 分层

- Status: `accepted`
- Recorded: 2026-11-09
- Supersedes: [ADR-0028](0028-execution-status-separate-from-matt.md)
- Origin: 用户确认将用户可见进度和后台执行事实分层

## Decision

ESPocket 保留 Matt 的 `Status:` 作为需求、授权、依赖和验收权威；运行时增加清晰的
用户主状态 `Delivery Stage`，并将执行事实放入 `Execution Observation` 字段。

`Delivery Stage` 固定为：

```text
待开发 → 执行中 → 待合并 → 待生成候选 → 待验收 → 验收中 → 完成
```

`已暂停` 和 `已取消` 是控制／终态。`阻塞`、`待用户决策`、`stale` 和 `失败`均为
观察字段，不再作为第二套主状态。观察字段记录等待对象、原因、下一动作、证据引用和
证据有效性。

Orchestrator 是唯一执行写入者；Tech Lead 只读投影并负责用户决策和恢复指令。状态、
依赖、owner/generation、资源锁和证据准入由正式代码和本地 SQLite 账本校验；AI 只负责
需求理解、优先级和可执行前沿建议。

## Consequences

- 用户只需理解一条 Delivery Stage 主轴，不必把阻塞、失败和 stale 当成额外阶段。
- `blocked`／`stale`／`failed` 保留既有资源占用，避免未知副作用被自动重派；`已暂停`在安全点释放并保存恢复阶段。
- PR 合并后才能生成 candidate；candidate、验收证据和阻塞清除后才可进入完成。
- 独立开发、审查和下一批准备继续并行；integration、production build 和 serial-port 仍各自单持有。
- 旧 `execution_status`、`resume_status` 和旧 `blocked` 主状态不再保留；已有记录必须一次性转换为新字段后才能继续运行。当前共享账本为空，无需迁移数据。

## Rejected alternatives

- 把 `blocked`、`待用户`、`stale`、`failed` 都做成主状态：用户难以判断实际交付阶段，也会产生大量非法转换。
- 只保留用户阶段而不保存后台观察：无法证明锁、owner、代次和证据来源，不能安全恢复。
- 新增常驻后台调度服务：与项目现有本地 Store 和唯一 Orchestrator 冲突，增加第二套执行权威。
