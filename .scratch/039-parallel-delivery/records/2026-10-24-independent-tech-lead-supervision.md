# 2026-10-24 Tech Lead 独立监督授权与接通

## 用户决定与职责

用户在讨论「Orchestrator 自己的 loop 无法独立监督自身失效」后，明确授权：**「可以的 Tech Lead 关注机制上的问题，帮我搞一下吧」**。本记录对应[039/12](../issues/12-independent-tech-lead-supervision.md)，实施交接编号 `team-independent-supervision-20261024-01`。

继续使用本机 Tech Lead 聊天 `01a15926-ac26-7ae3-b4d3-430833763aa8` 与 Orchestrator `01a153ef-5bce-7053-bb82-44315bc10c87`。已归档 Device Lab 保留历史；设备执行由 Orchestrator 按需安排原生 Device Operator。当前 owner/generation 必须从原账本核对，记录中的旧值不能授权接管。

Orchestrator 的原生 heartbeat 保持每十分钟执行接续，显示名称为 **Orchestrator**；另设显示名称为 **Tech Lead** 的原生监督 heartbeat，目标为当前 Tech Lead 聊天。用户随后明确要求 Tech Lead 使用 `start-agent-team` 启动且每三十分钟监督一次，实际配置以该决定为准。监督器与执行器使用独立宿主触发，仍共享本机、应用及服务可用性，不声称能抵抗共同宿主故障。

Tech Lead 负责机制观察、恢复指令、回执和进展核对。用户随后明确扩展授权：「如果机制有问题，Tech Lead 有权直接修复机制，包括 start-agent-team」。Tech Lead 可在声明的独立范围内直接修复监督、恢复、交接、协议与通用技能并验证，修改前核对其他 worker 的写入责任；当前 039/12 已分配的项目控制代码与协议仍由原专业执行线交付。Orchestrator 保留业务派工、活动原票／Spec／执行账本、集成及设备资源的唯一写入责任。实质目标、安全边界和验收取舍继续提交用户决定。

## 每次监督运行

1. 核对当前项目与绑定，读取 Orchestrator 最近真实原生状态、有效任务、最新失败和下一步；活动回合优先使用紧凑 wait 快照，必要时再读最近回合。先观察真实执行，避免向健康长任务反复发消息。
2. 判定是否有明确异常：有可执行动作却结束、失败无后继、worker 完成未收件、或占用结果未知。活动构建／测试、暂停、预算限制及具体外部等待分别处理；单纯没有新聊天回复不算失效。
3. 已授权范围内可修复的异常，给原 Orchestrator 发送包含原票、失败证据和具体下一动作的恢复指令。按故障指纹复用编号，区分已发送、已接收、已执行和实际恢复，未收回执不得宣称完成。机制缺陷沿 039/12／原票修复，不让用户再次派工。
4. 同一故障首次发送后至少十分钟再核查重发；第二次至少二十分钟，第三次至少三十分钟。已有接收并正常推进时只跟进；连续三次无法接收或恢复时通知具体原因与所需动作，继续有界监督。新进展、旧回执和已耗预算都保留。
5. 未知进程或设备占用继续保留。监督循环不抢占 owner、不直接修改 SQLite、不重派未知 worker、不刷写设备；无法恢复原执行时先要求协调侧完成安全收敛及代次隔离。需要改变目标、范围或安全边界时交给用户。
6. 有意义变化才追加证据及通知：机制恢复、明确失败、完成或需要用户决定。健康且无变化时安静结束，保持监督启用；禁止发送相互唤醒的空消息。

## 接通和验收边界

本记录初建时监督 heartbeat 尚未创建。实际 ID、配置回读、原生触发、新回合与恢复证据随后追加。工具返回创建成功及配置 ACTIVE 仅证明启用；当前回合中的人工调用不算回合结束后自动监督。真实生产任务不用于破坏性故障注入，隔离 fixture 与真实运行证据分别记录。

Tech Lead 已通过原生 `automation_update` 成功创建监督 heartbeat，实际 ID `tech-lead`、目标为当前 Tech Lead 聊天、状态 `ACTIVE`；按用户后续决定更新为每三十分钟，提示词以「使用 start-agent-team，以 Tech Lead 身份启动或恢复当前 ESPocket 项目」开头。原执行 heartbeat 内部 ID `espocket-loop` 保留，显示名称已通过同一原生接口改为 **Orchestrator**，目标及每十分钟周期保持。内部 ID 用于历史关联，日常以 Agent 名称识别自动化。

