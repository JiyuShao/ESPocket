# 11 — Device Lab 长期聊天与设备验证接入

**Status:** wontfix
**Blocked by:** None. 用户取消本Effort，未通过项不再进入039派工。

## Scope

落实用户确认的独立 Device Lab 长期聊天，负责真机验证与实际体验反馈。沿用同一 Orchestrator、账本、预算、设备预约、验收与自动 PR 流程；不建立第二调度器或定时器。授权及接入证据见[配置记录](../records/2026-10-24-device-lab-setup.md)，聊天首次报到与只读占用核对见[接入观察记录](../records/2026-10-24-device-lab-onboarding-01a16d72.md)。正式业务验收继续由 [05](05-unified-acceptance-pilot.md)及对应业务票持有，本票不替代其物理结论。

## Implementation Plan

1. 保存既有工作基线，补齐项目入口与 Device Lab 协议，创建用户可打开的普通 ESPocket 项目聊天并记录实际 ID。
2. 核对聊天职责、项目、协调者代次和设备现存占用，验证与同一 Orchestrator 双向交接；Orchestrator 单写共享 Spec、活动原票与调度状态。
3. 接收用户已连接设备的事实，核对实际端口、设备身份、当前镜像与有效 production 候选。缺候选只阻塞依赖它的正式验收，可按合规 diagnostic 任务完成受管身份与健康检查。
4. Orchestrator 提供固定设备任务与资源预约，由 Device Lab 执行首个适用检查，回传不可变报告、证据限制、清理恢复与后继步骤。消息失败时沿持久 records 和既有 loop 接续，已在途任务不重复执行。
5. 回填真实接入与首检证据，检查文档和既有暂存内容；将本批配置按适用检查与复验后自动提交 PR。

## Acceptance Criteria

- [x] Device Lab 普通项目聊天已创建，真实 ID、项目与角色读取回执可核查，现有调度所有权保持。
- [x] 根入口、项目配置与设备协议一致，设备任务、反馈、原票写入及失败接续责任明确。
- [x] 与既有 Orchestrator 的设备交接实际收到回执，任务／占用计入现有预算且没有重复设备执行。
- [ ] 首个受管设备检查产生真实身份／镜像或具体失败证据，清理恢复与预约最终状态可核查；正式验收与诊断的证据边界保留。
- [x] Markdown 检查通过，原暂存内容保留，固定配置交付与实际 PR 链接可追溯；尚未完成的业务验收继续留在原票。


## Resolution

已授权配置和首轮接入，实际聊天、设备执行及 PR 状态由日期证据回填；未提前宣称物理验收通过。

