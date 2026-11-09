# 02 — 产品 Settings 统一构建与静音设备验收

**Status:** ready-for-agent

**Blocked by:** 离线身份修复、独立审查与实际集成已完成，原设备FAIL保持。当前仅有offline-only／设备停止授权，gen12 recovery／UNKNOWN及原operation占用保留；新的实际查询、可信备份／独立读回、回退和刷写须取得对应精确授权并满足单串口准入。没有待重复派发的身份修复。

当前只开放 2026-11-08 用户明确授权的离线身份字段修复／独立审查；不开放新的设备查询、备份或刷写。f31185aa 原备份与恢复门槛、gen12 UNKNOWN、固定实现与独立审查／安全／占用要求继续有效；旧失败与不可变回执不改写。

2026-11-07：[生产终态与冻结候选](../records/2026-11-07-current0f-release-candidate.md)；[本次预约真实退役回执](../records/2026-11-07-reservation-retirement-result.md)。退役不是恢复成功，原验收checkbox不变。

下一基线的[条件调查](../records/2026-11-07-next-baseline-conditions.md)、[SFDP边界决定](../records/2026-11-07-sfdp-boundary-decision.md)与[官方ROM支持证据](../records/2026-11-07-official-rom-address-support.md)分别保留事实、当前暂停实机的原因与无需新设备动作已取得的结论，不缩短为16MiB备份或回填高半区。

## Scope

以已验收普通候选 `80bafd5cd` 的冻结源码为基线，合入产品 Settings、System bridge 和可配置息屏消费者；保留五项表盘、既有 Native／Runtime App 与底部反馈。用户于 2026-10-18 进一步授权接管已完成源码交接的环形 Launcher，将 [034/01](../../034-radial-launcher/issues/01-radial-launcher.md)的交付纳入同一候选，替代此前四行 Launcher 的范围限制。

## Acceptance Criteria

- [x] 冻结输入并完整构建，核对产品 Settings 实际选中路径、锁定依赖、App 分区与资源预算，保留失败。
- [x] 核对旧设备身份并备份 App 与 LittleFS；仅更新 App 和 Settings 资源，逐文件验证其他 App／私人数据完整，保留 NVS、models、bootloader 和 partition table。
- [ ] 用真实 Owner 合成输入和实际帧检查新页面、Back／Home／Quick Settings、真实电池／设备信息、息屏设置及持久化；可逆设置结束后恢复。
- [ ] 静音复验既有表盘和 Native／Runtime 路径，记录实际重启结果、失败、未验项目及最终设备状态。
- [ ] 校准六槽环形 Launcher 的真实帧与合成点击；验证中央循环、左右松手切组及边界、任意组下拉 Home、顶部 Quick Settings、重新进入首组，以及全部可用 App 启动；物理触摸保持独立待验。
- [x] 完成仓库检查及本 Effort 记录；不提交代码，不把合成输入称为物理触摸或 PWR GPIO 验证。

## Testing Boundaries

恢复出厂只验证提示及取消，不清除真实设备的凭据／配对／用户设置；多 BLE 主机配对互操作和物理充放电状态变化单列。Developer mode 关闭会撤销 USB 测试准入，不能以当前远程链路无法观察后的推测记作通过；明确入口、当前开关呈现与导航可先验收。声音、实际 FPS、物理触摸和面板主观效果不在静音自动通过范围。

## Comments

2026-11-07：用户新批准C「允许退役预约，保留未知」，仅限gen11／5de789／当前fence的一次调度退出，见[精确授权及审查／执行条件](../records/2026-11-07-reservation-retirement-approved.md)。尚未执行；最终设置UNKNOWN、restore不记成功，设备安全和未来双读备份门槛不变。B的旧失败与不可满足证明保留。

2026-11-07：输入批abb449已冻结并实际启动固定0f正常生产构建68738，详见[实际准入与在途证据](../records/2026-11-07-current0f-normal-production.md)。这不是production已通过或候选已验；后续Weather开发独立推进。

2026-11-07：有限收尾已完成离线准备并由另一作者核对可满足性，最终设置证明仍缺，包保持NOT_READY_FOR_EXECUTION；未改条件／未串口／未新增attempt／未释放。见[实际缺口及恢复条件](../records/2026-11-07-limited-recovery-feasibility.md)。此设备条件不阻塞独立0f生产线。

2026-11-07：固定current0f原七命令完整gate591be4、normal production `build-68738e77e28945b6a9be22b1f432d817`、manifest `fb5f1cbedb29a072a0875a1b18068ade8925b271ae23aed1c8d19a1a32e51f48` 与 Release Candidate `release-fe352817d5254d0bbf2af92ebcc54fd0` 均已完成；见[候选记录](../records/2026-11-07-current0f-release-candidate.md)。这些 Host/build 事实仍不等于设备通过。