初次 Markdown 检查报告 039 Spec 尚未索引新增 12 号票；已交由单写该 Spec 的 Orchestrator 补齐并复验。这是文档接入待办，不将其报告为检查通过。首次真实三十分钟定时监督仍待下一回合验证。

故障检测和恢复计划通过程序验证，实际原生工具调用仍依赖各自 Agent。未验证的宿主强制 hook 不报告为已支持；两个 loop 都不是宿主退出或离线时仍能运行的外部服务。

## 已接收与通用技能修正

Orchestrator 已明确回执接收 `team-independent-supervision-20261024-01`，补入 039 Spec 索引，并按现有预算领取独立 worktree claim `claim-d752321473a14e2aa340752cdfd77eac`；交付范围是只读监督投影、故障指纹／去重／退避、隔离回归和项目协议，收件不等于已交付。Tech Lead 负责安装位置的通用 `start-agent-team` 技能及自身 heartbeat，双方避免并发改写。

经用户明确授权，Tech Lead 已修正安装技能的两个文件：

- `/Users/jiyu/.agents/skills/start-agent-team/SKILL.md`：SHA256 `71bd6f52e19b6ba5ec2207a9f00e3e7932e16586796c1e4004268df6e74a5c6c`。
- `/Users/jiyu/.agents/skills/start-agent-team/references/coordination.md`：SHA256 `76a85e1dee0d51ed491a32834476187903572f13d8fe92b24e4f7bc21fa02487`。

通用技能增加条件化的独立 Tech Lead 监督分支、明确授权后的机制修复权、真实状态／长任务／未知占用的区别、稳定恢复交接和分层验收，不包含 ESPocket 聊天 ID 或固定周期。修改前后与摘要 manifest 保存在 `/private/tmp/espocket-supervision-skill-kpsz9y0w/`，写入前核对原文件 hash，保留原文件备份。首次系统 Python 执行技能 validator 因缺少 PyYAML 退出，不能记为校验通过；随后使用已有 ESP-IDF Python 环境重验。

实际 `/Users/jiyu/.espressif/tools/python/v6.0.1/venv/bin/python /Users/jiyu/.codex/skills/.system/skill-creator/scripts/quick_validate.py /Users/jiyu/.agents/skills/start-agent-team` 退出 0，输出 `Skill is valid!`；它验证技能结构，不证明定时监督行为。Spec 补齐后的 Markdown 检查实际通过 591 个文件；后续记录变更仍需按根协议检查。

周期建议先维持 Orchestrator 十分钟、Tech Lead 三十分钟作为兜底，活动回合内收到交付或发现故障立即处理；依据实际恢复延迟、无进展次数和调用成本调整，不凭长任务跨越周期判定失效。周期本身不构成响应时限保证。

## 当前回合的首次机制核查

Tech Lead 已保存真实 Orchestrator 原生快照 `.agent-runtime/supervision/20261024-initial-manual-observation.json`（观察时间 `2026-10-24T15:27:34Z`）；其状态 active，确有构建、PR 描述核查及监督 worker 工作，未因没有新回复判定失效。本次是用户触发回合中的观察，不算下一自动回合验收。

随后核对 039/12 worker 原生输出发现：任务基线缺 `integration.reconcile_delivery`，补齐时从主 checkout 复制部分原 scope 外文件，基线检查为 131 项、15 skips，独立目录 Markdown 因缺 managed 依赖失败。已用稳定故障编号 `supervision-worker-baseline-20261024-01` 向同一 Orchestrator 交接，要求固定并区分依赖基线与新增监督 delta、核对写入范围、准备独立检查环境并保留失败。消息发送成功，接收及纠正结果待回执，不将这组基线检查记为新监督功能通过。

worker 的真实原生快照另保存在 `.agent-runtime/supervision/20261024-worker-baseline-observation.json`；不修改其执行状态、不暂停生产构建、不直接重派或替代它的文件写入责任。

## 首次真实 after-turn 监督：2026-10-24 UTC

本机原生 heartbeat `tech-lead` 于 `2026-10-24T15:52:45.760Z` 触发当前回合 `01a16e9d-4fc1-7d41-a116-4192d789fc7e`。真实 `read_thread` 显示上一 Tech Lead 回合 `01a16e7a-baa2-7470-a4a8-d2ca0a60e8d5` 已于 `15:35:53Z` 完成，当前回合于 `15:52:45Z` 开始，首条输入为该 heartbeat；此次核查由定时器触发，没有新增人工恢复提示。原生输入、前后回合、Orchestrator 与 worker 快照保存于 `.agent-runtime/supervision/20261024-first-after-turn-native.json`，观察时间 `16:01:06Z`。这验证真实跨回合唤醒及独立核查，不代表 039/12 代码或修复验收完成。

