# 2026-11-09 — 用户恢复 009 AI Native

用户明确要求恢复 009 AI Native foundation。恢复范围为当前 Spec 与 tickets 的未完成后继，不重做 01/02 已完成的 Semantic Registration 与 Brightness Adapter。

## 恢复边界

- 先由 Orchestrator 重新核对 03–08 的依赖、当前契约和有效证据，恢复前沿并完成必要分诊。
- 只有 Matt `Status: ready-for-agent` 的票进入编码派工；`needs-triage`、`needs-info` 保持待收敛，不通过恢复决定自动跳过设计或信息门槛。
- 03–05 是最小 mainline：本地 Assistant 入口、user-goal authorization、cancellation/result 语义；06 依赖其完成后再推进 Native capability。
- 07 Runtime capability 继续受 package trust、Runtime keyboard isolation 和 06 约束。
- 08 Agent Manager/XiaoZhi 继续单列，先核对锁定 Provider、Audio Owner 和会话边界；本次恢复不选择新 Provider、不操作设备、不开放远程写入。

## 状态与下一步

009 从用户暂缓恢复为可重新分诊的 active Effort。Orchestrator 负责写入执行状态、领取任务、独立审查、集成和候选；Tech Lead 只负责监督和用户决策交接。