2026-11-02 重审接续：70ec的R1修复经独立22＋原2项反例通过，但完整历史成员R2／P1四变体仍失败；29项共25通过／4失败／0skip。父已核验83引用和实际完成闭包，重审以failed释放，现按既有批准的完整历史指纹要求准备整体窄修复；不接受原a047或70ec累计，不改UNKNOWN或现场暂停。具体可信原81＋最终82历史链、失败、信任边界与下一步见[重审记录](../records/2026-11-02-device-release-r1-review.md#r1-修复与-r2-重审)。

2026-11-02 独立审查拒绝a047：P1 R1在历史观察报告收集前漂移／删除后漏查仍存活的已知执行者，两个额外真实CLI反例原始1／2失败；原18项通过不构成修复。父核验65引用和原生／OS闭包后释放review，按原批准领取唯一窄修复并实际bind／GO。受限入口尚未接受、现场不释放UNKNOWN暂停保持，第四项仍不勾选；后继及精确证据见[独立审查与修复接续](../records/2026-11-02-device-release-r1-review.md)。

2026-10-24 check correction: the initial delivery metadata listed an unexecuted pytest command. Correct observed evidence and separate E2E/tamper results are recorded in [device transition check correction](../records/2026-10-24-device-transition-check-correction.md); the original immutable delivery record remains unchanged.

## 退役决定（2026-10-24）

用户撤销 Device Lab 长期普通聊天。原聊天在安全点交接后不再领取新任务；设备预约、备份、失败证据和恢复责任保留。后续由 Orchestrator 按需派发 Device Operator 原生子 Agent，用户反馈经 Tech Lead；本票历史接入证据继续有效。


2026-11-02 接续：用户停用收费云 CI 决定已应用于本票当前 gate，ci_passed=false，旧 billing 等待仅属历史；原本机／独立审查／组合及适用设备门槛保留。源码发布谱系与剩余条件见[当前前沿与设备诊断记录](../records/2026-11-02-execution-frontier-and-device-diagnostics.md)，不以代码合并替代本票全部运行验收。


逐条件对账见[2026-11-02 当前前沿记录](../records/2026-11-02-execution-frontier-and-device-diagnostics.md)。仅勾选已有实际回执的条件，完整验收与未满足项保留。

2026-11-02 本次恢复已由唯一 Device Operator 再次被动核验实际 USB 身份、端口 holder、旧进程数值复用、80 份记录及候选／备份 hash；目标当前可见，不能登记缺席等待。父级核验 36 份原始输出及 native completed／idle；同一 lease、UNKNOWN、设置恢复决定和第四项未完成状态保持。被动报告与具体合法后继已补入[同日记录](../records/2026-11-02-execution-frontier-and-device-diagnostics.md)，没有打开串口、重复 force、设备写入或释放。


2026-11-02 条件核对：配置代码的固定交付、正式检查、串行集成及 PR 1–9 实际发布／用户 merge 谱系已按当日记录核对；主 checkout Markdown 612 文件通过，原暂存内容保留。因此只勾选最后一项配置交付条件。首个设备检查／启动失败及后续修复候选 dfe600f18 均有真实受管证据，自动 Navigation／Runtime Confirm／Resources、Surfaces 22/22、Apps 60/60 已通过；第四项仍因最终设置／数据恢复和合法释放未完成而保持未勾选。设备仍 held／command=null／UNKNOWN／restore_ok=false；pet_v1 当前值与备份有交互相关变化，用户保留进度或另审回滚决定未答复，不能 raw NVS 回写或释放预约。具体 attempt、备份、报告 hash、Cards 未验和恢复入口见[当日执行记录](../records/2026-11-02-execution-frontier-and-device-diagnostics.md)。没有恢复旧长期聊天或新增设备调度器；其他独立离线工作继续。


2026-11-02 用户明确决定（accept-pet-progress-retention-20261102-01）：接受保留宠物进度，继续其余恢复验证。对应已读回的精确例外为pet_v1.current_id133→7及id133互动日1→15；16项配置、其余live NVS已读回一致的事实保留。此决定解除原保留／回退选择待办，不把全NVS改报相等、不授权原始NVS／Flash回写、不改原失败或自动释放历史UNKNOWN。后继为唯一Device Operator沿现有operation132028／lease generation1准备并独立审查完整80历史与最终Home／display／input／screenshot清理恢复包，再执行适用受管恢复与合法状态转换；当前settings_restored=false、restore_ok=false和UNKNOWN继续保持。决定及原证据见[同日记录](../records/2026-11-02-execution-frontier-and-device-diagnostics.md)。


2026-11-02 最终B实际通过：device-attempt-9bf2910f32d843e78963eeeff4a42b85原始0／RECORDED／cleanup_ok=true，record SHA9d570735、实际report SHA f01cb35e；hello dfe600f18、亮屏watch_face、空foreground/page、canBack/backPending/inputBusyfalse、protocol releaseACK、serialclose／lsof空均核实。16prefs／其余live NVS及精确两pet例外由实际新reader字节独立重算；正常启动后的完整NVS相等未声称。父收件31引用／indexed payload／真实nativecompleted与actualps闭包核验，`/private/tmp/espocket-final-B-parent-collected-20261102.json` SHA fecdbaa5ad30535aa4f23cd0718aa30e579644701e3192c8f75738413c0aac4a。当前history82／held-null／restore_ok=true／settings_restored=true，但historical_execution_unknown=true；DeviceManager.release及recover明确拒绝旧UNKNOWN，未绕过、未执行释放。第四项保留未勾选，剩余为具体历史闭合及合法释放，物理／Cards／250ms仍留原业务票。旧host ENOSPC与失败attempt均保留。


2026-11-02 新明确决定accept-restored-device-unknown-release-20261102-01：用户经通俗解释后批准“同意，核实后解锁”，并再次确认“同意，按方案实现并复验”。保留历史UNKNOWN，按已验最终恢复与新鲜当前占用证明实现受限释放入口；须独立审查、测试、完整组合及实际受管回读后执行，不把旧任务改报成功，不刷写或擦除。原预约仍held，第四项不提前勾选；具体契约和双答复去重见[用户决定](../records/2026-11-02-device-release-user-decision.md)。


2026-11-02 最新接续：用户确认PR10／11已合并，实际develop=f39f907；[合并与后继记录](../records/2026-11-02-pr10-pr11-merged-successors.md)同时记录最新“不释放UNKNOWN”的现场暂停。受限入口已固定a047c36d0ac12f1da1385883952f5f9c25924f33，18定向／347完整backend／18主checkout兼容及diff全0／0skip；父41refs、clean精确3scope、native completed／OS闭包已核验，delivery-84b81af3f27341a39a43bf84d2ba147d先登记后安全释放开发claim。首登记因metadata缺逐check环境raw1保留，适配只补真实runner覆写和继承环境未另采集的限制，源码与结果不变。独立审查、正式机制／组合及新PR仍待接续，设备仍held-null／history82／UNKNOWNtrue，无实际release。报告与适配证据见 `/private/tmp/espocket-device-release-parent-collected-20261102.json`。

2026-11-02 R2接续：固定c61190fa068254df287b5b4c26b037be547ed573已修复四项历史索引／成员反例，30定向、原R1复现2、R2反例4、完整backend359全部原始0／0skip；父62引用重哈希及1466已记录PID无残留核验，先登记新交付再释放开发领取。原a047／70ec失败保持，累计入口尚待独立重审及正式组合／新PR；现场UNKNOWN占用不释放，第四项不勾选。批准链、测试fixture等价调整与observer事件日志信任边界见[独立审查与修复记录](../records/2026-11-02-device-release-r1-review.md)。


2026-11-02 累计独立审查37项及正式30＋359全部0／0skip，通过review548469接受完整三路径c611，并在唯一writer串行集成到3bb716；原a047／70ec失败保留。原生完成、当前干净版本、不可变记录／日志及进程闭包已核验后释放集成领取。第四项仍因现场暂停与最终合法释放未完成保持未勾选；组合自身检查、新production与新PR继续，具体固定证据见[累计审查及正式检查记录](../records/2026-11-02-device-release-r1-review.md#累计独立审查与正式后端检查通过)。


2026-11-02 恢复复验：cb33完整组合check71ada四命令实际raw0，Host306与backend359均无skip；最终0f0f组合仍在独立检查，production／新PR未交付，现场UNKNOWN释放HOLD保持。[当日接续](../records/2026-11-02-device-release-r1-review.md)。


2026-11-02 最新用户已明确放行全部待办，继续原验收及受限设备收尾；此前现场 UNKNOWN 释放 HOLD 不再作为暂停依据，合法条件未齐仍不释放。原始 UNKNOWN 保留。最终 0f0f 组合 Host306通过，但后端359中1项 prepare 拒绝，完整 gate失败，修复／独立复验／新组合及新 production、manifest、PR仍待。授权来源与失败后继见[最新继续执行记录](../records/2026-11-02-all-frontiers-resume-authorization.md)。云CI用户停用，ci_passed=false。

### 2026-11-02 范围收拢决定

用户同意作废长期 Device Lab 聊天范围。设备验证、预约、UNKNOWN 和物理验收责任保留给按需 Device Operator 与 039/05；不恢复长期聊天。 原有配置与失败证据保留。

2026-11-03 当前已发布增量：[PR12](https://github.com/JiyuShao/ESPocket-Private/pull/12)固定2f0baf8c8d944ece399a42415b895a7bbf50fd1c，自身check39c39通过，全新production build0e31原始0／cleanup_unknown=false、169产物与manifest再次核验；真实open／非draft身份已回读并pr-record关联4项待发布integration，云CI user_disabled／ci_passed=false，等待用户合并。Product594仍因正式SOURCE资源失败未接受、不在此head；原UNKNOWN、单missing例外待决定、设备未释放／未部署及原业务物理门槛保持。证据见[本日接续记录](../records/2026-11-03-controlled-release-and-shell-cleanup.md)。

## 用户取消（2026-11-07）

用户明确终止039协作体系建设，后续自行重建。本票按取消／退休关闭，不是交付或机制验收成功；原未通过清单不补勾，全部历史结果与失败保留。不再新增039机制开发、演练或修复。业务候选、设备数据安全与恢复由原业务票持有，不等待本票关闭，也不因取消释放未知预约。见[整体取消记录](../records/2026-11-07-user-cancelled-effort.md)。
