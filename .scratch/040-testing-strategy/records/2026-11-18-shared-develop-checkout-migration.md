# 2026-11-18：共享 develop checkout 迁移

## 决定

用户确认 Tech Lead 与 Orchestrator 共用 `develop` checkout；只有开发、研究、测试和审查子任务进入独立 worktree。该决定由 [ADR-0031](../../../docs/adr/0031-shared-develop-checkout-and-child-worktrees.md) 固化。

## 当前事实

- 共享集成 checkout：`/Users/jiyu/.codex/worktrees/03504-host-evidence-review/ESPocket`
- 分支：`develop`
- 当前本地与 `origin/develop`：`f7dd65d9623b6ad22a59704ccfa5f6525d0f7c52`
- checkout 在迁移检查时 clean；没有正在运行的 TaskExecution，ready 和 blocked 记录仍由原 Orchestrator 继续处理。
- 设备 recovery／UNKNOWN 占用保持原样，没有新增设备操作或释放动作。

## 运行规则

1. Orchestrator 取得 `integration-lock` 后，才在共享 `develop` checkout 合入已接受交付、运行组合检查和准备候选。
2. Tech Lead 在安全交接点直接更新 Spec、ticket、ADR 或 records；Orchestrator 集成或更新执行状态时，Tech Lead 只读并发送带编号的变化交接。
3. 子任务继续从固定 `develop` commit 创建 `feature/<effort>-<ticket>-<slug>` 分支和独立 worktree。
4. PR、人工 merge、云 CI 禁用、设备 lease、owner/generation 和证据门槛保持不变。

## 迁移限制

当前 Codex 应用将该 checkout 标记为 Orchestrator 所有的 managed worktree，Tech Lead 不能把它再次附着为第二个写入工作区。路径不移动；Tech Lead 的只读核验和受控命令直接针对该共享路径执行，保持唯一写入 Owner。
