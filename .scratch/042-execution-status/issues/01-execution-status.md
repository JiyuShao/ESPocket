# 01 — 实现并独立复验 Execution Status

Sequence: 01
**Status:** resolved
**Blocked by:** None.

## Problem

独立执行状态必须表达真实执行事实，同时保持 Matt triage、既有资源账本和设备状态不变。

## Scope

新增 `scripts/agents/execution_status.py`、对应测试和 `docs/agents/execution-status.md`；以独立 CLI 复用已跟踪的 Store。不复制未跟踪的 run/control/integration/tracker 后端。协议入口用当前实际存在且已授权的最小文档指针。主工作区同名草稿未经接收，不能视为实现或直接覆盖。

## Acceptance Criteria

- [x] 新模块和可运行 CLI 使用同一 journal，仅追加独立不可变 execution 记录；无旧行更新和 ticket 写入。
- [x] 状态词汇、允许转换、准入引用、实际执行和终态证据的边界有权威协议；计划不能冒充 running，完成不代表设备 PASS 或关闭 Matt ticket。
- [x] owner/generation fence 与前态 CAS 原子校验；阻塞/stale 包含责任、原因、下一步及恢复条件，保留现有占用。
- [x] 隔离测试覆盖旧数据库行和 ticket 字节在成功及失败后不变、失效代次、非法转换、准入不足、证据不足、并发冲突及真实 CLI。
- [x] 固定源码经不同原生 Agent 独立 review 与复验，在唯一集成线串行组合；受影响回归完成，Markdown 全局既有缺口如实记录。

## Constraints

不操作串口、不更改设备或既有执行任务、不新增调度器，不恢复云 CI；`ci_passed=false`。新机制不接管现有资源锁，状态引用只证明已核验的事实。

## Comments

2026-11-08：按用户最新明确授权建立窄范围机制 Effort。开发须先领取独立 worktree 和文件范围；原设备 UNKNOWN 占用保留。交付不等于发布或设备验收。

## Resolution

2026-11-08：仅本票基础机制完成。当前票据重新准入 delivery-46864cb53ff243a184f2e5efdaf79476，source f2fc969e898c8db6afee5ac94ba9a6c2969e5801；不同原生 Agent 独立 APPROVE，45 tests／0 skip，加三个负控。正式 SOURCE check-46d8edeae62c4dc58905d8a59e98905c passed；先前沙箱 Git snapshot 失败 check-fe8d5419cc884585bdea5ee2ea4ea968 保留，不覆盖。

唯一集成 integration-cf18f7a5ba3f46c3bf5ceeab75bd4295，实际 worktree `/Users/jiyu/.codex/worktrees/provenance-integration-20261108/ESPocket`，完整 HEAD `19d15a8fdf873cce3abac92f2642e12f329d4f12`，owner `codex-01a153ef`／generation 2。该组合重新运行19＋15＋7＋4测试均0，CLI help0；Markdown原命令1，基线缺失039 Spec，新增协议链接0。无全量gate／候选／设备通过主张。

只追加execution记录，不修改Matt/旧账本/设备占用；无刷机或云CI。run／overview由[02](02-safe-cli-overview.md)继续。完整事实见[基础机制集成记录](../records/2026-11-08-primitive-integration.md)。
