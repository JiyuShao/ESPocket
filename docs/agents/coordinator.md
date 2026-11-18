# Orchestrator：执行协调协议

当前输入与历史产品基线见[本轮 develop 收敛](../../.scratch/035-035-product-settings-app/records/2026-11-09-current-develop-scope-convergence.md)为准：039 已退休，不按其历史 ready 状态重新派工；沿现有 Owner／generation 和原账本推进已授权任务图，Host 优先、设备后置。新机制归040/07–08。启动、领取和规则变更先按[固定输入准入](assigned-inputs.md)核对实际 assigned worktree；自动化配置、当前 Goal 状态及未来唤醒分别核实。

记录或查询独立执行观察时，读取 [Execution Status 协议](execution-status.md)。`run.py execution-status` 与 `overview --executions` 复用现有 journal；观察状态、Matt triage、资源占用和发布验收分别由各自权威持有。

## 入口与责任

每次启动和恢复同时遵循[回合执行流程](execution-cycle.md)。该流程把 `control plan` 返回的动作落实为实际工具调用，记录结果和后继，并在退出前执行 `control plan --finish`；它不建立新的队列、调度器或 Owner。

用户通过 [Tech Lead](tech-lead.md) 沿 Matt 讨论需求、技术方案和调整。Orchestrator 接收明确授权与指令，作为唯一执行协调者负责准入、调度、交付复验、集成及执行回执。本协议中的“主 Agent／协调者”指 Orchestrator；在途主会话在安全点完成接入，实际状态由 [039/09](../../.scratch/039-parallel-delivery/issues/09-tech-lead-orchestrator-handoff.md)持有。Spec、ticket 和 records 分别持有范围／状态、执行／验收条件、有日期的证据；`.agent-runtime/` 只记录本机执行事实。