2026-11-07：用户已批准决定包 B 的有限无刷写收尾，见[精确授权与条件](../records/2026-11-07-approved-limited-recovery.md)。预约在新受管恢复及标准 recover 成功前保持占用；此批准不代表产品验收或完整备份通过。

构建、迁移和设备证据见 [2026-10-18 统一 Settings 验收记录](../records/2026-10-18-unified-settings-acceptance.md)。

2026-10-18：已读取「评估系统设置功能」并确认 completed／idle。其交付为源码及 Settings 定向检查，未产出完整固件候选。本票独立补齐构建与可自动完成的设备验收，不把前一张 registry Settings 固件冒充产品 Settings 通过。

2026-10-18：已读取「重设计 Launcher 交互」的完成交接。034 原任务不访问设备的边界继续作为历史事实；用户随后明确授权由本会话接管统一烧录验证。完整构建结果回链 034/01，设备验收只由本票持有，不另建重复验收票。设备仍待物理断电重启，不将交接授权当作该操作已完成。

环形整合的冻结来源、候选与检查结果，以及设备边界见[统一接管记录](../records/2026-10-18-launcher-unified-integration.md)。

2026-10-18 接续：用户确认彻底断电重启，v6 与纠正缓存后的 v7 均已启动、联网。v7 首次整合候选因复用缓存未重编变化的头文件依赖而被拒绝；刷新所有 product input 时间后，最短复现与完整 Launcher 合成输入回归通过。失败历史与准确镜像身份见统一接管记录。

2026-10-18 本轮收尾：最终 `755e7277b` 已 App-only 部署。22 组 348 host tests、3 skips；六套适用系统回归、Launcher、八项 Native、五张表盘、Companion 动作与角色循环通过，旧 App 中 2048／Flappy Bird 通过。Settings 安全操作、实际重启、静音与 30 秒息屏重启后持久化通过；最终亮度 20%、Developer On、精灵 Home。全部串口操作已退出。保留布局缺陷、Weather 快照异常与两次偶发输入失败，不关闭本票；首次 Native 静音复核遗漏不作全程静音通过。名称编辑、Advanced Debug 及静音排除 App 未验。完整失败、最终状态与证据索引见统一接管记录。

后续执行顺序：先完成 03 布局修复，再定位 Weather 页匹配与快照 invalid_state、保留原输入期限复现长按偶发失败，最后围绕修正候选做定向回归；既有通过证据保持属于 `755e7277b`，不能冒充新候选证据。

收尾检查：`python3 scripts/docs/check.py --markdown` 通过，当前共享工作区共 461 个 Markdown 文件；`git diff --check` 通过。本轮收尾只修改记录与本地辅助产物，未改变已通过 22 组／348 tests／3 skips 的最终 firmware 输入。71 张最终镜像设备帧已整理成 `build/product-settings-device-20261018/device-gallery.html`，明确标注视觉失败与未验边界；原始失败日志保留。

2026-11-02 用户明确把023 Chat与035 Settings人工项合并到同一次真机人工验收。旧02↔03循环不是新的实现依赖：03布局源码已有独立离线交付，当前两票共享新候选／设备采集，再分别回填原条件。用户已确认004、020、024、028、034功能完成并停止后续，旧环形Launcher等范围不再作为独立派工或重复扩展gate；当前候选按实际配置运行保留的自动／人工清单。原失败与未验不改PASS，最终批次039/05、039/07在规定自动与人工验收完成后再关闭。见[范围与设备执行回执](../../039-parallel-delivery/records/2026-11-02-additional-scope-retirement-and-device-release-receipt.md)。


2026-11-04 当前恢复与持续数据条件：用户已明确批准「持续保留正常宠物进度，验证后解锁」，不再逐次询问正常累计天数。仅同八个既有record在有效UTC／固定first_utc推导上限内非下降的day，以及既有批准current_id轮换允许变化；版本、id／顺序、first_utc、格式、新增／删除和其余逻辑数据仍严格核对。之后以最近成功读回记录更新不得倒退下限。16项偏好、既有批准配对／校准数据和其他数据不扩大豁免；Display.On最终运行态单独验证。具体[持续规则及用户决定](../../039-parallel-delivery/records/2026-11-04-pet-progress-retention-continuation-proposal.md)保持有效。

