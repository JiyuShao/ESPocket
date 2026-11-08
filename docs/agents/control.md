# 持久指令与回合检查

本模块把 [Tech Lead 的指令与回执](tech-lead.md#指令与回执)接入既有 `scripts/agents/run.py` 与 `.agent-runtime/state.sqlite3`。Markdown 原票持有范围与验收，日期 records 持有授权来源；SQLite 保存收件、原生绑定和恢复事实。Orchestrator 保持唯一执行写入者。CLI 不创建聊天、不连接原生宿主、不提供常驻调度器。

## 1. 保存需求，再发送消息

Tech Lead 在 `.scratch/<effort>/records/*.md` 的决定记录中保存一个 `agent-control` JSON fenced block，然后使用已授权消息接口通知既有 Orchestrator。该记录早于发送存在，消息失败后仍能被后续唤醒发现。`python3 scripts/agents/run.py control --help` 及各子命令 `--help` 是参数权威。

JSON 必须包含 `schema_version`（当前 1）、稳定 `id`、`action`（当前 `execute`）、`host_id`（当前 `local`）、已核实的 `target_thread_id`、可追溯 `authorization` 和已有原票的精确 `tickets` 集合。实际示例见[空转修复记录](../../.scratch/039-parallel-delivery/records/2026-10-22-idle-loop-repair.md)。纯讨论不生成实施指令。当前接口只收取实施指令，暂停／恢复继续使用已有 CLI；不伪造它已支持所有控制动作。

同号重发保持同一语义 JSON；改变内容使用新编号并保留旧记录。JSON 外补充日期说明不改变指令身份。该格式记录用户决定，不能代替核对授权来源，也不构成身份认证或签名系统。

## 2. 每次唤醒先收件

Orchestrator 读取 `status` 与原生活动，核对当前 owner、generation、绑定聊天，再运行 `control sync`。它在同一事务中校验编号、接收指令和准入所需 Effort；重复同号同内容返回 `already-received`，同号不同内容拒绝，事务回滚。收件只报告 `received`，不宣称已经派工或实施完成。

`control sync` 自动登记本项目 ready 票所属 Effort，所有 `ready-for-agent` 票都获得执行准入；结构化指令用于额外交接，`claim` 不要求 ready 票逐票列举。指令仍可精确列出需要特殊交接的票，包含非 ready 状态时仍受原票责任和 blocker 约束。有效指令的执行结果由真实领取、交付、检查和原票状态推导，不能用手填 applied 替代证据。

## 3. 领取后核对原生执行

按已有任务包、独立 worktree 和 `feature/` 分支领取成功后，分派原生专业 Agent。使用原生工具读取该 worker，保存如下 JSON evidence envelope 到被忽略的 `.agent-runtime/`：`observed_at` 为本次实际观察的带时区时间；`snapshot` 是解包后的原生 `read_thread` 对象，包含 `thread` 和 `turns`。保存原始快照，不根据预期结果拼造 native 状态。

`control bind --claim ... --native ...` 将活动 claim 与该 worker 绑定，要求同代次、原生 active/inProgress、实际工作目录与领取 worktree 一致、真实分支一致。共享聊天 cwd 的子 Agent 可以用当前原生回合已完成命令的 `commandExecution.cwd` 证明其实际工作目录；任务包里声称的目录不算该证据。worker 已绑定另一个活动 claim 时拒绝；替换未知 worker 前先安全收敛，不因 TTL 过期重派。

证据必须在五分钟内实际观察；旧快照不能证明当前运行。原生工具不可用时保持未知并等待恢复。CLI 校验调用方提供的证据结构、时效和本地事实，不能独立认证宿主响应，不能强制一个绕开工具的 Agent 如实报告。

## 4. 处理动作，检查退出

每次交付、失败、集成或资源释放后运行 `control plan`，给活动 worker 提供新观察快照。返回的 `actions` 是必须处理的执行动作，`waiting` 是具体依赖、暂停或人工条件。已有交付先复验／集成，释放领取后仍有交付时继续处理交付。若领取以 delivered 释放却尚未登记交付，返回 `reconcile_missing_delivery`，先核对既有固定提交并登记；`claim` 也会拒绝该票重新领取，避免重复派工。

正常交付顺序为 `integration deliver` → 确认执行者结束 → `release --result delivered`；已登记 ready 授权或结构化指令的开发／研究票缺少交付记录时，释放入口拒绝 delivered，保留领取。其他结果和既有未迁移票沿原契约处理。

历史上已先行释放的 delivered claim 使用 `integration reconcile-delivery` 恢复，参数从其 `--help` 获取。当前协调者须核对原 token、同代次、完整提交、实际干净 worktree／分支、基线 ancestry、原范围及真实 owner checks；当前原票 SHA-256 和明确恢复原因必须显式传入。存在活动的同票／同目录替代领取时先收敛。入口保持旧 claim 与原票 fingerprint，新增不可变交付及当前票 fingerprint，重复同输入返回既有记录。原票变化需核对范围和验收；登记只保存交付来源，独立复验与原票验收照常执行，不提升为通过。旧代次或非 delivered 释放不由此入口恢复。

`integration check` 的 `--commands` 和 `--environment` 接收 JSON 文件路径。Git 创建 linked worktree 因 sandbox 权限失败时，在原生工具允许且既有授权覆盖的范围内使用受控权限入口处理；保留失败 attempt，恢复后新建 attempt。真实权限拒绝按具体阻塞记录，不重复无变化重试，也不报告为队列暂空。

交付规划区分 `review_delivery`（尚无检查）、`follow_check`（已有检查在运行）、`resolve_failed_check`（最新检查失败）、`accept_delivery`（检查通过，待独立审查）及后续集成。失败动作附 attempt、失败命令与原始日志路径；先处理具体失败原因，有新的修复证据后再创建 attempt，沿原协议限制无变化重试。秒级时间相同的检查按账本事件序号确定先后。原票处于完成状态但已登记交付尚未集成时，返回 `reconcile_terminal_delivery`；状态文字不能替代实际交付链。

组合检查按实际 worktree、完整 commit 或明确 integration ID 关联；后继组合必须通过本身的统一检查。`check_current_combination` 要求检查当前固定输入，`follow_check` 表示已有检查运行中；旧失败保留在历史记录。`reconcile_integration_lineage` 表示同目录新旧组合没有已证明的祖先关系或缺少 Git/commit 证据，先核对旧交付与当前组合谱系，并保留返回的旧失败上下文。原票外部等待只适用于已集成且检查门槛齐备后的验收；其他独立票继续调度。

跨 worktree 接续使用 `integration reconcile-successor`，参数以 `--help` 为准。协调者明确指定 predecessor、current、current 自身 check 和原因，确认 writer 与 descendants 已停止。入口在既有 writer lock 和代次栅栏内要求：新旧不可变成功集成、合法 released/delivered writer 及 release 事件、没有相关活动或未知占用、旧组合与全部旧交付 commit 的真实祖先关系、current 的 exact clean worktree，以及独立接受的 current 输入和 current 自身不可变统一检查／原始日志。普通祖先关系不会自动消除跨目录前沿。

成功写入不可变 `integration-successor` 后，规划器只沿显式边将旧交付映射到 current，保留旧组合和失败诊断。重复后继、环、篡改或事实失效均保留原前沿；其他并行组合、票暂停、依赖和验收继续生效。该入口复用既有组合 check 的 provenance 语义，不补造原生独立执行身份，也不将 source check 当作组合检查。真实登记由唯一协调者执行；测试 fixture 不等于主账本已接续。

设备缺席的严格入口为 `python3 scripts/agents/device.py --root ... --owner ...
--coordinator-generation ... external-wait --device-id ... --token ... --generation ...
--thread-id ... --seconds 600 --probe-python /absolute/path/to/python`。
解释器必须具备 pyserial；导入、端口枚举或进程审计失败均表示未知，不能当作缺席。
严格入口对任何保留 command 拒绝等待：现行 runner 的 `cleanup_ok` 只审计原进程组，
不能证明脱组并 exec 为其他程序的后代已经退出。`ps` 无匹配、环境无 marker、
空 descendants 列表或人工布尔值均不是可信后代闭包，不得沿此入口转报已停止。

入口复用当前 Store、协调者代次、既有指令／原生观察中的聊天绑定和设备锁；实际执行
`serial.tools.list_ports` 被动枚举及完整 `ps` 进程表审计，不打开串口、不发信号。
仅凭同次 IOKit 提供者及无 USB 身份证明的 Apple 蓝牙伪串口／板载调试口可排除，
原始端点和排除依据随凭据保存；同名 USB 或未知端点仍拒绝等待。
已知存活的 manager／进程组、后代、疑似持端口执行者或特异命令匹配均须继续跟进。
其他无归属依据的正常系统／UI 进程不被谎报为历史后代或已停止。

不能重建历史闭包时，独立的显式入口为 `historical-unknown-wait`，保留上述设备、token、
代次、协调聊天、解释器和秒数参数，另必填 `--native`、`--operator-report`、
`--operator-thread-id`、`--reason`。它仅核算无法安全核实的历史执行，必须记录
`reason=historical_execution_unknown`、`execution_closure=unknown`，不证明清理或停止。
必须持有同代次 recovery lease 的保留历史 command／终态 attempt，且 fresh 被动枚举
确定无目标或未知串口，实际进程审计未发现已知存活执行者。任何可见目标、未知枚举／
进程结果、锁冲突或已知存活 manager／组／后代均拒绝；不改变旧 expected image／恢复目标。

Device Operator 报告为 JSON，必填 `schema_version: 1`、`role: device_operator`、
`owner`、`coordinator_generation`、真实 `thread_id`、`observed_at`、`device_id`、
`lease_generation`、`token_sha256`、`binding`、`execution_closure: unknown`、非空 `reason`、
`known_descendants` 和非空 `passive_outputs`。`known_descendants` 每项包含正整数 `pid` 与
`start_stamp`（字符串或 null）；空列表只表示没有已归属的后代，不表示闭包已证。
`passive_outputs` 每项包含原始文件的 `path`、`bytes`、`sha256`，必须仍存在且匹配。
精确绑定从已有 Store 事务调用只读 `historical_observation_input(store, db, device_id)`
取得四项 `device_id`、`lease_generation`、`token_sha256`、`binding`；它读取原始行，
不使用带 `recorded_state`／临时 recovery reason 的 status 投影，也不输出原 token。
`binding` 绑定完整 lease、关联 operation／资源及全部 attempt 行，历史失败保持原样。

`--native` 使用现有 `control.observation` 的原生 envelope 与五分钟时效，最新 turn
必须 completed 且同一 Device Operator thread 为 idle。该 completed turn 内一次真实
completed、exitCode 0 的 commandExecution 输出必须有独立行
`ESPOCKET_DEVICE_UNKNOWN_OBSERVATION_SHA256=<报告原始字节SHA256>`，把实际原生执行与
报告绑定；仅有手填 role／状态或无原生证据均拒绝。报告与 native 文件、被动原始文件
均需校验。报告必须晚于保留 attempt，missing／failed／active／未知原生状态不算无活动。
该机制仍依赖调用方保存真实宿主响应；CLI 无法独立认证 envelope，也不调用新的宿主 API。

不可变记录复用同一 Store：严格入口用 `device-absence-wait`，历史未知用
`device-historical-unknown-wait`，包括原始枚举／进程输出、输入指纹和有界期限。
两者最多 600 秒；历史未知期限还受 native／报告五分钟 freshness 约束。
`control plan` 每次验证文件、完整状态绑定并重新被动检查主机，仅对应设备的
`reconcile_device` 和关联 operation 的 `follow_operation` 转为明确外部等待；
其他 worker、构建、验收、PR 与 CI 动作继续生效，资源占用仍计入预算。

任何端点库存变化（包括新增已证明的虚拟端点）、状态／资源／command／attempt 漂移、
证据损坏或锁冲突都会永久作废旧凭据；移除重连端口不能使旧凭据复活。
历史未知还核对 `plan --native` 与已有 claim／recovery 中可用的更新原生观察；
更新 native 证据或原文件变化均恢复核对动作。离线 CLI 不能自动看见宿主新 turn，
因此调用方须提供最新观察，短期限不能被解释为这期间持续确认宿主无活动。
到期或 native freshness 失效恢复核查，重新等待必须新建不可变凭据，不能延长旧凭据。

未知等待不修改 lease／token、operation／资源、attempt／失败、备份、restore_ok 或候选身份；
不放行烧录、恢复无效镜像、自动重派或 release。剩余全部事项处于明确等待时，
`--finish` 可返回 0／`blocked`，其中历史执行仍为 unknown，不能报告产品完成或物理通过。
原生 Stop hook、实际激活、产品验收和最终合法恢复／释放分别取证。

当前 PR 按[PR 检查协议](pr-checks.md#用户停用云检查)读取项目 policy：用户停用云检查时保留新鲜 PR 身份、发布和本机验收义务，`ci_passed=false`，旧账户 receipt 保留但不再产生付款恢复动作。普通 CI 模式的账户启动阻塞可按 [PR 检查协议](pr-checks.md#账户-ci-启动阻塞)登记不可变外部等待；它只收敛该 PR 的重复诊断，其他离线动作继续执行。

集成 claim 已记录 `integrated` 且其 writer／descendants 经实际进程与锁审计确认停止时，planner 先返回明确的 `release_integration_claim` handoff，使用同一 token 经 `run.py release --result delivered --confirmed-stopped` 释放集成名额，再创建当前组合检查。组合检查的 commands 文件必须先用固定 ESP-IDF SDK Python 运行 `scripts/firmware/prepare_host_dependencies.py`，再运行完整的 `python3 scripts/check.py`；准备步骤和检查必须在同一个 clean snapshot 中执行，不能用主 checkout 的 ignored 依赖或旧绿色 attempt 替代。

独立快照包含版本化文件，ignored 依赖须在该快照准备。按 [Firmware 环境说明](../../firmware/README.md#ci-与独立环境准备)，把需要的依赖准备命令放入同一 `--commands` 文件并保留原必需检查，记录实际准备输出与锁定输入。仅在原 worktree 安装依赖不会物化新快照；准备失败或测试超时按实际原因处理，不免除原门槛。

回合结束前运行 `control plan --finish`：

| 返回码 | 意义与下一步 |
| --- | --- |
| 0 | 当前没有需要继续处理的动作；区分完成、具体阻塞与恢复冷却，保存下一步并保持自动唤醒 |
| 3 | 尚有未收指令、可派任务、未绑定 worker、待跟进、待复验／集成或待核对占用，继续执行 |
| 2 | 输入、证据、代次或指令冲突，保留未知现场，修正具体问题 |

发现未登记的 ready Effort 时返回 `sync_ready_efforts`，运行 `control sync` 后继续；无需先生成结构化指令。暂停票只阻塞自身，其他独立票仍返回 dispatch。程序检查的是已导入的明确需求以及实际占用，不承担产品方案选择。

## 5. 故障后恢复

下次原生唤醒读取本聊天最近回合，保存同一 evidence envelope 后运行 `control observe`，记录最新已结束回合。当前正在执行的新回合与前一失败回合分别处理；重复观察同一 turn 不重复计数，旧回合不能覆盖新恢复状态。一次完整成功回合清除连续失败计数。

进展按实际领取、交付、检查、审查、集成及故障恢复证据判断。原生回合成功但重复同一可执行动作、没有新执行证据时，保留空转故障及可操作修复步骤；活动长检查和具体外部等待分别处理。重复观察同一 turn 不增加计数，跨回合保留已有退避期限。

连续失败先退避 60、120 秒，第三次及后续失败进入 30 分钟冷却，冷却后允许新探测。`plan` 给出 `wait_retry` 或 `resume_coordinator`，不自动释放领取。当前已经由真实新回合恢复时可以继续处理工作，不要求它唤醒自己。原 Orchestrator 沿自己的 active goal 持续执行，十分钟业务 heartbeat 保持关闭；原 Tech Lead 每 30 分钟只读监督，核实需要恢复时才沿原聊天交接。健康活动回合不重复发送继续，外部阻塞无变化不重试，恢复条件变化才接续；goal blocked 不等于完成。`retry_at` 是允许重试的最早时间，不承诺宿主精确在那一秒执行。

## 可保证的范围

上述 CLI 路径提供事务去重、代次栅栏、ready 票自动准入、运行证据校验和退出判定。宿主定时器与 Agent 负责实际调用这些路径；CLI 不能禁止模型结束响应，也不能在宿主退出、断网或服务端不可用时自行执行。强制所有宿主出口都经过检查需要相应宿主 hook／外部监督能力，当前未验证，不报告为已支持。

自动模式完成验收要求真实需求经历：持久记录 → 程序收件 → 领取 → 原生绑定 → 固定交付与复验 → 后继动作或明确等待。隔离测试、CLI 接通、原生唤醒和完整运行分别记录；不能用其中一个代替其他三个。

已释放交付缺少合法恢复入口的实际诊断与回归见[交付恢复诊断](../../.scratch/039-parallel-delivery/records/2026-10-22-delivery-recovery-diagnosis.md)。