监督发现稳定故障 `premature-finish-action-required-20261024-01`：Orchestrator 的两个真实已完成回合 `01a16e9b-05bf-7433-ac8b-a76eb577304e`、`01a16ea4-2d99-7243-ad55-c794378626b3` 均在 `control plan --finish` 返回 exit 3、`can_finish=false` 后结束。仍有监督 worker 绑定、失败检查修复及交付审查等具体动作；前一个回合的 observe 复用了 `15:46:08.172Z` 快照，不能作为本轮新鲜执行事实。该判定依据真实退出检查和工具动作，不依据聊天静默或长构建耗时。

worker 原生回合 `01a16e84-376b-7581-9967-e3493c1c3b2e` 已完成并提供 `b54fb74c854007ddf4dbebb6961899323c71dbab`，提交实际仅新增监督原语和六项测试。只读代码核查确认退避写为 60／120／1800 秒，与已确认的十／二十／三十分钟不符；可用 CLI、持久恢复及项目协议尚未交付，不能以六项测试宣称完整功能通过。SQLite 以 `mode=ro` 读取，claim 仍 active，设备仍为 recovery；Tech Lead 未修改其状态或释放预约。

已向绑定 Orchestrator 首次发送同一故障编号及具体接续步骤。其新回合 `01a16ea5-b90d-7f21-8416-81a5d6eb1d40` 已接收消息，开始读取 worker 原生回合并保存新鲜快照。此时仅确认恢复指令已收件且核查开始；绑定、失败检查修复、候选、PR 和完整恢复需继续核对实际结果。故障重试次数及证据保存在既有 `.agent-runtime/supervision/`，正常在途时不重复催发。

后续真实动作快照保存在 `.agent-runtime/supervision/20261024-after-turn-recovery-progress.json`：Orchestrator 实际运行 `control bind`，得到 `Native worker must be active in the claimed worktree`，随后检查 `integration reconcile-delivery`／`deliver` 接口，并向原监督 worker 发送接续任务；原生状态保持 active。这已超出仅同步和计划的空转，但绑定仍失败，不能宣称故障已恢复。两个自动化回读均为 ACTIVE，显示名称、目标与十／三十分钟周期正确。此次记录修改后 Markdown 检查通过 592 个文件；不以配置回读替代前述真实触发证据。

## 恢复回执的独立复核：2026-10-25 本地时间

Orchestrator 回执了 `premature-finish-action-required-20261024-01`，实际提交 `a6b674a` 修正退避为 600／1200／1800 秒，并将监督原语和 `control supervision-report` 接入主 checkout。Tech Lead 核对原生输出，确认 control／supervision 65 项测试及 Markdown 592 文件检查通过；这些结果证明对应检查已运行，不代表完整运行契约已满足。原 claim、设备 recovery 和业务后续仍由 Orchestrator 管理。

Tech Lead 对新入口做真实快照与隔离守卫复核，发现 `supervision-cli-contract-20261025-01`：

- `control.main` 在进入只读分支前构造 `Store`；其构造器会创建目录并执行 `BEGIN IMMEDIATE` 和 `CREATE TABLE IF NOT EXISTS`。隔离测试将构造器替换为抛错守卫，确实触发，因此没有在真实账本上运行该 CLI，也未打开数据库。仅返回 `read_only: true` 不能证明入口只读。
- 对真实 `read_thread` 快照，原生最新回合为 `inProgress`，但原语只读取 `snapshot.turn`，忽略 `turns[]`，实际返回 `healthy` 和 `observed_turn: null`。真实输入保存于 `.agent-runtime/supervision/20261025-receipt-native.json`，观察时间 `2026-10-24T16:13:55Z`。
- 隔离 fixture 同时包含一个 `resolve_failed_check` 动作及无关原票的 external wait，实际被全局归类为 `external_wait`；独立的可执行修复被遮蔽。此项明确为模拟输入，不是生产任务故障注入。
- 跨回合持久化、退避准入与稳定交接仍未完成：当前 `RecoveryTracker` 仅内存保存，`observe` 不按 `retry_at` 拒绝提前重试，交接编号还受 reason 文案影响。保留未验状态，不因七项原语测试关闭本票。

上述具体问题已交回原 Orchestrator 的 039/12 写入范围，要求先修正只读入口、真实原生结构、动作与等待的独立判定，再以当前真实时间接通验收。带 `--at` 的历史回放只算模拟；Tech Lead 暂继续采用真实原生观察与 SQLite `mode=ro`，避免调用可写初始化路径。该消息是对新交付的验收反馈，不增加恢复重试次数，不停止其他独立业务执行。