同gen5的成功受管restore-e9d1a005已通过全部恢复条件，父复验后标准recover于08:46:25Z合法释放，最终亮屏表盘、输入／截图／串口和进程闭包成立；fresh NVS11a416b7及不可变报告保留。旧Mario watchdog、失败restore、历史UNKNOWN／单missing例外均原样保留，不变成PASS；这仅为安装dfe镜像恢复，不是当前a9c9产品设备／蓝牙／物理验收。新a9c9完整检查／production／manifest与唯一设备安排继续前置，见[本轮记录](../../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md#v7-终态与-generation-5-恢复释放)。

## 039取消后的业务安全归属（2026-11-07）

本票不再等待039/05、039/07等机制演练或整体验收。当前固定0f的原完整Host gate591be4及后续normal production／manifest是业务验证，健康运行不中断。设备gen11保持原operation5de789、generation11恢复占用；latest53b3实际短读1152B仅能证明稀疏请求成功，高低地址相同导致地址映射UNKNOWN，不能作为双32MiB备份或替代独立读回。实际normalhello dfe600f18／串口和进程关闭已记录，父仅收不同作者最小事实核验；不新增039机制／工具修复。后续任何业务设备动作仍需明确当前候选、可靠备份／读回与回退条件，不因关039释放未知lease或豁免数据门槛。原自动／人工条件与未通过项保留；性能集中后置。

2026-11-07 最小业务安全复验已收：`/private/tmp/gen11-business-safety-closure-1107/manifest.json` SHA `95ff362448df9a100a5457e893a02d5ed81ff3363b50416b465f942c39b8a8e7`，不同作者确认两次精确RAM几何请求／ACK、18真实READ与两份576B一致；两对低／高非均匀块相同，alias仍UNKNOWN，不接受为32MiB备份。normalboot／hello dfe600f18、串口／OS清理成立，失败metadata／恢复占用保留。新增仅16KiB、实际预算通过；原设备作者与复验者均idle，无新串口、修复或后继派工。后续缺失的可信全镜像备份／独立读回是本业务明确安全条件，039取消不豁免。
2026-11-08 query-only reopen：用户批准的精确新 managed attempt 在 admission 阶段因旧 attempt-980cf7 manager/PGID 仍被视为 active 而安全阻断；未创建新 attempt、未开串口、未 stop-old-processes、未改 lease/DB。详见[query-only reopen 阻断记录](../records/2026-11-08-query-only-reopen-blocked.md)。
2026-11-08 retained command closure 契约缺口与两阶段 native 收件桥见[恢复契约记录](../records/2026-11-08-retained-closure-contract-gap.md)；当前仍不消耗 query 授权、不改 UNKNOWN。

本日其余准入、端口、查询、恢复与集成现场证据由 [035 Spec 的 2026-11-08 执行记录索引](../spec.md#2026-11-08-执行记录索引) 统一可达；其中 [一次性准入决定](../records/2026-11-08-admission-decision-11.md) 仅记录已过期的单次 query-only 边界，不恢复设备 GO。


### 2026-11-08 — 单次查询真实响应与离线身份修复

用户经 Tech Lead 的直接 delegation 授权的唯一一次查询已完成：`device-attempt-8faf47d355ed4e78a2c3467357e994ea`，child raw0、真实 ROM security response 20B、CLOSED；wrapper raw1，后端严格身份 guard 因 runner 的字符串化 dict 与 lease 结构化 identity 不匹配记录 FAIL，cleanup_ok=true。不可变回执 SHA256 `f50ffdaed169ae6bb530498a2cbbd2618a86b8b45227810204149c6038b39c74`，原始报告 SHA256 `3f1abc77ebfc911f9e78560c3ab8e98ce009941686c84bdf48179d27af8878b5`。同 gen12 仍 recovery／UNKNOWN，未重试、备份、刷擦、恢复或释放；正常启动、当前运行镜像及全部产品物理项未验。

随后直接 delegation 明确授权安排离线修复与独立审查身份解析。修复仅使 runner 产生受严格校验的结构化 identity，并保留 backend 精确比较；需原实际 manager→runner 环境链的纯 Host red/green 及 malformed／缺字段／错设备负控，不使用 eval、不泛化身份豁免、不回填旧 PASS，不改预约与失败记录。修复交付和独立审查齐备前不再设备动作；本次也不开放完整备份或刷写。执行证据保存在 `.agent-runtime/supervision/device-query-once-result-20261108.json`。


### 2026-11-08 — 最小独立真机调度包

调度包 `035-native-settings` 已生成，状态 `BLOCKED_NOT_DISPATCHED`，票据验收仍待；没有打开串口或设备实际运行。当前 Native Settings 尚无匹配生产镜像；旧 registry Settings 候选不得代替本切片。

共同设备阻塞为 `DEVICE-COMMON-ADMISSION-20261108`：同一 gen12 recovery / UNKNOWN 预约保留，candidate_verified、physical_verified、preflight、restore 未成立；可信当前备份、独立读回、可用回退仍缺。Owner 为 Orchestrator／受派唯一 Device Operator；恢复条件是同一 operation 完成未知占用与健康／当前镜像核对、可信备份／回退及精确候选绑定预检，再串行派发。不等待无关文档、其他票或后置性能；不新预约、不重复构建、不绕过备份。

任务包的设备身份、实际被动枚举端口 `/dev/cu.usbmodem2101`（不是占用清理证明）、步骤、范围、owner、停止及恢复条件见本机执行账本 `.agent-runtime/supervision/device-slice-schedule-20261108.json`；逐候选完整 SHA／目录／flash_files／实存校验见 `/private/tmp/espocket-built-candidate-admission-audit-20261108/report.json`。状态分别记录为票据待验收、包已生成、设备未运行。


### 2026-11-08 — 身份修复真实集成与当前离线复验

累计 source `759ae3bee4c58f72222642885451028884e4f8a0` 经不同原生 UUID 独立 APPROVE、正式 SOURCE `check-ceab339f5e8945d3880ee7d3bd1bc090` 的 15+7+4 项 raw0／零 skip，接受 `delivery-cb8cc1b00c6249ab84eef06fa936a16f` 后由唯一 writer 经原 API 集成为 `integration-38d2aae272274d249874a1f3fc144330`。当前 commit `cba9deaa27007d75a5c264f6cc9d8b86d992dcec`，tree 精确为 source 的 `d872bf93a23d2a4fb85bde11ca5e8ca8cb0455c3`；原 backend 精确身份 guard、generic stage 行为和旧失败不变。当前实际 worktree 再跑同 26 项通过／零 skip，回执 `/private/tmp/espocket-cba9-current-identity-checks-20261108/report.json`。这仅是离线修复，不回填旧8faf、不证明设备可刷；没有新查询、备份、刷写或释放 UNKNOWN。


### 2026-11-08 — 调度草案 revision 3 与独立审查发现

`035-native-settings` 仅为 `DRAFT_BLOCKED_NOT_DISPATCHED`：Currentcba NativeSettings basiccorrectness acceptance; no matchingexistingproductioncandidate。本包除共同设备条件外，明确缺少 No existingbuilt_candidate selects currentcba NativeSettings implementation；Candidate-bound managed runner argv/hash and bounded timeout/resourcebudget not fixed or independently reviewed；Fresh output/cleanup/restore runner and exact rollback inputs not fixed；Exact explicitly authorized BLEpeer identity/hostinput boundary not fixed。Owner为Orchestrator收敛本包输入、受派唯一DeviceOperator执行；本包输入固定并独立审查、共同设备条件成立且最新设备停止范围明确解除后才可派发。

上一版“已生成任务包”仅表示草案文件存在，不表示受管执行合同完整。runner argv／SHA／超时仍未固定者保持null与local blocker；冻结profile的实存hash已核对，CLI/support发现不等于对应专用case存在。019普通smoke不冒称reliability fixture，Water internal不冒称面板FPS／页面帧间隔；精确lease字符串identity与被动USB整数观察分开。最新授权保持offline-only／设备停止；没有查询、备份、刷写、新预约或重复构建。原revision1/2及审查失败保留。完整九包、owner、步骤、输出／恢复计划、各缺项和恢复条件见 `.agent-runtime/supervision/device-slice-schedule-20261108.json`；无关文档、其他票及后置性能不得成为独立基本正确性包的前置。


### 2026-11-08 — Execution Status 独立命名决定

用户确认执行侧统一使用 `Execution Status`；Matt票据的 `Status` 保持原语义，不做映射或覆盖。现有执行账本单独记录该字段，以授权、依赖、资源／Owner fence、完整执行输入与实际设备准入约束关联。当前调度草案revision4仅命名记录变化，九包语义沿独立审查通过的revision3，`Execution Status` 均为 `DRAFT_BLOCKED_NOT_DISPATCHED`；设备仍停止，gen12 UNKNOWN占用保留。此决定不扩展039范围或设备权限。


2026-11-09 准入对账：原 `Blocked by: None` 已与当前实际执行前沿对齐，保留 Matt Status 和全部验收条件；范围及证据见[当前授权前沿核对](../records/2026-11-09-authorized-frontier-audit.md)。这只阻塞本票未满足的后继，不阻塞其他独立授权的Host任务。
