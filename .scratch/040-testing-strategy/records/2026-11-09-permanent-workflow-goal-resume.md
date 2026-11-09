# 永久 Workflow Goal 恢复与全量 ready 前沿交接

2026-11-09，用户明确要求“全部帮我执行”，并确认采用宽泛的看板自动流转。随后用户要求进一步去除机制和业务耦合，故永久 Goal 定义为纯工作流生命周期：发现可执行输入，核对依赖和资源，调度并收取结果，验证后推进后继；遇到阻塞记录等待条件；没有动作时进入 `WAITING_FOR_EVENT`，条件变化后恢复执行。具体项目的基线、票据、PR、设备、CI、分支、发布和真机门槛由当前项目 policy 与原票决定，不写入永久 Goal。本次交接只复用唯一 Orchestrator，不创建新聊天、调度器或 Device Lab；保留现有资源边界。

Goal 所有者是原生 Orchestrator `01a153ef-5bce-7053-bb82-44315bc10c87`，owner `codex-01a153ef`、generation 2。Tech Lead 只监督真实回合、校验 Goal／heartbeat 和交接异常。实际 App 配置已核对：`espocket-orchestrator` ACTIVE／15 分钟，`tech-lead` ACTIVE／30 分钟；两者分别是执行唤醒与低频监督，不把定时触发当成业务动作完成证据。

```agent-control
{
  "schema_version": 1,
  "id": "tech-lead-20261109-pure-workflow-02",
  "action": "execute",
  "host_id": "local",
  "target_thread_id": "01a153ef-5bce-7053-bb82-44315bc10c87",
  "authorization": "用户明确授权继续执行当前项目的已授权工作流前沿，并采用业务无关永久 Workflow Goal：持续维护工作流前沿，核对状态、依赖、资源和在途执行，收取结果，推进后继，处理失败和等待条件；无动作时进入 WAITING_FOR_EVENT。项目基线、ready 信号、PR、设备、CI、分支、发布和真机门槛继续由当前 project policy 与原票决定。同步核对 Goal、15 分钟 Orchestrator heartbeat、30 分钟 Tech Lead heartbeat 和当前 owner/generation。不得创建第二 Orchestrator、替代调度器或恢复 Device Lab。",
  "tickets": [
    ".scratch/040-testing-strategy/issues/08-assigned-worktree-admission.md"
  ]
}
```

本记录仅保存用户授权与稳定交接编号；是否收到、实际回合加载、派工、交付、Goal 状态和未来唤醒分别以原生回执、共享账本和下一次真实 heartbeat 验证。
