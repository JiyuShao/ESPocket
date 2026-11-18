# Orchestrator 回合执行流程

本流程落实 `agent-team-start` 的执行循环；[协调协议](coordinator.md)持有权限、资源与集成契约，[持久控制接口](control.md)持有命令和账本语义。本文件只定义如何把观察结果接成下一次执行，不建立新队列、调度器或 Owner。Tech Lead 使用同一流程检查接续证据，不调用执行写接口。

## Workflow Engine 现场入口

`scripts/agents/workflow_engine.py` 提供 `ingest`、`reconcile`、`admit`、`bind`、`result` 和 `recover`；精确参数由 `--help` 给出。`reconcile --thread-id` 核对原聊天身份，在同一事务内运行 TaskExecution 迭代，并复用既有交付收取、集成、设备和 PR 接续义务；新派工由 TaskExecution 唯一产生，owner 退避与停止门禁先于新准入执行。运行中、失败或等待的执行始终保留跟进动作或具体等待条件。原控制收件仍使用 `run.py control sync`。任务、资源、恢复、PR 和设备权限继续由原权威校验；看板读取同一 journal 的执行记录。

每次恢复先运行 `get_goal` 并核对真实状态，再从实际执行 checkout 调用：

```sh
git -C "$REPO" rev-parse --show-toplevel HEAD
python3 "$REPO/scripts/agents/workflow_engine.py" --root "$REPO" \
  --owner "$OWNER" --generation "$GENERATION" reconcile --thread-id "$THREAD_ID"
```

实际共享 `develop` checkout、完整 commit、加载模块 SHA256 和准入规则 policy 分别取证；当前入口没有 `identity` 子命令。journal 位于共享 checkout 不表示任何 Agent 都可写入；子任务仍按 assigned-worktree 与固定 policy 校验，发现漂移沿既有机制票收敛。模块尚未加载时使用原接口继续已授权的独立工作，保留加载待验，不能把文件存在当接入成功。

原生 Goal 负责活动回合的连续工作；原看板和同一聊天的 15 分钟 heartbeat 负责回合后的恢复。用户暂停、停止和预算上限保留。Goal blocked 不表示交付完成；有新条件可以沿本流程继续，但只有真实 Goal 回执才能证明 active。工具不支持 resume 时记录实际状态与支持的人工入口，不修改应用数据库。Tech Lead 保持 30 分钟只读监督；配置保存、当前回合加载和之后的真实定时唤醒分别取证。

## 1. 收件与恢复现场

读取项目启动配置、原票和现有账本，核对本机 Orchestrator、owner／generation、原生 worker、进程和设备占用。通过既有 `status`、`control sync` 收取交接及 ready 授权；通过真实原生快照核对领取和已结束回合，需要时沿 `control observe` 登记。命令参数从 `python3 scripts/agents/run.py --help`、`control --help` 及子命令帮助发现，不复制旧代次。

新 claim 前按[固定输入准入](assigned-inputs.md)固定 canonical/rules policy 和 assigned manifest，完成同对象校验及原子 planned 登记后再派发。039 只作为历史读取；新机制工作由当前机制票持有。

新 claim 前按[固定输入准入](assigned-inputs.md)固定 canonical/rules policy 和 assigned manifest，完成同对象校验及原子 planned 登记后再派发。039 只作为历史读取；新机制工作由当前机制票持有。

票被内部依赖挡住时，沿原票依赖回溯尚未完成的前置，继续执行其中已授权且就绪的工作。下游领取被拒不等于全图阻塞；不跳过原依赖、不静默扩大范围。缺验收的前置按实际证据收尾，未实施的前置按原票推进。

按[工作区生命周期](workspace-lifecycle.md)只读盘点已登记终态与未登记历史目录；恢复时核对后继引用后，通过同一 Owner 的有界 retry 入口接续此前保留项，不直接删临时目录。

完成条件：已知在途执行、待收交付、可执行前沿与具体未知项。完成同步、输出计划或回执收到之后，进入第 2 步，不直接结束回合。

## 2. 将计划变成动作

运行 `control plan`，按依赖和优先级处理返回动作。先收件、收取已完成交付和解除资源阻塞，再利用剩余容量并行派发独立 ready 票。每个并行子任务使用独立 worktree 和任务包；集成写入只在共享 `develop` checkout 的 `integration-lock` 内串行执行。执行所有权、模型、分支、预算及绑定规则沿协调协议。

