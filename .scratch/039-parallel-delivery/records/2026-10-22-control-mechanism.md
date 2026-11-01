# 持久指令与回合检查实施

## 用户目标与责任

用户明确要求：“每次还都让你亲自介入吗？就不能形式化机制化保证吗？”本次落实自动执行体系的可检查部分，不再仅追加提示词。该实现沿用 [039/08](../issues/08-continuous-loop-scheduling.md) 和 [039/09](../issues/09-tech-lead-orchestrator-handoff.md)，没有另建账本或调度服务。

交接编号 `team-control-mechanism-20261022-01`。Tech Lead 准备 CLI 实现、隔离测试和说明，不写生产账本、活动票、共享 Spec 或原暂存区。现有 Orchestrator 接收、核对、复验并负责运行激活与活动状态；当前已明确告知实施文件写入范围，避免并行覆盖。

## 实现

[控制机制说明](../../../docs/agents/control.md)定义持久指令、收件、原生绑定、回合退出检查及故障恢复。新增 `scripts/agents/control.py`、`scripts/agents/tests/test_control.py`，在原 `run.py` 接入 extension 与新 Effort 精确票准入。所有状态仍使用原 Store；收件和派工分别报告。

结构化指令保存于已有 Markdown records，消息失败后下一次唤醒可重新发现；同号冲突拒绝且原子回滚。已收到需求但仍未领取、worker 缺少绑定、已交付但未复验、原生证据过期或尚有可推进工作时，`plan --finish` 返回非零。恢复不因失败或过期自动释放未知执行占用。

## 检查与运行事实

最终完整 Agent 回归 88 项：73 项执行通过，15 项按原有进程检查环境限制跳过；其中控制模块 18 项全部通过。覆盖真实 CLI 退出拒绝、按票暂停恢复、完成一票后继续另一票、新唤醒观察前一失败、退避和重复观察、共享聊天 cwd 下实际命令目录证据等。557 份 Markdown 检查及 `git diff --check` 通过。原有暂存补丁基线为 `e8e8f8ed1e861889e3d2470b9cf8a073171e06e7a5d6f421b615495d05c3655d`，本次最终核对未改变。

Orchestrator 已在当前真实回合读取代码，将原 `team-idle-loop-repair-20261022-01` 保存为结构化块，并执行 `control sync` 得到 `received`。这只证明该指令已程序收件；原生领取绑定、固定交付及后继动作继续由其核验，不能提前报告全链路通过。

## 040/01 真实执行回执

040/01 曾由原生 worker `01a1623a-9580-78e0-ab29-5f255680e81e` 执行，主回合 `01a1624d-532e-7411-9472-be116c47d8ce` 的真实 command cwd 包含 `/private/tmp/espocket-040-01-testing-matrix`，固定交付为 `a2b1a0843e27d9f157cf45c48c9466c3a1d62d5f`。矩阵与离线证据已在该 worktree 固定；检查结果和限制回填原票。worker 已结束，历史 read_thread 证据保留，未伪造 active 绑定。

Orchestrator 后续错误地先释放了该 delivered claim，随后按控制 v2 规则停止重派；当前 `control.plan --finish` 返回 `3`，动作是 `reconcile_missing_delivery`，明确暴露“已交付但未登记 delivery”的历史缺口。此缺口保留为待修复状态，不提升为复验通过或整票完成。

控制 v2 固定快照：`.agent-runtime/control-mechanism-20261022/v2/manifest.json`，SHA-256 `206cd42c64f019e0fa045b0df7a4fef24f26ac0a5a86d33146d3f697105283d3`；清单记录最终 88 项（73 通过、15 环境 skip），控制测试 18 项通过。该快照替代 v1；其限制仍包括无独立 native-host 认证、无已验证 host exit hook、完整 runtime acceptance pending。

现有 `espocket-loop` 已通过原生 automation 接口更新，保持 ACTIVE、十分钟周期及同一 Orchestrator 目标；保存的提示要求每次收件、真实原生观察、绑定、恢复和退出检查。只读核对配置与更新回执均已取得；更新后的下一次定时回合执行仍须另记实际证据。

实际 `claim-22cdfa25b28b4b3da8953aff1be3bffe` 已领取 040/01，worktree 为 `/private/tmp/espocket-040-01-testing-matrix`、分支为 `feature/040-01-testing-matrix`。一次真实 `plan --finish` 因未绑定 native worker 返回 3，证明缺口没有被判成完成。随后原生读取核实 worker `01a1623a-9580-78e0-ab29-5f255680e81e` 的活动回合在该目录执行命令，已生成交付 `a2b1a0843e27d9f157cf45c48c9466c3a1d62d5f`；登记、独立复验及集成仍由 Orchestrator 完成。040 已先经旧 `authorize-effort` 准入，按兼容策略不自动变为新受管 Effort；精确兄弟票拒绝已隔离验证，不能据此声称该生产 Effort 已受同样限制。

2026-10-22 06:39 UTC 冻结控制实现到被忽略的 `.agent-runtime/control-mechanism-20261022/`：含四份源文件、相对固定集成基线 `2642547b39865a73305b2b8273a452dd8b4ee4eb` 的 run.py 补丁及 `manifest.json`。manifest SHA-256 为 `fcca115a7cd19a6403703dd188cd4e5a7d5d12a3bac951f8e10f391ecb7b2c1a`；它是本地审查快照，未代替版本化提交或独立审查。

## 实际保证

CLI 拒绝违规的状态流转和正常退出判定；宿主与 Agent 仍须实际调用。没有宿主强制 hook 的证据，不能宣称能阻止任意模型结束回合，也不能保证服务端不可用期间继续执行。原生定时器负责后续机会，持久记录保留未处理需求。本次不增加另一套 daemon 或第二个调度权威。

2026-10-22 06:42 UTC 补强并冻结 v2 于 `.agent-runtime/control-mechanism-20261022/v2/`，manifest SHA-256 为 `206cd42c64f019e0fa045b0df7a4fef24f26ac0a5a86d33146d3f697105283d3`，替代 v1 作为审查输入。真实运行发现 delivered 释放但交付未登记；新增 `reconcile_missing_delivery` 分支，并在 claim 事务入口拒绝同票重复领取，恢复登记后继续独立复验。真实生产 `plan --finish` 返回 3 和该具体动作；隔离测试验证重启后仍拦截、登记后转入 review_delivery。该分支和硬检查已包含于上述88项结果。

## 2026-10-22 07:15 UTC 对账恢复回合

- Tech Lead 交接已执行；`control sync` 返回 `already-received`，owner/generation 仍为 `codex-01a153ef / 2`。
- 使用真实 `read_thread` envelope 观察上一成功回合 `01a16270-0837-7661-b0f8-524bb5a8d44d`，`control observe` 将失败计数清零并恢复 `healthy`。
- `control plan --native` 仍只返回 `reconcile_missing_delivery`，没有创建新的 040/01 开发 claim。
- 按交接要求检查 `integration --help` 与 `deliver --help`，尝试用既有 claim/token 登记固定提交 `a2b1a0843e27d9f157cf45c48c9466c3a1d62d5f`；CLI 返回 `Claim is inactive, fenced or has a stale token`。当前实现没有已释放 claim 的合法 reconciliation 子命令，未改 SQLite。
- 尝试为固定提交建立独立复验时，生成失败记录 `check-abbcadea9e5645eebce0d73fb9dbe2cd`：创建 `.agent-runtime/snapshots` linked worktree 时 Git 返回 `Operation not permitted`，因此没有产生可执行检查结果。该失败记录保留，暂不重复同因重试。
