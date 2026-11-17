# 永久 Workflow Goal 恢复与全量 ready 前沿交接

2026-11-09，用户明确要求“全部帮我执行”，并确认采用宽泛的看板自动流转：以当前 `develop` 为基线，`ready-for-agent` 票自动进入队列；每次交付、PR 合并或失败后立即重算后继；PR merge 由用户人工完成；没有可执行动作时进入 `WAITING_FOR_EVENT`。本次交接只复用唯一 Orchestrator，不创建新聊天、调度器或 Device Lab；保留设备 UNKNOWN lease、单串口边界、云 CI 关闭和现有生产／真机门槛。

Goal 所有者是原生 Orchestrator `01a153ef-5bce-7053-bb82-44315bc10c87`，owner `codex-01a153ef`、generation 2。Tech Lead 只监督真实回合、校验 Goal／heartbeat 和交接异常。实际 App 配置已核对：`espocket-orchestrator` ACTIVE／15 分钟，`tech-lead` ACTIVE／30 分钟；两者分别是执行唤醒与低频监督，不把定时触发当成业务动作完成证据。

```agent-control
{
  "schema_version": 1,
  "id": "tech-lead-20261109-permanent-workflow-01",
  "action": "execute",
  "host_id": "local",
  "target_thread_id": "01a153ef-5bce-7053-bb82-44315bc10c87",
  "authorization": "用户明确授权继续执行全部当前 ready-for-agent 前沿，并采用宽泛永久 Workflow Goal：以当前 develop 为准自动派工、并行开发／复验／审查，唯一 writer 串行集成，PR merge 由用户人工完成，合并后立即推进后继；无动作时进入 WAITING_FOR_EVENT。同步核对 Goal、15 分钟 Orchestrator heartbeat、30 分钟 Tech Lead heartbeat 和当前 owner/generation。不得创建第二 Orchestrator、替代调度器或恢复 Device Lab；保留设备 UNKNOWN lease、单串口、云 CI 关闭及生产／真机门槛。",
  "tickets": [
    ".scratch/040-testing-strategy/issues/08-assigned-worktree-admission.md"
  ]
}
```

本记录仅保存用户授权与稳定交接编号；是否收到、实际回合加载、派工、交付、Goal 状态和未来唤醒分别以原生回执、共享账本和下一次真实 heartbeat 验证。
