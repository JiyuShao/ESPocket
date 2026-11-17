# 永久 Workflow Goal 原始交接记录

此文件保留 `tech-lead-20261109-permanent-workflow-01` 的原始授权内容，作为不可变交接来源。后续纯工作流交接记录单独保存，不回填此记录。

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

原始交接只保存用户授权与稳定编号；后续加载、派工、交付和 Goal 状态由执行账本记录。
