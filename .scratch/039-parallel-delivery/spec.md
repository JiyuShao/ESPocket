# 并行开发、可观测集成与单真机统一验收

Sequence: 039

Status: active
Blocked by: None. 用户已授权实施；真实业务候选与真机试运行仍按 06／05 的条件推进。

## Problem Statement

单台真机会使逐票刷机与验收形成串行等待；共享 checkout、构建目录和串口又会造成来源混淆、缓存污染与测试干扰。用户需要从一个入口看到并行任务、阻塞原因、候选内容、设备占用和验收证据。

仓库已有 Markdown tracker、统一 host checks、隔离 Build Candidate 与 USB Test Driver。缺口在任务领取、精确交接、集成责任、只读概览和设备独占。本轮实施共享执行状态、主 Agent 协议、隔离交接、只读概览和设备入口；真实候选与物理结论分别由 06／05 持有。

## Solution

Matt 继续贯穿用户提出需求／设计、澄清、分诊、Spec／ticket、执行与验收的完整流程。Agent 体系嵌入其中：协助研究和设计，将已就绪任务并行执行，并把证据回填到原票。用户可以直接通过 Matt 提想法，不需要先写好实现票，也不需要切换到另一个 Agent 入口。

2026-10-20 用户确认将用户交互与后台执行拆为 Tech Lead 和 Orchestrator，保留同一条 Matt 工作链；职责见 [Tech Lead 协议](../../docs/agents/tech-lead.md)，实际接入由 [09](issues/09-tech-lead-orchestrator-handoff.md)验收。下文“首版落地”中的同一主会话部署保留为迁移前的在途安排；Orchestrator 在安全点衔接，文档和角色配置完成不表示会话绑定或运行演练已通过。

采用“一个协调入口、多条隔离开发线、一条集成线、一条设备验收线”。开发与离线测试按依赖图流水推进，真机按冻结候选分批串行验收。设备验收批次 N 时，可以继续开发批次 N+1。

统一验收指同一批次范围、执行责任和证据矩阵，不保证互斥配置只刷一次。普通产品配置尽量一次部署覆盖多项工作；Card fixture、reclaim 等配置各自构建和验收，最后恢复指定普通产品候选。

## User Stories

1. Settings、Launcher 和独立 App 在边界明确时同时开发、测试；等待真机不会阻塞没有物理前置依赖的任务。
2. 用户不用逐个追问会话，就能知道谁在做什么、精确版本、检查结果、具体 blocker 和下一步。
3. 唯一设备不被其他刷机、监控或截图打断；中断后先恢复已知状态，再继续验收。
4. 每项通过能追溯到输入、镜像、配置、设备和 attempt，自动测试不替代物理与人工条件。
5. 用户通过 Matt 提需求、设计或调整想法；Agent 协助澄清和拆解，用户能在同一条工作链上看到执行、变更与验收结果。

## Implementation Decisions

### Matt 与 Agent 的职责边界

工作链为：用户通过 Matt 提需求／设计 → 澄清、研究与设计 → Spec、ticket、依赖及验收条件 → 分诊就绪 → Agent 并行开发／测试 → 集成证据 → 单真机统一验收 → 回填原票并按条件收尾。研究或设计本身也可以成为有明确产出与验收条件的 Agent 任务，不要求需求一进入就变成编码任务。

- Matt 保持需求、设计、优先级、分诊、验收和状态的权威工作流。Agent 可在用户已授权范围内协助这些工作；协调者也可以由同一会话的主 Agent 承担，不要求新增常驻角色或另一套入口。
- 在本项目内，`ready-for-agent` 表示用户已授权执行；执行者领取依赖、写入范围与资源条件满足的任务。需求不清或待决设计按现有 Matt 规则处理，不能靠执行者自行猜测后并行编码来绕过。
- 执行中发现需要修改范围、设计或验收条件时，回到原 Spec／ticket 记录问题、影响和建议，按既有 Matt 规则处理；受影响任务暂停或重排，其他独立且已授权的工作可以继续。已授权范围内的常规实现选择不新增确认门槛。
- Spec、ticket 与 records 仍分别承载范围／状态、可执行条件、有日期的证据。lease、worktree 和最近活动只表示执行事实；概览汇总这些来源，不建立第二套需求、设计或状态系统。
- 结果回到原票，按验收条件和证据判断完成。Agent 的完成自述不替代验收；需要用户决定或物理操作时，沿用 Matt 的责任标记并展示具体待办。

单 frontier 已由 [01](issues/01-task-contract-and-ready-set.md)实施为就绪集合，稳定执行规则见 [主 Agent 协议](../../docs/agents/coordinator.md)。

### 职责与隔离

