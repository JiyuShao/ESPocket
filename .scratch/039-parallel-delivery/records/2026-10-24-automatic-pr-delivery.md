# 2026-10-24 自动 PR 交付

## 用户决定

用户要求：「还有就是执行完了帮我自动提 pr 啊，我主要通过 pr 合代码」。对已授权任务，完成适用本地检查和独立复验后，自动推送精确批次分支并创建／更新 PR；默认由用户在 PR 中合并。以此替代 2026-10-19／20 历史决定中的默认自动合并，保留 develop／固定 release／main 分工及原验收门槛。

长期操作规则由 [Orchestrator 协议](../../../docs/agents/coordinator.md#分支与集成位置)持有，架构决定同步至 [ADR-0026](../../../docs/adr/0026-development-integration-and-verified-release-promotion.md)。PR URL 是批次交付条件，本地 commit 或冻结完成仍须继续发布。远端故障或合法 base 缺失保存具体 blocker 和下一步，由同一自动化恢复；等待合并不阻止其他独立 ready 工作。自动 PR 不提前关闭仍有真机或其他验收条件的票。

## 接续与写入责任

交接编号 `team-auto-pr-delivery-20261024-01`，目标为既有 Orchestrator `01a153ef-5bce-7053-bb82-44315bc10c87`。Tech Lead 保存本记录、长期协议和既有 `espocket-loop` 提示词；Orchestrator 在安全点接收，单写活动原票、039 Spec 与运行账本。

执行侧须回查已完成但未提 PR 的授权固定交付，含本机 GitHub API 恢复、团队机制修复、ready 授权改动，按依赖组合适当批次并补提 PR。在现有控制计划中持久保存待发布动作、精确版本及失败接续，使本地集成完成但无 PR 的交付继续可见；实际实现及验证由执行侧记录。沿用 git 推送和 `scripts/github_api.py`／`GITHUB_TOKEN`，Codex GitHub 保持禁用。保护既有脏 checkout 与暂存内容，不整体提交无关历史修改。

## 持久实施指令

```agent-control
{
  "schema_version": 1,
  "id": "team-auto-pr-delivery-20261024-01",
  "action": "execute",
  "host_id": "local",
  "target_thread_id": "01a153ef-5bce-7053-bb82-44315bc10c87",
  "authorization": "用户要求执行完自动提 PR，主要通过 PR 合代码。按本记录与当前协调协议，将自动推送/创建或更新真实 PR 纳入已授权批次交付，补查既有未发布的授权固定交付；默认由用户合并。沿既有039/07和同一control/账本/自动化落实待发布动作、失败接续及验收，保留适用检查、原票/设备/发布门槛及脏工作区，不另建调度器，Codex GitHub保持禁用。",
  "tickets": [
    ".scratch/039-parallel-delivery/issues/07-development-release-promotion.md"
  ]
}
```

同号内容保持不变；后续 `control sync` 可恢复收件，避免仅靠跨会话消息保存要求。

## 验证与实际状态

本记录建立时，消息工具已接受本编号交接，但尚无该编号的实施回执或新 PR 链接。协议落盘、自动化更新、执行侧应用和 PR 实际创建分别核实；后续事实在此补充，不以消息成功代替实际交付。

随后原生快照确认 Orchestrator 当前回合回执：「收到自动 PR 交接；我会把它作为新的持久指令接入，先保护 Tech Lead 正在窄写的文件，继续当前两个票的安全点、范围修复和独立复验。」这是收到回执，尚非 PR 创建成功。

原生 `automation_update` 已返回 `espocket-loop / update / ACTIVE`；只读回查提示词包含本决定，目标仍为同一 Orchestrator，每十分钟。原暂存 patch SHA-256 仍为 `e8e8f8ed1e861889e3d2470b9cf8a073171e06e7a5d6f421b615495d05c3655d`。尚无本次新 PR URL，执行侧须继续履行发布交付。

`control.discover` 已实际解析本编号及原票引用；Markdown 检查 568 文件通过，`git diff --check` 通过。这里只验证协议和持久指令，程序级发布 gate、运行接续和新 PR 实际创建仍由执行侧提供证据。