| 计划结果 | 本回合实际操作 | 进入下一步的证据 |
|---|---|---|
| `receive_instruction`、`sync_ready_efforts` | `control sync` 后重算；冲突先核对原编号、授权与内容 | 收件／准入记录，或具体冲突 |
| `dispatch` | 核对依赖，准备独立 worktree，以 `admit` 原子领取，派发原生专业 Agent，再以 `bind` 登记真实执行 | 同一 claim 的 planned/ready/running、原生 turn 与 assigned-worktree 证据 |
| `bind_or_reconcile_native`、`refresh_native_evidence` | 查看已存在原生执行，刷新真实快照，按事实绑定或恢复 | 同代次绑定或明确未知；不能凭缺快照重派 |
| `follow_native`、`follow_check`、`follow_operation` | 用原生等待／命令会话跟进已存在执行；超时后刷新结果 | 真实完成、仍在途或具体失败；超时不释放占用 |
| `collect_or_reconcile_native` | 收取固定提交、范围、检查及未满足验收；失败则诊断并安排后继 | 交付登记、修复任务包或具体阻塞 |
| `review_delivery` | 沿 `integration check` 对固定交付运行所需检查 | 新 attempt 与原始日志 |
| `resolve_failed_check` | 读取失败 attempt 和日志；修复真实原因，再对改变后的输入创建新检查 | 新固定输入／环境修复及新 attempt；旧失败保留 |
| `accept_delivery` | 安排独立审查，核对通过的检查，再 `integration accept` | 固定版本审查及接受记录 |
| `integrate_delivery` | 由唯一集成写入线组合已接受交付 | 当前组合的完整 commit、输入与谱系 |
| `check_current_combination` | 对当前完整组合沿 `integration check` 运行统一检查 | 对应当前 commit 的通过 attempt |
| `reconcile_acceptance` | 核对原票剩余验收、实际 PR、CI 与外部等待 | 满足条件的原票更新，或限定范围的等待 |
| `reconcile_terminal_delivery` | 先处理它的 `next_action`，核实结束状态与实际交付链 | 补齐交付、检查、集成或纠正状态的证据 |
| 其他 `reconcile_*` | 核对返回的 claim、原生执行、设备、容量、交付或谱系；沿已有合法恢复入口处理 | 已核实事实和恢复结果，或具体未知及下一步 |
| `repair_stalled_action` | 读取嵌套 `pending_action`，定位为何未执行；修复该执行步骤 | 实际动作／失败原因及后继；不重复只打印计划 |
| `resume_coordinator`、`wait_retry` | 遵守已有恢复代次与退避；本回合已真实恢复时按控制协议续接 | 真实新执行或保留的最早探测时间 |

未识别动作先读本机 CLI、实现或关联协议，不能把“没有对应自动命令”当成已经完成。规划器提供下一步建议，原生工具与既有 CLI 才执行动作。

## 3. 跟进、复验、集成和补位

对运行中的 worker 使用原生完成等待；等待工具返回一次超时后仍由本回合跟进，同时处理其他独立动作。健康长构建不按时长判失败，未知执行不重派。worker 结束先收取，核对固定交付后沿 `integration deliver` 登记，再确认结束和释放；历史先释放的交付沿合法 `reconcile-delivery` 入口恢复。

检查失败立即读取日志，区分实现、准备环境、基线、命令、权限与外部服务问题。仅对有新输入或新恢复证据的重试创建 attempt。不能把旧分支通过、语法检查、测试豁免或无变化重跑当成当前验收。