## 2026-10-25 00:52 后续定时监督

原生快照 `.agent-runtime/supervision/20261025-0052-native.json` 确认 Orchestrator 的两个最近回合仅执行 sync／plan 后结束，退出检查仍为 `action_required`。Tech Lead 直接读取同一 worker，确认回合 `01a16ebf-b032-7550-a612-e5e7b1b00348` 已 completed，线程 idle，固定交付 `1b4b619`；没有将「缺 active bind」误记为真实外部依赖。当前 `integration.deliver` 的准入是有效 claim、固定版本、范围和检查元数据，并无 native bind 先决条件；已交由唯一 Orchestrator 按真实接口保存部分交付和未满足项，不伪造绑定或跳过检查。

第二次恢复之后，Orchestrator 已核对并结束 `operation-b9a99b2a786a444c9727638e089159a7`，新 attempt `check-02ea2984b215409e97e755939bbfe19d` 实际执行了 250 项 host tests，结果失败 1、errors 33、skipped 2；日志包含快照缺少 managed 源码。此为真实失败待修复，不能继续以权限创建快照失败或进程在途描述它。

`1b4b619` 的持久监督实现仍违反只读边界：它通过 `Store.transaction/put/event` 写执行 SQLite，且从旧基线出发，尚未包含主 checkout 的真实 turns 解析、重试准入及稳定交接修正。已要求原执行线整合修复，将监督备忘仅持久化到既有 `.agent-runtime/supervision/` 的独立文件，保持执行账本单写；该边界不因复用同一数据库或九项 fixture 通过而豁免。

沿故障 `premature-finish-action-required-20261024-01` 已进行第三次具体恢复交接，与第二次间隔超过二十分钟；下一次至少三十分钟。新鲜原生输入、原生计划派生的 facts 及实际只读 CLI 报告分别保存在同一 supervision 目录；CLI 在禁止构造可写 Store 的守卫下运行，不使用回拨 `--at`。这证明只读监督可以继续核查，不代表完整恢复已经完成。恢复次数与回执继续保存在既有监督备忘，不修改业务状态或设备预约。

## 2026-10-25 01:22 后续定时监督

原生与只读账本复核确认第三次恢复后已产生实际固定交付：`5af73f35a3090a0fdaa9eeaae3c31c19f4f8cdda` 登记为 `delivery-f950d87cf1e94505bbb3e17adff34608`，对应 claim 已确认停止并释放。SQLite 持久化已改为文件备忘；完整独立复验和 PR 仍未完成。独立 attempt `check-ec3fba2e058b4f8094b739b226f1adcb` 因默认 sandbox 创建 `.git/worktrees` 失败，尚未运行测试。后续两个 Orchestrator 回合仍只同步和计划，实际计划另有可派发任务及失败修复；不可把该权限错误泛化为全部工作外部等待。真实快照保存于 `.agent-runtime/supervision/20261025-0122-native.json`。

对精确固定源码的隔离验收发现 `supervision-memo-path-20261025-01`：在临时 root 的 `.agent-runtime/supervision` 放置指向同一临时容器内 outside 目录的 symlink，通过轻量 root 对象调用 `durable_handoff`，实际写出 outside／`probe-2.json`，未拒绝逃逸。原因是先解析目录 symlink，再仅比较文件父目录等于已经逃出的目录。首次 fixture 直接传入 Path 时还触发 `getattr(Path, "root")` 取得 `/`，因此尝试访问 `/.agent-runtime` 并被系统拒绝；没有根目录写入成功。随后用接口预期的轻量 root 对象复现目录逃逸，生产路径未用于测试。

这份新交付的具体验收反馈已即时交给原 Orchestrator，要求修复 root 规范化及路径边界，并通过既有受控权限入口完成固定输入的独立复验；若自动审批确实拒绝，须保留拒绝原因，不能以默认 sandbox 失败代替审批结果。此次是新交付审查，不重置或提前消耗旧故障的三十分钟退避；旧故障的部分进展和未恢复事项分别保留。Tech Lead 未运行 owner 写接口或设备操作。

## 2026-10-25 01:52 路径恢复与后续边界