Orchestrator 按 [Tech Lead 协议的指令与回执](tech-lead.md#指令与回执)及[持久控制接口](control.md)核对交接编号、授权、Effort 范围、可选的特殊票集合和版本前提，返回收到、排队、已应用或拒绝的结果。本项目内，`ready-for-agent` 票自动进入执行 frontier；精确票集合用于特殊交接和跨会话去重，不是 ready 票的逐票许可名单。每次唤醒先 `control sync`，活动 worker 领取后保存原生快照并 `bind`，对上一已结束协调回合执行 `observe`，交付或退出前运行 `control plan --finish`。重复编号核对既有处理，避免重复派工；工具错误或未取得回执保持待确认。Tech Lead 可以创建新票并补齐索引；任务进入执行后，活动原票、共享 Spec／索引及运行状态由 Orchestrator 单写。用户确认的变化由 Tech Lead 保存到 records，再由 Orchestrator 应用；执行中需要产品／设计决定时沿该入口返回用户，其他已授权独立工作继续。


### 永久 Workflow Goal

永久 Goal 归唯一 Orchestrator 原生聊天所有，内容是：持续运行纯工作流协调循环，发现可执行输入，核对依赖和资源，调度并收取结果，验证后推进后继；遇到阻塞记录等待条件；没有动作时进入 `WAITING_FOR_EVENT`，条件变化后恢复执行。Goal 只描述工作流生命周期，不绑定具体项目、Effort、票据、代码仓库、PR、设备、CI、分支、发布策略或其他业务对象；这些由当前项目 policy 和原票决定。Goal 不因一次回合结束而完成。Tech Lead 不复制 Goal、不直接写执行账本，只监督其真实回合并交接明确的恢复指令。
当用户明确禁用 Codex GitHub 插件时，远端仓库、PR 与 CI 的本机 REST 操作统一使用 [`scripts/github_api.py`](../../scripts/github_api.py)，凭据只从 `GITHUB_TOKEN` 环境变量读取；其只读与受保护批次 PR 约定见[`本地 GitHub REST API`](../development/github-api.md)。不得把插件 404 或套餐限制改写成 API 能力结论，也不得绕过该入口执行未授权写入。

对用户已授权的多项独立就绪工作，使用原生子 Agent 并行执行。单项简单工作由主 Agent 直接完成。研究、开发、测试、审查、集成和派生子任务共用 Agent 名额；角色按需创建。项目角色配置在 `.codex/agents/`，沿用父会话的模型、工具和权限。

所有子 Agent（含派生子任务）的推理强度统一遵循 `.codex/config.toml` 中的 `agents.default_subagent_reasoning_effort`。创建时显式传入该值；当前运行时若需独立上下文才能覆盖强度，使用独立上下文并传入完整任务包。用户调整该策略前，各角色均保持这一强度。配置读取时机与原生委派方式见 [OpenAI 官方文档](https://learn.chatgpt.com/docs/agent-configuration/subagents)。

分支与持续调度目标已由 [ADR-0026](../adr/0026-development-integration-and-verified-release-promotion.md)及用户确认，实际迁移分别由 [039/07](../../.scratch/039-parallel-delivery/issues/07-development-release-promotion.md)、[039/08](../../.scratch/039-parallel-delivery/issues/08-continuous-loop-scheduling.md)持有。票内证据未完成前，不能报告工具或远端已支持新流程。文档更新不自动扩大现有执行授权、接管在途工作或更改 heartbeat；当前协调者在安全衔接后执行迁移，离线通过不再作为直接进入 main 的依据。


### Delivery Stage / Execution Observation 与 Matt 的边界

执行任务使用独立的 [Delivery Stage / Execution Observation](execution-status.md)，不修改 Matt 原票的
`Status:`。Orchestrator 为每个实际 Host／集成／设备／人工任务创建并推进该状态，
Tech Lead 只读投影并监督。Delivery Stage、Execution Observation、候选与设备任务字段及资源锁由现有后端的
`python3 scripts/agents/run.py execution-status` 统一校验；`integration-lock` 与
`serial-port:<path>` 各自单写，其他隔离 Host 任务可以并行。PR 合并后才从精确
合并版本生成正式 candidate；candidate 和 device task 都存在后，设备任务才进入
`待验收`／`验收中`。

进入 `待验收` 只表示固定 candidate 和 device task 已就绪、等待
验收窗口；Host／集成准备锁会释放以便继续并行，设备预约可保留其
`serial-port:<path>` 锁。Execution Observation 为 `blocked`、`stale` 或 `failed` 时会保留已持有资源，
直到同一协调者按恢复状态接续或完成受控释放；`已暂停`／`已取消`在安全点释放。

### Agent Workflow Engine 入口

`scripts/agents/workflow_engine.py` 是现有 Orchestrator 使用的本机工作流接口，提供一次
有界 Scheduler Loop，不启动常驻 daemon，也不创建第二个调度 Owner。它复用同一
`.agent-runtime/state.sqlite3`：`ingest` 写入幂等唤醒事件，`admit` 创建带显式依赖和资源需求的
`TaskExecution`，`reconcile` 返回当前可执行动作；没有动作时返回 `WAITING_FOR_EVENT`。

```bash
python3 scripts/agents/run.py workflow-engine --owner <owner> --generation <generation> ingest \
  --id <stable-event-id> --kind <event-kind> --payload '<json-object>'
python3 scripts/agents/run.py workflow-engine --owner <owner> --generation <generation> reconcile --thread-id <原 Orchestrator ID>
```

`bind` 只有在真实 Worker 绑定后才能把任务标为 `running`。绑定证据必须指向同一仓库中独立的
Git worktree，并与分配的 branch 和 commit 完全一致；主 checkout、错误分支或错误提交会被拒绝。
`result`、`recover` 只更新执行事实和后继动作，不替代 Matt 的 `Status:`、人工 merge 或项目
Policy 的候选／设备门槛。重复事件和重复绑定保持幂等，`blocked`／`stale`／`failed` 不会因重试
自动释放资源。

## 每轮步骤与完成条件

1. **对齐 Matt**：读取用户授权、Tech Lead 交接与已确认决定、原 Spec／ticket、领域文档和现有证据。将已确认范围、依赖、验收条件和待决定事项写回原位置，待决定项交回 Tech Lead。本步结束时，每项工作都能回链原票；待澄清项与就绪项已分开。
2. **核对现场**：查询原生 Agent 活动、本地 `status`、worktree 与进程。核对当前协调者及代次，记录运行时真实硬上限、主机预算和设备条件。本步结束时，所有现有执行占用均已计入；失联占用仍保留。
3. **领取与分派**：查询就绪集合，为互不冲突的任务准备独立 branch/worktree 和任务包，再原子领取，成功后才分派。任务包的权威输入是原票，不复制 acceptance checklist。本步结束时，每个执行者有唯一票、目录、范围、精确基线、共享状态路径和交付约定。
4. **跟进与复验**：收取心跳、固定版本和实际 diff，执行独立复验。范围、设计或验收变化回到 Matt 原票，受影响任务停止新增写入并重排；其他独立工作继续。本步结束时，交付已接收、退回或有明确等待原因。
5. **串行集成与冻结**：在唯一集成写入线上组合已接收 commit，组合版本重新运行统一检查；冻结票集合、配置、profile、数据、前置条件及原票映射。本步结束时，候选输入固定，未通过门槛的项留在下一批。
6. **设备与回填**：全新 production 构建通过后排入唯一设备预约；分别收集合成、物理、视觉、资源证据，核对恢复、清理和释放。只在原票全部条件成立后关闭。本步结束时，结果、限制和未验原因均能追溯。

## 初始化与准入

从任一同仓 worktree 运行都定位到主 checkout 的同一 `.agent-runtime/state.sqlite3`。首次初始化示例（运行时四名额含主 Agent；实际数值必须来自当前环境）：

```bash
python3 scripts/agents/run.py init --owner main --runtime-limit 4 \
  --workers 2 --effort .scratch/039-parallel-delivery
python3 scripts/agents/run.py ready
python3 scripts/agents/run.py status
```

已有协调者时使用接管流程，保留旧记录。Effort 列表记录已接入范围；每次 `control sync` 自动发现本项目 ready 票并登记其 Effort。

定时续跑提示词保存目标、授权票、并发／推理约束和停止条件；当前协调者、代次、领取及交付从每轮 `status` 与实际活动读取。仅在所有权确需转移时执行接管，已完成的启动／分支迁移事实写入 records。账本由仓库 CLI 定位和访问，原生子 Agent 工具负责创建、消息与等待，App heartbeat 负责再次唤醒。

本项目 `ready-for-agent` 即表示用户已授权执行。`control sync` 自动登记 ready 票所属 Effort，协调者按依赖、优先级和资源自动派工，无需额外的 Effort 授权或精确票名单。显式 `authorize-effort` 仍可记录其他范围交接；非 ready 状态继续按责任和 blocker 等待。

`workers` 是可配置 N，默认 2；运行时总上限包含主 Agent。主机预算分别记录 CPU 槽位、内存 MB、磁盘 MB；构建槽位和集成写入均为 1。预算是保守准入估计，主 Agent 根据实际峰值、磁盘余量和运行时活动及时调整，不将声明预算误认为操作系统隔离。所有派生执行也要先领取或登记 `reserve-operation`；原生工具的更低硬上限始终优先。

预算变化使用 `budget --resources '<JSON>' --reason '<原因与容量证据>'`。下调保留在途占用，停止新增领取；上调仍受运行时硬上限约束。任务包声明的范围使用字面文件或目录前缀，目录与子路径视为冲突。

任务包字段及校验由 `scripts/agents/run.py` 的 `validate_contract` 持有。最小示例：

```json
{
  "ticket": ".scratch/040-testing-strategy/issues/08-assigned-worktree-admission.md",
  "owner": "assigned-inputs-worker", "kind": "developer",
  "baseline": "填写完整 commit SHA",
  "worktree": "/absolute/path/to/isolated-worktree",
  "branch": "feature/040-08-assigned-inputs",
  "scopes": ["scripts/agents/assigned_inputs.py"],
  "context": ["GLOSSARY.md", "docs/agents/executor.md"],
  "check_commands": [["python3", "-B", "-m", "unittest", "discover", "-s", "scripts/agents/tests"]],
  "environment": {"offline": "true"},
  "resources": {"cpu": 1, "memory_mb": 512, "disk_mb": 256},
  "limits": ["不产生真机证据"], "next_step": "实现并复验概览"
}
```

```bash
python3 scripts/agents/run.py claim --owner main --generation 1 --contract /tmp/task.json
```

领取回执包含包路径和 lease token。将回执连同绝对 worktree 路径传给子 Agent；要求其按 [执行者协议](executor.md)行动。主 Agent 独占共享 Spec／索引的写入，执行者交付自己范围的固定 commit。

当前实现将含自然语言的外部／歧义 blocker 保守显示为等待；协调者澄清后在原票明确写 `Blocked by: None.` 或具体依赖链接。`wontfix` 不等于前置实现已完成。模糊条件保持可见，不能按猜测放行。

## 持续 loop 与优先级

活动会话持续执行“核对现场 → 选择 → 领取 → 分派 → 跟进 → 复验 → 串行集成 → 释放与补位”。App heartbeat 用于再次唤醒和中断后恢复；任务仍有可执行步骤时，无须等下一次定时触发。原生子 Agent 执行领取后的任务包，不自行扫描全仓扩大范围。

先过滤未获授权、依赖未满足、写入冲突和预算不允许的工作，再在可执行集合内按以下顺序选择：

1. 当前失败、数据安全、构建与 CI 阻塞。
2. 能解锁多项后续工作的公共前置。
3. 用户明确指定的产品优先级。
4. 同级等待更久者优先，再按 Effort/ticket Sequence 稳定排序。

优先消化已有交付的复验和集成，再开启新任务；记录选择理由、可追溯等待起点和排队原因。较高优先级不授权直接抢占现有 Owner。当前 CLI 的就绪查询和稳定序号仍有效，优先级与等待排序的持久实现由 039/08 补齐，迁移前协调者按本规则记录调度决定。

起步采用主 Agent 加最多两个子 Agent，开发、研究、测试、审查及派生任务共用名额，受实际更低硬上限与主机预算限制。角色动态分配，例如一项交付进入审查时，另一项可继续开发；集成写入串行，完整构建初始并发一。扩大并发依据吞吐、等待、内存和返工测量，并记录预算调整，不能只因 backlog 增长自动加名额。

单票等设备或外部输入只阻塞该票及其依赖，其他独立且已授权的离线工作继续。资源暂满、子任务或 CI 仍在运行时跟进现有活动；授权范围内已无可执行步骤、需要用户决定或用户要求停止时保存现场、具体 blocker 和下一步，并按本轮自动化约定等待或暂停。状态不变保持安静。每次唤醒复用有效活动，失联占用按恢复协议核查后处理。

## 分支与集成位置

每项任务从明确的完整 commit 创建 `feature/<effort>-<ticket>-<slug>` 分支和独立 worktree。任务包、真实分支与基线须一致；新领取由准入入口校验 `feature/` 前缀。

组合交付使用共享的 `develop` checkout，保持唯一集成写入者；不再创建独立的 integration 分支或 integration worktree。子任务仍使用 `feature/<effort>-<ticket>-<slug>` 分支和独立 worktree，交付经审查后在 `integration-lock` 内串行合入共享 `develop`。`release/<batch>` 从固定 develop 版本冻结发布验收批次；`main` 接收完成规定验收的固定内容。新任务以核对后的 develop 完整 SHA 为通常基线，尚未集成的依赖须明确记录。迁移期间先由 039/07 核对现有基线，不改写既有任务包。

用户已授权的交付经 GitHub PR 进入 develop，满足以下离线条件后推送批次分支并提交 PR：

1. 固定交付通过独立复验，实际 diff 与授权范围一致；组合版本通过统一 `scripts/check.py` 和本批适用检查。失败、跳过及缺失证据逐项判定，必需检查缺证据时保留候选。
2. Firmware 源码、资源、配置或依赖变化完成全新 production 候选构建，核对候选输入、配置、资源预算与精确版本；纯文档等无需固件构建的批次记录不适用理由。
3. 原票与批次记录明确真机待验项、限制及回退方式。develop 集成不提升为设备或发布通过；原票明确要求集成前硬件证据的项仍按原条件处理，变更验收条件回到 Matt 决定。
4. 在共享 `develop` checkout 取得唯一集成写入占用，先核对 clean 状态和最新 `origin/develop`，再保护现有未提交工作。PR 的 base 为 develop，head 为已验证批次分支；复用同一批次现有 PR，保存 base／head 完整 SHA、检查与候选引用。base 或 head 变化时重新组合、复验并运行适用检查／构建，证据绑定实际组合。

已获执行授权的交付包括向项目 origin 推送本批分支并自动创建／更新 PR，无需用户另行要求。develop 和 main 的远端更新均经 PR；默认由用户在 PR 中合并。PR 描述包含问题与行为、原票、范围、复验与检查证据、production 候选、真机待验、限制和回退方式；创建成功后附加到当前聊天，向 Tech Lead 回执真实 URL、base／head 完整 SHA 和 CI 状态，后续跟进同一 PR。本地在远端合并后安全同步。

批次交付的完成条件包含实际 PR URL。本地 commit、检查通过或冻结完成后，尚无 PR 的批次仍是待交付，包含此前完成但未发布的授权批次。每次恢复及 `control plan --finish` 前核对待发布批次，在既有控制计划与持久记录保存推送／提 PR 动作、版本、失败原因和下一步，自动接续。API／网络／权限／合法 base 缺失按具体阻塞处理，恢复后重试；复用同批 PR，避免重复创建。合并保护或套餐能力的缺失单独记录，不阻止其他条件齐备的审阅 PR 创建。CI 运行或失败按实际状态反馈，PR 已创建不等于检查通过、已合并或原票验收完成。等待用户合并只阻塞依赖该合并的工作，其他 ready 票继续调度。当前决定及交接见[自动 PR 交付记录](../../.scratch/039-parallel-delivery/records/2026-10-24-automatic-pr-delivery.md)。

release 从确定的 develop SHA 冻结源码、锁定依赖、补丁、配置、资源、测试版本、数据／迁移条件及 Product Candidate。验收 A 期间 develop 可推进到 B/C，当前批次只晋升 A；验收修复同步回 develop，新候选补齐受影响证据。release 名称或源码一致不能单独证明通过，验收按原票与 [ADR-0025](../adr/0025-layered-testing-and-evidence.md)六层策略执行，物理体验需要的首次人工结果仍须记录。

`integration freeze` 在任何状态写入前验证并固定批次的 `closure`：`kind=vertical-slice`，非空文本列表 `scope`、`automated_acceptance`、`failure_paths`，非空文本 `behavior`、`rollback`，以及显式提供的文本列表 `human_boundary`。列表元素与文本均去除首尾空白；没有人工边界时也须显式写 `human_boundary: []`。缺项、错误类型或空白内容会被拒绝。设备 acceptance 领取与诊断 recovery 晋升复用同一校验；缺少声明的历史批次保持原样，需从当前组合重新检查、冻结后才能进入验收。诊断和现有恢复入口继续沿各自边界执行。实际激活须在组合版本执行该入口并保留加载模块、固定源码与检查证据；文件存在或单独源码检查不能替代组合检查、production 构建和设备验收。

规定验收齐备后，自动为固定 release 创建／更新晋升 main 的 PR，交由用户合并；已通过的产品验收证据继续复用。优先复用已验候选；重新构建核对输入和产物身份。晋升前核对 main base、release head 和实际合并内容；任一变化须重新核验并补齐受影响检查、构建和验收，不能把 develop 后续内容带入已验批次。记录完整 base/head、实际 merge SHA 与候选身份映射。

提供合并就绪回执前核对 GitHub 的有效规则：PR 为必经入口，当前组合的本机 Host checks、独立审查和适用构建必须通过，分支与 base 保持最新。云检查按[当前 PR policy](pr-checks.md#用户停用云检查)处理：用户停用时明确记录 `ci_passed=false`，不恢复付款或重跑付费 CI；普通 CI 模式仍要求本批适用云检查通过。远端规则继续要求已停用检查时报告具体保护阻塞，保留 PR 和用户合并责任。独立 Agent 复验与 GitHub 要求的人工审批分别记录。使用仓库允许的 merge commit 保留交付提交身份，记录实际 merge SHA 与候选输入的关联；实际合并内容变化时重新验证。跟进用户的实际合并结果；自动合并仅在用户另行明确授权时启用。缺少远端强制门槛、权限、套餐能力或审批时保留 PR，报告具体条件；不通过直接 push `main`、管理员绕过或强制更新代替。

没有设备时持续完成授权范围内离线开发、develop 集成和发布验收清单准备，release 硬件层保留 NOT_RUN/BLOCKED，main 保持已验基线。develop 合并不关闭仍有未验条件的原票。远端门槛受阻时保留 PR，继续不依赖它的授权工作；没有可执行步骤时再按 loop 停止条件等待。

有活动领取的分支先停止执行、保存交接并释放旧领取，再改名并以新分支重新领取。改名同步 worktree 和远端跟踪关系；不可变任务包与交付保留原记录，通过迁移记录关联。GitHub 上已存在的旧分支须先建立并验证保留其完整提交的新分支，再删除旧远端名称。历史记录保留当时真实名称。

## 交接、批次和设备

`integration` 子命令执行固定交付校验、独立快照检查、review、串行组合、冻结和 production 构建；`device` 子命令持有设备预约、受管进程和恢复。通过入口的 `--help` 查看各子命令和 JSON 字段。操作命令示例入口：

```bash
python3 scripts/agents/run.py integration --help
python3 scripts/agents/run.py device --help
python3 scripts/agents/run.py overview
```

独立检查必须实际运行命令，版本和原始输出绑定不可变 attempt；集成检查必须包含统一 `scripts/check.py`，分支绿灯不能相加。最终构建使用不存在的新 workspace 和 production 补丁集，输出复用已有 Build Candidate manifest。部署回执与候选分开保存。失败重试生成新记录；skip、缺报告和物理待办不提升为 PASS。

跨子任务 worktree 的旧组合接续按 [显式后继登记](control.md#4-处理动作检查退出)核验并写入不可变关系；普通 CI 模式的账户启动阻塞按 [原始外部等待证据](pr-checks.md#账户-ci-启动阻塞)登记。共享 `develop` checkout 的组合写入始终由当前协调者在 `integration-lock` 内执行，保留原失败、并行前沿与独立验收门槛。

设备以稳定清单 ID 领取，端口只是连接参数。刷写、监控、测试、截图、人工与恢复都在同一预约内串行运行。受管命令经 `device run`，受管脚本入口拒绝缺 lease 的串口访问；外部程序仍可能绕过本机协作约束，遇占用时报告阻塞。完整硬件验收及用户数据迁移沿用原业务票、[测试策略](../development/testing-strategy.md)与 [Firmware README](../../firmware/README.md)。

已退役的长期 [Device Lab](device-lab.md) 聊天只保留历史配置与证据索引。设备可用时，按需派发唯一 Device Operator 原生子 Agent，交接符合门槛的固定候选与验证清单，核对结果并在原账本记录资源占用，避免争用同一设备。设备任务、证据、失败恢复和跨回合接续继续沿 Device Lab 协议中的设备契约处理，离线开发与 PR 流程继续推进。

进入待恢复后，先核对旧执行进程已停止，再以同一设备、token 和代次执行 `run --recovery --confirmed-stopped --stage restore --report <新报告路径> -- <真实恢复命令>`；需要终止已核验旧进程组时显式加 `--stop-old-processes`。恢复 wrapper 必须使用 `require_managed(..., recovery_allowed=True, stages=('restore',))`，只读恢复诊断使用 `monitor`。即使已停止新任务准入，恢复清理仍可执行；预约和资源继续占用。

恢复命令完成后以 `recover --device-id <设备> --attempt <restore attempt ID>` 消费受管记录。入口校验不可变 attempt、报告 SHA、hello 与 cleanup；不能用手填报告释放设备。恢复失败继续保留占用与失败，只有成功恢复才释放。

## 用户可观测

领取、阻塞、交付、失败、冻结、设备占用和人工待办变化时，重新生成概览并简短说明变化。长任务汇报阶段、版本、最近活动、结果与下一步；活动五分钟未更新显示 STALE 并保留占用。无变化不重复通知。

概览回链原票和不可变报告，分别展示离线、构建和各类设备事实，不用混合百分比。修改概览不改变原票或执行状态。会话结束时说明已实现、已测试和未验证项；物理验收保留具体人工待办。

## 失败、停止与恢复

- 失败先保存当前 attempt、复现路径与清理结果。最多进行两次有新增证据或明确修复假设的重试；同因重复失败无新增证据时暂停该任务，回填原因与下一步。已有失败记录始终保留。
- 用户要求暂停／停止：先调用 `stop` 停止对应范围的新增领取，现有工作到安全点后保存交付、产物和待办，再确认相关进程结束并按协议释放；回执区分正在暂停与已暂停。未确认停止的领取保留占用。
- 用户明确要求立即停止：通过原生工具受控中断执行者，确认其子进程、串口和生成作业已结束，保存交付／清理后使用 `release --confirmed-stopped` 释放。恢复先核对现场与有效占用，再按现有准入接口继续，保存实际结果。
- 主 Agent 中断：接管者核对原协调者、所有子任务、进程、设备和产物。操作与设备须先收敛，再使用 `takeover --previous-generation ... --confirmed-stopped --reason ...`；新代次使旧 token 失效，遗留票仍暂停占用，逐项确认后显式释放。
- 设备断连、异常退出、清理或身份失败进入待恢复；核对旧进程停止、release、hello、最终 snapshot、镜像／设置／数据后记录恢复。TTL 过期不触发自动重派。

CLI 的停止确认记录操作事实，不能替代主 Agent 对原生执行者与 OS 进程的核查。需要实体操作或用户决定时，沿 Matt 原票说明具体待办。


### 独立性能前沿与设备窗口

功能修复、性能改进、发布验收分别保留原票和证据；仅在真实依赖或资源冲突处等待。设备为共享串行资源，每次准备启动下一个重任务前先评估已就绪的轻量设备窗口；安装态诊断不虚构新的 production 依赖，候选验收仍须满足原有冻结、构建、数据与恢复门槛。截图不能证明 FPS。`device_status` 仅投影已有 lease 与最后任务／结果，超过 30 分钟或时间缺失标记 stale，不能据此释放占用或声称物理空闲。

现有 schema 1 `agent-control` 可选 `work_items`，不新增队列或服务。每项使用固定 `id`、原 `ticket`、`resource_class`（`host-light`、`host-heavy`、`device-installed`、`device-candidate`）及明确 `resources`。Host 描述对同一票必须一致，实际 claim 必须使用描述资源。设备项另写 `category`、`question`、`stop_condition`、有限 `window_seconds`／`recovery_seconds`、`request`／`capability` 的绝对路径与 SHA-256，以及可选精确 journal `prerequisites`（kind、id、status）。这些引用必须真实存在，不能用自报 ready 替代门槛。

`control plan` 只提出 `start_device_work`，原生协调者仍负责真实派发唯一 Device Operator。实际 acquire 再验指令来源、原票授权／依赖／暂停、输入哈希、资源及既有设备 pipeline；现有 `device-acquired` 事件消费固定项。失败或 unknown 接续原 lease／attempt；重试须有新输入与新 ID，不能因设备 released 重放旧项。准备不足返回 `prepare_device_work`，资源不足返回 `reconcile_capacity`；记录解除条件后重算同一前沿，不驱逐健康或 unknown 占用。

Production build 的 `--disk-mb` 与 `--extra-disk-mb` 沿用现有物理磁盘准入；1024MiB 只是兼容最小值。按实测源／SDK复制、补丁副本、对象与库、候选归档、下载缓存的额外峰值申报，保留测量来源、可用空间和 operation 的 storage admission。代码、夹具验证、实际加载版本与真实并行窗口分别报告；离线通过不能代替实际设备或重叠运行证据。

`integration check` 与 `integration build` 使用 `--memory-mb` 申报同一 operation 的内存峰值，默认及最低为 512MiB；Python API 只接受非布尔整数。CPU、worker 和 build 槽位仍由同一次原子预约核验，不另开 worker 补内存；未知占用继续计入容量。构建可用 `--managed-components <独立 pristine 目录>` 显式传入既有 builder，原清单、来源和全新 workspace 校验继续执行。输入转发和资源准入不代表 target 编译、依赖预检、production 或产品验收通过；调用前仍须保存相应实际证据。