| 角色 | 责任 | 并发规则 |
|---|---|---|
| 协调者 | 按 Matt 流程协助澄清／拆票，维护依赖、资源预算、批次范围与用户反馈 | 一名，协调共享索引和 Spec 写入，范围变更遵循 Matt 规则 |
| 开发执行者 | 单票实现、Owner 测试、固定版本交接 | 多名，每项活动工作独立 branch/worktree |
| 测试／审查执行者 | 复验交付版本、失败路径和跨模块契约 | 可与其他实现并行，输入固定、环境独立 |
| 集成执行者 | 接收交付、解决组合冲突、全仓检查、候选 | 一条集成写入线，检查可在独立快照上并行 |
| 设备执行者 | 预约、部署、串口、截图、恢复与证据 | 同一设备同时最多一名 |

这些是职责，不要求五个常驻进程。主会话负责协调与集成，开发、研究、测试和审查按任务创建执行者；具体数量由下述并发预算决定。

每项活动工作从明确基线创建 `feature/<effort>-<ticket>-<slug>` 分支和独立 worktree。组合交付使用 `feature/integration-<batch>` 专用集成分支，按[主 Agent 协议的 PR 门槛](../../docs/agents/coordinator.md#分支与集成位置)进入 develop；固定 release 完成规定验收后经 PR 晋升 main。分支迁移由 [07](issues/07-development-release-promotion.md)持有，当前状态以其证据为准。生成目录、sdkconfig、可写 managed components、Runtime dist、临时日志和 IDF build 不共享；允许只读、内容寻址的下载缓存。不手改原始 managed_components，继续遵守 ADR-0016。

同一 ticket 和同一写入范围只有一个活动执行者。共享 GUI 资源、主题、公共头文件、配置、依赖锁、补丁 inventory 和 tracker 索引须声明写入范围；重叠时由一个 Owner 整合或排队。独立 worktree 不能消除语义冲突。公共接口先交付并验证契约，消费者再并行；不兼容变更使用显式依赖。

### 并发预算

开发线数量为可配置的 N，默认 2 仅用于起步试运行，不是架构上限，也不是已测最优配置。调度按实际任务消耗准入，而不是为每种角色永久保留一个 Agent。

| 资源 | 准入规则 |
|---|---|
| Agent 名额 | 读取当前执行环境的硬上限；按该环境计数规则统计主 Agent、开发、研究、测试、审查及派生子任务，等待中的任务按运行时实际占用计数 |
| 主机 CPU／内存／磁盘 | 按任务声明和实测峰值控制预算；轻量检查与完整构建分别计量 |
| 代码／共享文件 | 每个票和写入范围保持唯一活动 Owner；冲突任务等待或先交付共享契约 |
| 完整构建 | 初始并发 1，可在容量与隔离证据充分后配置调整 |
| 集成写入 | 同一集成分支保持一条写入线，固定快照上的检查可并行 |
| 设备 | 当前一台设备，同时一个预约持有者；增加开发并发不增加设备名额 |

主 Agent 记录本轮预算、每项占用和具体排队原因。还有独立就绪工作、运行时名额及主机余量，且交接／复验／集成能及时消化时，可以在已授权范围内提高开发并发；资源争用、返工或待集成交付持续积压时，减少新领取。每次调整记录原因与吞吐、等待、失败和成本变化。降低预算时优先停止新增领取，既有占用在安全交接后释放；新增需求或越过已授权资源范围仍按 Matt 处理。

### 主 Agent 执行协议

主 Agent 对 Matt 工作链的协调、任务与证据的可追溯性、用户反馈和最终结果汇总负责。它可以兼任集成或实现职责；自己实现的交付仍需安排复验，复验资源不足时排队，不以自述替代证据。

输入为用户目标与授权、当前 Spec／ticket、领域文档、原有验收证据、共享领取状态和运行时／主机／设备预算。每轮先核对权威文件与实际活动，再执行以下步骤。

| 步骤 | 执行动作 | 本步完成条件 |
|---|---|---|
| 需求与设计 | 按 Matt 澄清目标、边界、依赖和验收，记录待决定事项 | 每项工作能回链原票；待澄清工作与可执行工作已区分 |
| 调度 | 计算就绪集合，核对全局预算与冲突，原子领取后分派任务包 | 每项活动任务有唯一 Owner、基线、目录、范围、代次和交付要求 |
| 跟进与变更 | 接收进展、失败和用户调整，处理依赖；涉及范围／设计／验收的变化回到 Matt | 原票与实际计划一致，受影响任务已暂停或重排，独立工作可继续 |
| 接收与复验 | 检查实际 diff、精确版本、命令／结果及未验项，安排复验 | 交付被接收、退回或有明确等待原因；失败与限制保留 |
| 集成与冻结 | 串行整合固定交付，核对组合检查、构建和批次准入 | 批次内容、版本、配置与原验收条件映射完整，候选不可变 |
| 设备与收尾 | 排队设备验收，展示人工待办，核对恢复并回填原票 | 各验收条件有对应证据或明确未完成原因，设备最终状态与责任清楚 |

主 Agent 可在既有授权内选取就绪任务、分派与回收资源、调整调度顺序和预算、退回不合格交付。需求优先级、范围、设计及验收条件的变更沿 Matt 处理；验收门槛和证据类型由原票与现有测试契约约束，调度不能自行豁免。

每轮对用户给出的结果包括当前目标、活动任务与精确版本、资源占用、检查与未验项、阻塞／待决定事项和下一步，并链接权威来源。会话内协调消息保持简短；恢复所需的计划、决定与证据引用落盘，原始日志留在产物目录。

共享执行状态同时记录协调者所有权与代次，只有当前协调者分派和写共享索引。主 Agent 中断后的接管先核对旧协调者、子进程、领取记录和交付；确认旧执行停止或完成受控移交后再推进。失败重试绑定具体复现路径与预算；重复失败无新增证据时暂停该任务并保留原因。用户要求停止时停止新领取，协调安全清理／交接并确认设备最终状态。

稳定规则由 [01](issues/01-task-contract-and-ready-set.md)落实到 `docs/agents/coordinator.md` 和根工作入口；共享运行状态校验所有权、代次和预算。职责文档与运行时校验共同生效。

### 首版落地与日常运行

首版由主会话承担 Matt 协调和集成，按并发预算运行开发／检查子任务，审查在有固定交付后按需启动。子 Agent 的创建、消息、等待和结果收敛复用当前执行环境的原生能力；仓库新增机制负责任务资格、共享资源、交付证据和概览。并行授权须来自用户或适用的项目／skill 指令，任务范围沿用原授权；本方案文档本身不触发分派。

最小实现按下表推进，具体步骤与验收分别由对应 ticket 持有。

| 顺序 | 落地内容 | 用户可见结果 |
|---|---|---|
| 01 | 主 Agent 协议、任务包、可配置预算、原子领取和写入范围检查；同步现有 frontier 指南 | 哪些能并行、哪些在等待、由谁执行及等待原因 |
| 02／03／04 | 隔离交接与集成、只读概览、设备独占入口 | 固定版本交付、证据状态、当前设备持有者与人工待办 |
| 05 | 两项边界清晰的真实业务工作试运行 | 并发时间线、组合检查、统一设备验收和可追溯回填 |

每次运行按以下顺序交接；需求与设计变化在任一步都可返回 Matt 处理。

1. 用户在主会话提出需求或设计。主 Agent 沿 Matt 流程澄清、研究并更新原 Spec／ticket，标明验收条件、依赖及哪些结果必须由真机证明。
2. 主 Agent 从已就绪工作中按本轮预算挑选互不冲突的任务，生成任务包并领取；每包绑定原票、精确基线、必读上下文、允许写入范围、测试入口、资源需求及交付要求。
3. 主 Agent 给每个子任务分配独立 branch/worktree 和生成目录，再通过原生子任务能力分派。子 Agent 只在分配目录内工作；共享 Spec／索引的更新由主 Agent 汇总，设备只由预约持有者操作。
4. 子 Agent 运行与变更匹配的 Owner／契约检查，交付精确版本、命令／结果、失败及未验项。主 Agent 核对交付并安排独立复验；新增执行资源或超出写入范围时先重新调度。
5. 主 Agent 在单一集成写入线上组合已接收版本，运行统一 host checks，再按冻结批次执行全新 production 完整构建。缺少可核验交付或必要检查的工作继续等待，不进入设备批次。
6. 设备执行者领取唯一设备，核对候选和数据条件，执行本批自动路径、物理／人工条件及恢复；下一批独立开发可以继续。通过／失败／未验分别回填原票，主 Agent 按 Matt 验收规则收尾。

例：用户同时要求调整 Launcher 和某个独立 App。若共享接口稳定且写入范围分离，两项实现与 Owner 测试并行；若二者都需要修改公共主题，公共主题先由一项任务交付，消费者按依赖再推进。两项可接受交付汇入同一批次，设备阶段串行核验，整体结果在原业务票中保持可追溯。

首版概览从原票与执行事实生成，主会话在领取、阻塞、交接、失败、冻结、设备预约和人工待办变化时给出简短更新。用户可以在主会话调整目标、查询进展或要求停止某项工作；只读概览提供回链。跨会话恢复先重新核对领取者、进程和实际产物，再决定续跑或重派。

### 就绪集合与任务状态

当前调度使用就绪集合：本项目内，`ready-for-agent`、blocker 全部解除、未被领取且写入范围不冲突的所有票。资源预算内同时领取；优先解除后续依赖的关键票并兼顾等待时长，条件相同时按 Sequence 排序。`ready-for-human`、`needs-info`、`needs-triage` 和 `wontfix` 不进入编码派工。

`Status:` 继续使用既有 triage role 和终态，表示下一步责任，不新增 coding/testing 等状态。活动领取另用原子 lease，记录执行者、worktree、写入范围、代次与最近活动；失效后先确认旧执行者及子进程停止，再重新分配，不能只凭 TTL 到期重发。

实现票只持有代码、契约、host 与必要构建条件；设备票持有物理与整机条件。代码依赖链接实现票，物理事实依赖链接设备票。实现票自身完成可以关闭，功能总体在设备条件满足前仍未完成。既有混合票需逐票拆分并回链，每项验收条件只保留一个权威持有者，不批量关闭旧票。

就绪查询与领取入口由 [01](issues/01-task-contract-and-ready-set.md)持有，指南已同步；仅在用户授权范围内分派。

### 精确交接与持续集成

交接包至少包含：ticket、基线与精确交付 commit、变更／接口范围、命令与检查结果、未验项、资源增量、数据迁移和回退条件。交接后修复生成新版本。来源含未提交字节时须归档可核验完整快照，不能用 commit 冒充这些输入。

集成执行者只接收固定版本，单独解决共享文件与语义冲突；原实现 Owner 确认解决结果。小步合入集成分支，组合版本重新检查，不把分支绿灯拼成集成通过。

| 门槛 | 固定输入与执行 | 可证明 |
|---|---|---|
| 分支检查 | 精确交付；相关 Owner 行为、契约与资源测试 | 本分支离线结果 |
| 集成检查 | 精确组合；统一 `python3 scripts/check.py` 及适用文档／图检查 | 组合离线结果 |
| 候选构建 | 冻结组合；production 补丁入口、全新 workspace、完整 ESP-IDF build | Build Candidate、静态资源和分区结果 |
| 设备验收 | 固定候选、部署清单、测试／profile、数据条件，核对实际镜像 | 按类型和场景成立的设备证据 |

开发可以使用自己目录内的增量构建。最终设备候选使用全新 build 目录：源码 fingerprint 正确不能证明复用 object 正确。已有统一验收记录出现旧 mtime 导致 header/object 混用，首版不复用跨候选 build 缓存。

### 批次冻结与设备准入

维护一个准备中的批次和一个已冻结的设备批次。按范围收敛或约定截止点冻结，无需等待整个 backlog；冻结后新完成项进入下一批，关键修复生成新候选与批次修订，不能覆盖原产物。

每批一张协调票，只引用原验收票，不复制 acceptance checklist。索引包含精确组合、交付票集合、输入 fingerprint、manifest／产物 hash、配置矩阵、测试版本／profile hash、设备前置条件、原验收条件映射和未纳入项。

进入设备队列前要求组合 checks、全新完整构建和分区预算通过，条件均有执行路径，profile 变化已标记待校准，迁移与回退输入齐全。缺物理可行性证据的高风险功能列入设备阶段最短路径，尽早验证。

同一固件仍需绑定用户数据、安装包、NVS、外部服务和测试版本。设备 hello 严格匹配期望镜像；部署回执关联候选完整产物 hash。候选保持不可变，部署／验收结果另存回执，不改原 manifest 的 deployed／physical_validation 字段。

### 单设备独占与恢复

主机侧统一入口按设备清单 ID 管理预约和原子锁，不按可能变化的串口路径识别设备。锁覆盖备份、刷写、启动观察、监控、测试、截图、人工阶段及最终恢复；预约内串行切换连接。其他任务只能读取已落盘日志／截图，不能另开串口。

所有受管设备命令经该入口并校验 lease 代次，冲突入口拒绝运行。失去 lease 时结束受管子进程，旧代次不得继续下发命令。此方案是单主机协作约束，不能保证阻止外部程序绕过；端口被外部持有时停止并报告，不强抢。多主机需另设统一 broker。

崩溃、断连、清理失败或身份变化后进入待恢复，不直接发给下一任务。先确认旧进程停止、清除注入，再重连、hello、快照并核对环境；无法确认时请求具体物理操作。长人工等待可记录中断点后释放预约，再次领取必须重新核对身份和前置状态。

### 统一真机执行顺序

1. 预检设备、分区、现有镜像和数据条件，准备备份／回退，明确本轮触摸、声音、BLE 外部主机等范围。
2. 按部署清单写入，核对 hash 和 hello。优先 App-only；需要资源变更时保留迁移，不直接写候选 fresh LittleFS 覆盖用户数据。
3. 从启动前采集日志并检查必需 Owner、网络、输入和存储；普通路径出现资源错误则停止正常验收。
4. 先执行首次引入硬件依赖／资源组合的最短路径，再校准当前 profile 并运行受影响用例和固定公共回归。互斥 fixture 分别验收。
5. 同一候选检查 Native／Runtime、Home／Back／Quick Settings、息屏恢复及受影响网络／音频／BLE 组合；按资源契约至少三轮生命周期，分别记录 internal／DMA／PSRAM、最大块、Flash 和文件系统。
6. 集中完成真实触摸、实体 PWR、面板、听感及外部主机检查。synthetic-input、rendered-frame、physical-input 与 visual 分开记录，不能互相冒充。
7. 清除输入与截图缓存，恢复约定的普通候选、静音／音量、亮度、息屏和测试改动，核对实际状态、关闭串口、归档并释放锁。

截图后立即释放整帧缓存，性能／内存测量使用独立窗口。每次失败、重跑或条件变化使用新 attempt，原失败保留；重跑通过不自动消除偶发问题。

### 用户可观测性

提供可重新生成的只读概览，首版优先 Markdown／静态 HTML。任务与责任来自原 Spec/ticket，活动来自 lease，候选和测试事实来自不可变报告；概览不接受直接改状态，不成为第二份 tracker。

| 区域 | 必须回答的问题 |
|---|---|
| 需求／设计 | 用户提出了什么、对应哪个 Spec／ticket、待澄清或待决定什么？ |
| 目标／批次 | 本批承诺什么、包含哪些精确交付、哪些进入下一批？ |
| 并行任务 | 谁在做什么、分支、最近活动、下一步和具体 blocker？ |
| 证据矩阵 | 代码、host、完整构建、合成输入、物理、视觉、资源各到哪一步？ |
| 候选／设备 | 当前候选身份、设备实际镜像、持有者和排队任务？ |
| 人工／失败 | 需要用户做什么、预计占用、失败和未验项是什么？ |

证据单元使用通过／失败／未验／不适用，并链接 identity 与 attempt；不适用要有理由，skip 不算通过。分别展示离线交付数、待设备项和失败，不用一个混合“完成 90%”。来源更新时间可见，失联显示 stale，不能继续投影为运行中或通过。

领取、交接、失败、冻结、设备开始／结束和人工需求时更新概览并简短反馈；长任务给出阶段与最近活动，无变化不重复通知。投影失败时显示过期，仍可回到原票和报告。

以下仅示意展示方式，不代表当前进度：

| 工作 | 开发／host | 完整构建 | 合成输入 | 物理／人工 | 下一步 |
|---|---|---|---|---|---|
| Settings | 交付 A 通过 | RC-01 通过 | 待验 | 待验 | 统一设备批次 |
| Launcher | 正在实现 B | 未构建 | 未验 | 未验 | 边界手势回归 |
| 独立 App | 交付 C 通过 | 未纳入 | 未验 | 未验 | 下一批 |

### 失败闭环

分支失败阻塞本交付，共享契约失败阻塞其消费者；集成失败保留最后绿色组合。设备失败回到独立开发线，补最小复现与离线回归，生成新组合候选，其他独立开发继续。

新候选先跑失败最短路径，再跑受影响回归和固定公共冒烟；触及 Core、内存布局、依赖、配置或资源组合时扩大覆盖。最终接受仍需最终候选具备票内要求的证据，不能继承旧镜像 PASS。结果回填原票，批次只汇总引用；未归因偶发失败保持可见。

## Testing Decisions

- 试运行覆盖用户通过 Matt 提需求／设计、澄清分诊、任务就绪和结果回填；执行中提出一次范围／设计变更，验证回到 Matt 处理且不会静默改写冻结批次。
- 任务机制覆盖重复领取、写入范围冲突、依赖环、失联、旧代次及固定交付漂移。
- 主 Agent 协议通过情景演练验证：需求待澄清、并发预算上调／下调、复验占用、运行时容量不足、用户变更／停止、协调者中断接管及连续失败；所有派生任务计入同一预算，重复派工和无证据关闭不能通过。
- 设备入口离线覆盖竞争、遗留子进程、断连、清理失败、端口变化、错误镜像、profile 漂移和缺报告。替身设备验证调度，不生成真机 PASS。
- 试运行用两项独立业务工作验证开发／检查重叠，再在唯一设备上验证独占、统一回归、人工交接与最终恢复。
- 记录 lead time、离线完成后的设备等待、批次设备时间、冲突、候选返工和 stale 概览；建立实测基线后调整并发与批次大小。

## Out of Scope

不实现第二套需求／设计入口，不批量改旧业务票，不增加常驻后台调度服务。08 复用并迁移已有 App heartbeat，不创建另一套定时系统。第二台设备、设备农场与多主机全局锁另行扩展。完整 production 构建及真实业务／物理试运行分别由 06／05 持有；工具离线测试不生成这些通过结论。测试 profile、报告与风险门禁由 040 持有。

## Tickets

1. [任务契约与就绪集合](issues/01-task-contract-and-ready-set.md)
2. [隔离交接与集成候选](issues/02-isolated-integration.md)
3. [用户概览与事件投影](issues/03-observable-overview.md)
4. [设备独占入口与恢复](issues/04-device-ownership.md)
5. [统一验收试运行](issues/05-unified-acceptance-pilot.md)
6. [Production 候选组合验证](issues/06-production-candidate-validation.md)
7. [开发集成、发布验收与主线晋升迁移](issues/07-development-release-promotion.md)
8. [持续 loop 调度、优先级与自动补位](issues/08-continuous-loop-scheduling.md)
9. [Tech Lead 入口与 Orchestrator 交接](issues/09-tech-lead-orchestrator-handoff.md)
10. [自动修复与真实接续验收](issues/10-autonomous-repair-and-acceptance.md)
11. [Device Lab 长期聊天与设备验证接入](issues/11-device-lab-chat.md)
12. [Tech Lead 独立监督与故障接续](issues/12-independent-tech-lead-supervision.md)

01 固定共享契约；02、03、04 并行实施；06 持有真实 production 构建；05 汇合并独占设备试运行。当前结果见各票与 [实施记录](records/2026-10-19-agent-execution-rollout.md)。

07 与 040/01 仍是完整范围的前置；2026-10-22 按用户分阶段授权完成 08 的可独立运行时子集并接入本机，随后用户授权恢复既有 `espocket-loop` 自动唤醒，采用动态需求队列；完整 08 AC 尚未完成。阶段授权见 [2026-10-22 授权记录](records/2026-10-22-continuous-dispatch-authorization.md)，自动唤醒授权与配置见 [自动唤醒授权记录](records/2026-10-22-automatic-wake-authorization.md)，执行与原生调度证据见 [2026-10-22 执行记录](records/2026-10-22-continuous-dispatch-execution.md)。039/06 已按原四条 production 构建条件关闭，05 继续持有设备与物理验收门槛。历史 Comments 保留当时的 main 政策，当前目标以 ADR-0026 和主 Agent 协议为准。

## Further Notes

- 原生执行能力：[OpenAI Docs：Subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents)、[Git worktrees](https://learn.chatgpt.com/docs/environments/git-worktrees)。原生子任务负责委派与结果收敛；本方案另行定义任务领取、写入范围、工作目录和设备互斥，不能把独立上下文当作文件系统隔离。
- 规则：[issue tracker](../../docs/agents/issue-tracker.md)、[triage labels](../../docs/agents/triage-labels.md)、[工作入口](../README.md)。
- 构建：[025/02](../025-restoration-candidate-flow/issues/02-build-candidate.md)、[Firmware README](../../firmware/README.md)、[构建 workflow](../../.github/workflows/firmware-build.yml)。
- 测试：[交互协议](../../docs/development/interaction-test-protocol.md)、[测试 Seam](../../docs/design/architecture/08-interaction-test-seam.md)、[资源契约](../../docs/development/resource-budget-contract.md)。
- 统一验收经验：[027](../027-reliability-closeout/spec.md)、[035/02](../035-035-product-settings-app/issues/02-unified-build-device-acceptance.md)及[缓存失败与候选纠正记录](../035-035-product-settings-app/records/2026-10-18-launcher-unified-integration.md)。这些是历史依据，不表示本机制已实现。
- 保持 [ADR-0003](../../docs/adr/0003-native-and-runtime-share-the-system-core-contract.md) 的共同 App contract 和 [ADR-0016](../../docs/adr/0016-maintained-upstream-fixes.md) 的真实 Owner 补丁边界。

## Comments

- 2026-10-19：用户明确要求 Agent 体系兼容现有 Matt 工作流，并保留通过 Matt 提设计与需求的入口。本方案据此明确 Matt 的完整工作链、Agent 的协作职责与变更回流；现行工作规则和调度入口未在本轮修改。
- 2026-10-19：用户追问具体做法，补充首版推进顺序、主会话与子任务的交接步骤，并在各实施票内细化实现计划。继续复用原生子任务、既有 host checks、production 构建及 USB 测试入口；本轮仍未启用并行执行或操作设备。
- 2026-10-19：用户指出两条开发线与主 Agent 规范问题。将开发并发明确为可配置 N、默认 2 的起步预算；增加主 Agent 的输入、权限、执行步骤、交付、恢复与停止协议，交由 01 落地，当前执行规则仍未变更。

- 2026-10-19：用户明确授权“帮我实施 Agent”。本轮启用仓库执行协议和工具，在两条隔离工作区并行实现交接与设备入口；原设计阶段的“不启用／不提交”范围由本次实施授权更新。将实际 production 构建条件从 02 拆至 06，真实业务与物理门槛继续由 06／05 持有。

- 2026-10-19：用户要求核销旧任务并授权先处理。完成基于证据的关闭、合并、依赖修正和旧前置回填，见[任务核销记录](records/2026-10-19-backlog-reconciliation.md)。本轮只整理原票；未选择首批业务、未启动业务开发或真机试运行。

- 2026-10-19 后续范围调整：用户明确将“啊灰啊灰”定制模型和正式签名发布输入先作废。020/04 与 005/08 按 wontfix 退出队列，相关活动前置已移除，剩余待办 50 张。既有唤醒词／Reset、Core trust 和实际设备门槛保留；恢复两项工作须由用户重新提出，见[调整记录](records/2026-10-19-backlog-reconciliation.md#用户后续范围调整)。

- 2026-10-19 状态／主题／语言收敛：按用户最新方向将 019/06 改为最小状态显示核对，019/09 多语言和 019/10 额外即时主题刷新退出当前队列；已有深浅主题与字体内容显示能力保留。全仓待办现为 48 张，业务执行授权仍未扩展，见[范围调整](records/2026-10-19-backlog-reconciliation.md#状态主题与语言范围收敛)。

- 2026-10-19 子 Agent 推理配置：用户要求所有子 Agent 使用 `medium`，已写入项目子 Agent 默认配置，并在[主 Agent 协议](../../docs/agents/coordinator.md)中约束创建及派生任务；模型继续继承父会话。

- 2026-10-19 首批 loop：用户要求启动自动续跑，执行边界限定为 035/03 与 019/06，推进至离线候选与统一真机验收清单准备完成。启动核对、范围和停止条件见[首批 loop 记录](records/2026-10-19-first-batch-loop.md)。

- 2026-10-19 分支前缀：按用户要求将新任务及现有五条 `codex/` 分支迁移为 `feature/`，同步准入、协议和 loop；组合交付使用专用集成分支，统一验收后再进入 `main`。本地／GitHub 核对与版本映射见[迁移记录](records/2026-10-19-feature-branch-migration.md)。

- 2026-10-19 续跑提示词修正：按用户反馈移除固定旧协调者、代次、数据库绝对路径和历史迁移快照，改为按当前状态恢复、必要时接管；原业务范围与资源／验收条件保留。原因与实际调整见[loop 记录](records/2026-10-19-first-batch-loop.md#后续提示词修正)。

- 2026-10-19 自动合入：用户设备暂不在身边，并授权自动合入 `main`。将本地 `main` 定义为经离线验证的可构建主线；按协议完成独立复验、组合检查与必要的全新 production 构建后自动合入，真机依赖的关键改动保留候选。首批范围不变，停止点调整为本地合入和真机清单准备完成；远端 push 未纳入此次授权，见[决定记录](records/2026-10-19-first-batch-loop.md#自动合入本地-main)。

- 2026-10-19 PR 流程：用户进一步要求“改成 pr 流程咯”，替代上一条本地直接合入方案。授权推送已复验的批次集成分支、创建／更新 PR，并在远端强制门槛可用且通过时自动合并；远端条件不满足时保留 PR 并暂停，真机条件保留。远端能力核对与停止点见[后续决定](records/2026-10-19-first-batch-loop.md#改用-pr-流程)。

- 2026-10-19 首批执行：完成现场核对和 generation 2 接管，保留未提交工作的本地快照；035/03 与 019/06 已领取并在两个独立 worktree 原生并行开发。从 `origin/main` 建立本批基线，避免混入当前工作分支的无关历史；具体版本、范围及远端限制见[执行记录](records/2026-10-19-first-batch-execution.md)。

2026-10-19 首批执行暂停：两票最终组合 `a1df5de` 已独立统一检查通过，production 构建受基线重复锁身份判断阻塞；两文件构建前置提案待用户纳入，尚无 PR，main 未变，真机未执行。详见[执行证据](records/2026-10-19-first-batch-execution.md#构建失败与范围阻塞等待用户)。

2026-10-20 首批恢复：用户确认最小两文件构建前置修复。最终组合 `39d09bb` 独立复验及统一 `--diagrams` 通过，冻结 `batch-ebc4d4956fff4713af34f595163a9658`，开始全新 production 构建；之前失败和远端强制门槛限制保留，PR 与真机尚未通过。详见[执行证据](records/2026-10-19-first-batch-execution.md#2026-10-20-构建前置独立复验)。

2026-10-20 后续门槛：同板配置修正已独立复验；新 production 通过 Kconfig 后因基线漏跟踪 Settings/Chat 共 11 张图标失败，最小既有资源补齐提案已准备并交 Matt 确认。无候选、无 PR、main 未变，继续条件与精确证据见[记录](records/2026-10-19-first-batch-execution.md#内置资源基线缺项与最小提案待确认)。

2026-10-20 图标补齐完成：用户确认后新 head `9736531` 已独立复验及组合统一检查通过，production 通过资源和配置后拒绝既有板卡 codec 的缺失精确锁项；单文件提案待纳入，仍无候选/PR。[当前门槛](records/2026-10-19-first-batch-execution.md#图标补齐后的生产锁门槛新增范围待确认)。

2026-10-20 离线候选与PR已交付：head467d06d全新production及独立140artifact核验通过，[PR1](https://github.com/JiyuShao/ESPocket-Private/pull/1) open。Host远端准备脚本需两行产品Settings适配提案待纳入；固件CI运行中，分支保护仍不可用。真机未验、main未变，[证据](records/2026-10-19-first-batch-execution.md#2026-10-20-production-候选与-pr1)。

2026-10-20 CI修复已获用户确认并交付：新head `b566434` 独立复验/组合统一检查/全新production及140产物核验均通过，更新同一[PR1](https://github.com/JiyuShao/ESPocket-Private/pull/1)。新远端Host准备已通过，后续测试与FirmwareCI仍运行；远端保护不可用及真机待验保留，main未变。[证据](records/2026-10-19-first-batch-execution.md#2026-10-20-ci-修复获批后恢复)。

2026-10-20 首批CI进展：用户确认CI修复后，固定bfdcda95已独立复验、全新统一检查及production候选核验通过；已更新同一PR1，远端Host/Firmware正在运行。保护门槛仍不可用、统一真机未验，不宣称main合并或原票关闭。详见[执行记录](records/2026-10-19-first-batch-execution.md#2026-10-20-完整-ci-准备与配置固定)。

2026-10-21 首批离线/PR CI完成：27483b2通过独立复验、统一checks、全新production及候选核验，PR1的Host/Firmware在PR/push四作业全success。main未变；私有仓库当前套餐强制保护403与统一真机未验为剩余门槛，保留PR/原票并暂停本loop，未推进无关039迁移。[最终证据与下一步](records/2026-10-19-first-batch-execution.md#2026-10-21-最终ci全部通过与外部门槛暂停)。

2026-10-21：[手动交接接入证据](records/2026-10-21-manual-handoff-acceptance.md)记录两端实际会话与原编号收件；本轮最终回执见 039/09。


## 2026-10-22 自动修复执行进展

039/10已固定并独立审查修复代码，最终e162组合完整检查通过，主目录运行入口接通；040/01矩阵票完成独立交付链及自身验收。039/10仍等待本轮结束后的真实定时接续与固定离线批次冻结，原票保持未完成，自动化继续启用。证据和准确下一步见[日期记录](records/2026-10-22-progress-repair-continuation.md)。远端develop迁移、产品发布与设备层保持原票限制；当时的历史记录未将 ready 票自动纳入，但当前契约已由 2026-10-24 决定更新。


2026-10-22 13:38 UTC：039/10最后的真实定时跨回合接续已完成，原票resolved，固定离线批次 `batch-446151f4b9254ddfa638f24c14897657`。触发与执行证据见[接续验收记录](records/2026-10-22-scheduled-resume-acceptance.md)；上一段待验状态为13:36历史。动态自动化继续启用；其他原票与远端/设备门槛保持独立。

2026-10-24：[用户确认与实现记录](records/2026-10-24-ready-authorized-execution.md)：用户确认 `ready-for-agent` 即代表授权执行。本项目的 ready 票由 `control.plan` 自动纳入派工前沿，不再要求 Tech Lead 为每张 ready 票生成精确交接 JSON；包含 ready 票的新 Effort 由 `control sync` 自动登记。依赖、资源、暂停、唯一 Owner、人工／设备和远端门槛继续有效。

2026-10-24：[自动 PR 交付记录](records/2026-10-24-automatic-pr-delivery.md)：适用检查与独立复验通过后自动推送精确批次分支并创建或更新 PR，默认由用户合并；PR URL 纳入批次交付条件，远端权限、合法 base、保护规则、CI 与设备验收继续分别记录。
039/11 诊断设备结果与恢复阻塞记录：[首检结果索引](records/2026-10-24-device-039-11-preflight-result-index.md)、[恢复监控准备阻塞](records/2026-10-24-device-039-11-recovery-monitor-blocked.md)。

039/11 离线协议复现报告：[2026-10-24 Device Lab offline protocol report](records/2026-10-24-device-039-11-offline-protocol-report.md)。

039/12 已获用户授权实施独立 Tech Lead 监督。`espocket-loop` 显示名为 `Orchestrator`、周期 10 分钟；Tech Lead 独立 heartbeat 显示名为 `Tech Lead`、周期 30 分钟，均复用现有两个聊天和唯一控制账本。首次 after-turn 自动触发证据仍待验，ACTIVE 配置不替代真实跨回合验收。

用户随后明确授权 Tech Lead 在发现机制问题时直接修复 `start-agent-team`（必要时 `setup-agent-team`）等通用机制；Tech Lead 仍不承担业务派工、执行账本或设备写入。Orchestrator 负责本项目控制代码、测试、项目协议、Spec 索引和 PR 描述；监督依据实际进展核查长任务与未知占用，不按 heartbeat 周期判死或重派。通用安装技能的实际修改由 Tech Lead 独占，项目 worker 不并发编辑该安装路径。

039/11 刷机验证候选核验：[2026-10-24 production candidate record](records/2026-10-24-device-flash-validation-candidate.md)。

039/11 备份阶段与候选核验：[2026-10-24 flash preparation and backup gate](records/2026-10-24-device-flash-preparation.md)。

039/11 生产备份失败证据：[2026-10-24 device flash backup failure](records/2026-10-24-device-flash-backup-failure.md)。
039/11 低速备份探针与后继完整备份：[2026-10-24 device flash backup probe](records/2026-10-24-device-flash-backup-probe.md)。

## Recent execution records

- [2026-10-25 039/07 fixed preparation retry](records/2026-10-25-03907-fixedprep-retry.md)
- [2026-10-25 039/07 fixed delivery check](records/2026-10-25-03907-fixed-delivery-check.md)
- [2026-10-25 device recovery reconcile](records/2026-10-25-device-recovery-reconcile.md)
- [2026-10-25 039/07 esp-sr and Settings final recheck](records/2026-10-25-03907-espsr-settings-final.md)
- [2026-10-25 Orchestrator cycle and remaining blockers](records/2026-10-25-03908-orchestrator-cycle.md)
- [2026-10-25 Orchestrator cycle 03909](records/2026-10-25-03909-orchestrator-cycle.md)
- [2026-10-25 Orchestrator cycle 03910](records/2026-10-25-03910-orchestrator-cycle.md)

The [2026-11-09 PR20 historical merge](records/2026-11-09-pr20-historical-merge.md) records the user-authorized history-only merge into `develop`.