Tech Lead 对精确 `7dea22d96396a2ee81323c04de36aabc2dfa0a14` 重跑原始隔离复现：目录 symlink 被拒绝，outside 无文件写入；直接 Path 参数能够在预期 root 内创建 memo，未创建 SQLite。只读账本核对 scoped check `check-77e93f2426b04f4c91c52c251686b7bf` 通过、review accepted 和 serial integration 成功，故 `supervision-memo-path-20261025-01` 标为已恢复，不继续重发。真实原生证据见 `.agent-runtime/supervision/20261025-0152-native.json`。

当前组合 `check-d6068a9bd23b4677806aaac8eab91abd` 的监督测试、编译检查和 diff 检查通过，统一 `scripts/check.py` 因快照缺 managed／generated 输入及 boost 依赖失败；完整组合没有 PASS。账本当前无活动普通 worker 或 check，仅保留设备 recovery operation，原生计划仍明确列出独立 dispatch 和失败接续。已沿原提前结束故障在超过三十分钟退避后进行第四次有界交接：要求原执行线按锁定输入补齐检查快照环境，并继续无冲突的已授权离线任务；不能把可准备的环境依赖当作整个 frontier 的外部等待。

首次真实 Tech Lead after-turn 证据已再次指出给唯一原票 writer，后续由 Orchestrator 对应更新 039/12 验收。此处仅确认路径故障及受控复验链路恢复，不宣称项目协议、完整组合、全部业务或 PR 交付完成。次数、回执及下一次退避仍保存在监督备忘，执行账本与设备未被 Tech Lead 写入。

后续真实监督与第五次恢复的证据见 [2026-10-25 02:52 Tech Lead supervision](2026-10-25-tech-lead-0252-supervision.md)。该记录区分已激活的本机 ESP-IDF、仍未完成的组合验收与独立交付审查。

## 持久实施指令

```agent-control
{
  "schema_version": 1,
  "id": "team-independent-supervision-20261024-01",
  "action": "execute",
  "host_id": "local",
  "target_thread_id": "01a153ef-5bce-7053-bb82-44315bc10c87",
  "authorization": "用户明确同意独立于Orchestrator的Tech Lead监督循环，并要求Tech Lead关注机制问题。按039/12接通只读监督、故障指纹和有界恢复交接、隔离回归及真实跨回合验收；Tech Lead配置自身原生heartbeat，Orchestrator保持执行账本和业务派工唯一写入。保留两个长期聊天、现有SQLite、预算、暂停、设备与数据门槛，不新建协调者、数据库、守护服务或恢复已归档Device Lab。常规机制故障在此范围内自动修复与PR交付，实质范围和安全取舍由用户决定。",
  "tickets": [
    ".scratch/039-parallel-delivery/issues/12-independent-tech-lead-supervision.md"
  ]
}
```

## Orchestrator follow-up: 2026-10-24 16:02–16:07 UTC

Read the worker's actual native thread `01a16e84-362d-7860-b600-3d5777a8b9fc`; its only turn `01a16e84-376b-7581-9967-e3493c1c3b2e` is completed and the thread is idle. A fresh evidence envelope was saved at `.agent-runtime/native-039-12-worker-20261024-1603.json`. `control bind` was attempted and correctly rejected because the worker is no longer active; no native binding was fabricated.

The worker follow-up fixed the recovery windows in commit `a6b674a`: 600/1200/1800 seconds (10/20/30 minutes), added fresh-observation validation and a read-only `supervision_report` adapter, and passed 7/7 isolated tests, `py_compile`, and `git diff --check`. The delta was copied into the main checkout as the first integration step. Full 039/12 acceptance remains open because `control.py`/CLI wiring and durable cross-turn integration are still absent; the worker's primitive tests are not treated as completion.

A fresh Orchestrator snapshot was saved at `.agent-runtime/native-observe-20261024-1605.json` and `control observe` recorded completed turn `01a16ea4-2d99-7243-ad55-c794378626b3`. GitHub REST PR listing was attempted through `scripts/github_api.py` and failed with `error[network]: GitHub network request failed`; existing PR records remain authoritative until connectivity returns.

The Orchestrator added a narrow `control supervision-report` CLI adapter to the existing controller. It consumes a caller-supplied fresh native envelope plus optional facts, validates the five-minute/local-thread evidence contract, and emits a read-only classification without changing SQLite, claims, devices, or dispatch. With the worker envelope and a deterministic `--at` timestamp it returned `delivery_or_binding_pending` for the unresolved claim. `scripts.agents.tests.test_control` plus `test_supervision` passed (65 tests), Markdown checks passed (592 files), and `git diff --check` passed. This is still an intermediate 039/12 delivery: durable supervisor recovery bookkeeping and full cross-turn/PR acceptance remain open.