收取后保存后继所需输入，检查／构建终态保留首次回收结果；实际进程已收敛且后继引用解除时，沿[生命周期恢复入口](workspace-lifecycle.md#只读盘点与恢复入口)有界重试，写入回执。空间观测与预约释放分开，retained／未知项继续占用物理空间，不无限归档缓存。

完成检查、审查、集成或资源释放后立即重算前沿，补派新就绪的后继与其他独立票，不等待下一次 heartbeat。已经派发、某一个 worker 完成或某一个票通过，都只是循环中的一次结果。

## 4. 完成交付，包括 PR

按[分支与集成规则](coordinator.md#分支与集成位置)验证实际 base、完整 head、当前组合、检查与审查。存在可审阅增量时创建或复用 draft PR；齐备后转为可审阅状态。通过既有 [GitHub API 路径](../development/github-api.md)操作，保持用户禁用的 Codex GitHub 连接器禁用。批次交付需要实际 PR URL，用户负责合并；PR 创建、CI 通过、合并和原票验收分别记录。

PR 创建和每次更新后，按 [PR 检查与交付](pr-checks.md)的当前 policy 取证，通过
既有 `control pr-record` 登记并关联固定集成。用户停用云检查时只收取新鲜 PR 身份，
保持 `ci_passed=false`；缺失发布、过期身份、错误 head 和生命周期仍返回后继动作，
历史账户等待不再要求付款或 rerun。普通 CI 模式继续跟进在途检查和失败原日志，
限定修复后更新同 PR 并复验。两种模式都保留本机检查、独立审查、当前组合及适用构建／
设备门槛；新 head 重新核验受影响证据。

即使 `control plan` 没列出发布动作，也必须核对已有完成批次是否仍欠 PR。缺权限、API 失败或合法 base 不明先处理实际原因；不能以“本地提交完成”关闭交付。等待用户合并仅阻塞依赖该合并的范围。

## 5. 处理卡点与权限

每个未完成动作必须有下一次实际工具调用，或具体阻塞：失败动作、原始证据、影响票／资源、解除条件和恢复入口。计划、同步次数、消息收到与相同状态重述不算完成该动作；有新证据的诊断可作为恢复进展，仍需接出下一步。

使用已授权范围内的原生提权／审批路径处理实际 sandbox 限制。自动审批拒绝时保留准确原因；能证明更窄授权或采用安全替代方案的先处理，否则向用户一次说明具体待批准动作及风险，不反复无变化申请。流程存在影响范围、公开契约、安全边界或验收的歧义时，经 Tech Lead 提交用户决定。其余独立离线工作继续。

连续无变化使用已有故障指纹、次数、退避和恢复记录，不建立另一调度器，不因改提示词重置次数。具体权限阻塞和所有可执行事项已经处理后，才允许以有界恢复等待结束；不能用等待掩盖其他可执行动作。

## 6. 回合出口

发布收尾核对本批次临时工作区、后继 pin 和回收结果；无新条件的 retained 项记录下一条件，不重跑清理，也不因清理阻塞无关的健康发布。

先核对未完成交付／PR，再单独运行 `control plan --finish`，同时保留其原始退出码和 JSON。参数沿本机帮助填写。禁止 `|| true`、尾随成功命令或 `exit 0` 把 gate 结果覆盖。

- 返回 3 或 `action_required`：回到第 2 步，执行对应动作。输出“还有六个动作，稍后继续”不满足出口。
- 返回 2：诊断输入、证据、代次或冲突；保留未知现场，继续无关且已授权的工作。
- 返回 0：逐项核实授权前沿与交付义务都已完成，或剩余事项确实处于明确暂停、外部等待、无法安全核实的执行、已记录的恢复冷却。健康 worker／check 在途且可以推进前沿时继续跟进，不将资源占满写成全局阻塞。

宿主真正中断、预算强制终止或服务不可用时，保存已知现场、未完成动作和恢复条件；不能把中断改报完成。自动化保持已选启用状态，下一次唤醒恢复同一循环。heartbeat 是回合后的恢复入口，当前回合可执行的动作即时处理。

原生 Stop hook 是补充边界。配置存在、精确信任、真实调用、要求续接及随后实际动作分别取证；hook、监督和 SOP 均不能承诺宿主离线时继续运行。Tech Lead 监督仍只读执行账本。


### 命名设备工作的接续

在现有控制指令中登记固定 `work_items`，字段与权限沿[协调协议](coordinator.md)。每轮先处理恢复与已完成交付，再分别评估轻量 host、重 host 和共享设备窗口。验收优先，其次诊断与性能；高优先项缺输入时记录其准备动作，其余已满足全部门槛的轻量窗口仍可推进。

`start_device_work` 不是已启动证据：必须接出实际 acquire／managed run，或保留具体等待原因、解除条件和下一次恢复入口。资源暂满时保留原项与现有占用，容量变化后重算；设备 released 仅证明旧预约结束，不证明没有命名待办。已消费项沿原 lease、attempt 和失败冷却接续，禁止自动重放。构建前申报包含 SDK／构建／归档复制的实测额外磁盘峰值，保留拒绝证据，不能将兼容最小预留写成峰值测量。
