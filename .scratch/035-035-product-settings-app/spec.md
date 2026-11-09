# ESPocket 产品设置应用

Sequence: 035

Status: active

2026-11-08 当前检查结果：固定 `7406ae273da7fe1246e053d3a5abca3bc2462c21` 的代码／Host 分离检查真实 exit 0（25 项命令；Host 260 项、3 项 opt-in skip），真实 Product 五场景通过；这不包含 Markdown，也不证明该旧路径输入完成 Native 迁移。源码恢复已独立领取 `claim-bea5bf7ec45f4295ba1df2fcb179934c`，尚待固定交付、不同作者审查、唯一 writer 集成与新组合复验。远端 develop 与当前线存在分叉及跨领域冲突，PR 后继需先核对合法整合范围，不直接把当前结果标成最新 develop 或发布候选。

2026-11-08 当前执行输入校正：实际集成 `7406ae273da7fe1246e053d3a5abca3bc2462c21` 仍从旧 `firmware/components/espocket_settings` 编译，未加载本 Spec 要求的 Native 唯一入口。已在[04 原票](issues/04-settings-native-app-and-bluetooth-pairing.md)仅重新开放当前源码路径／注册／guard 恢复与 Host 复验；历史 `0f6658` 的通过和旧候选不迁移为当前通过。当前代码／Host 检查继续保留真实终态，不能提升为本功能闭环或新候选；当前 Owner／BLE 修复、版本宏、稳定 App ID 和用户数据边界必须保留。设备无新增操作授权，Markdown 待决输入与远端 develop 分叉分别处理。

2026-11-07：固定0f原七命令gate和normal production已通过，实际Release Candidate已冻结；[生产终态与候选记录](records/2026-11-07-current0f-release-candidate.md)保留manifest／独立复验和未验设备边界，不表示main晋升或原票关闭。

同日用户已批准一次性预约退役并保留未知；[初版独立复验与窄修复后继](records/2026-11-07-reservation-retirement-review.md)保留真实预算漏项FAIL，尚未执行退役，不把Host控制通过当作恢复成功。

自动审批要求直接授权后，[当前聊天用户已直接批准精确退役](records/2026-11-07-reservation-retirement-direct-approval.md)；同入口等待新鲜证据与正常审批，旧拒绝证明和UNKNOWN继续保留。

随后[实际退役raw0并释放operation](records/2026-11-07-reservation-retirement-result.md)，最终设置UNKNOWN／restore_ok=false。下一次完整基线条件调查独立接续，不自动开始设备读写或声明恢复成功。

[下一完整基线条件报告](records/2026-11-07-next-baseline-conditions.md)保持NOT_READY；[SFDP命令边界决定](records/2026-11-07-sfdp-boundary-decision.md)暂不准入新设备占用，仅继续离线支持与退出可行性补证。

[冻结版本官方资料核验](records/2026-11-07-official-rom-address-support.md)已静态确认标准ROM/no-stub路线不支持全32MiB寻址；不再以SFDP或相同短读尝试解锁该路径。物理器件与别名根因仍UNKNOWN，下一实际任务先需受支持读取及诚实退出方案的独立审查和精确范围决定。

下一次单任务的[固定技术事实](records/2026-11-07-standard-stub-technical.md)、[诚实闭包材料](records/2026-11-07-standard-stub-closure-feasibility.md)和[联合审查](records/2026-11-07-standard-stub-joint-review.md)已完成材料验证，仍NO_DEVICE_GO；[最终用户范围材料](records/2026-11-07-scope-decision-final.md)保留A／B、原五条件缺口、仅新任务的结束语义及全部UNKNOWN，等待一次直接范围决定，不借旧C授权。

2026-11-04：[04正式Native目录迁移与配对](issues/04-settings-native-app-and-bluetooth-pairing.md)累计876源码已通过完整220路径独立审查及新快照64项定向测试，限定源码接受，待串行进入同PR14。完整链接11场景、当前组合／production／manifest及真机配对／物理仍未验；[本轮证据](../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md)。
Blocked by: 无独立功能开发全局阻塞；设备基本正确性、数据／备份／回退和发布门槛仍由原票持有，性能优化与测量后置集中收尾。

## Problem Statement

managed_components 中的官方 Settings 副本不能承载 ESPocket 的产品设置需求，也不能直接修改。
设备需要一个由产品 System Owner 驱动的 Settings App，覆盖息屏、电源、设备身份、系统操作和
连接管理；否则设置页会继续显示演示值，且重启、恢复出厂和 BLE 配对没有统一入口。

## Solution

复制锁定的 ESP-Brookesia Settings 0.8.3 到产品 Native App `firmware/native_apps/settings`，
保留 System Core/GUI/Service contract，并通过 `ProductSettingsBridge` 接入 ESPocket System。
产品 Settings 负责页面和交互，System 负责真实状态、持久化和副作用；不修改
`firmware/managed_components`。此前 `firmware/components/espocket_settings` 的本地副本是过渡实现，
不能作为目标目录迁移已完成的依据。

## User Stories

1. 用户可以设置息屏时间，并在重启后保持设置。
2. 用户可以查看电池百分比、充电状态、电源来源、电压、VBUS 和充电器配置。
3. 用户可以看到真实板卡名称、编辑设备名称、查看关于本机、重启或恢复出厂。
4. 用户可以从明确的开发者选项入口开关 Developer mode，并管理 BLE 配对设备。

## Implementation Decisions

- Settings App 继续使用 ESP-Brookesia 的 JSON Screen/Flow 和 System Core 生命周期。
- 息屏和设备名称持久化在 `espocket.prod`；恢复出厂清除产品设置、应用设置、Wi-Fi 和开发者模式。
- BLE Remote 与 Settings 共用同一 HID Endpoint；BLE 操作通过 System bridge 转发。
- Debug 页面从 Developer options 的明确入口进入，移除旧的三击隐藏入口。

## Testing Decisions

- 当前云 PR checks 按用户决定 `disable-paid-pr-checks-20261029-01` 保持 `user_disabled`、`ci_passed=false`；不启用、不重跑或等待付款额度。本机测试、独立 review、完整组合、适用 production 构建、设备／物理验收及用户最终 merge 保持。见[决定与证据](../039-parallel-delivery/records/2026-10-29-disable-paid-pr-checks.md)。

- 必须通过 Settings 相关 host/resource checks、Markdown checks、Settings adapter tests 和 JSON 解析；全仓 host suite 的既有失败单独记录。
- Settings C++ 源文件使用 ESP32-S3 Xtensa 编译器逐个通过；完整 ESP-IDF build 状态单独记录，不能以 host checks 代替。

## Out of Scope

OTA、Files、SoftAP 配网和新的 Settings 扩展 API。蓝牙配对纳入本次迁移；完整固件 Build Candidate 和真机验收由后续授权的 02 承接。

## Tickets

- [01 — 产品 Settings App 与 P0/P1 功能](issues/01-product-settings-app.md)
- [02 — 产品 Settings 统一构建与静音设备验收](issues/02-unified-build-device-acceptance.md)
- [03 — 修复 Settings 长文本与标题布局](issues/03-settings-long-text-layout.md)
- [04 — 迁移 Settings Native App 并完成蓝牙配对](issues/04-settings-native-app-and-bluetooth-pairing.md)

## Further Notes

调研依据：[033 Settings 开源调研](../033-settings-open-source-research/spec.md)。
实现证据：[2026-10-18 实现与验证记录](records/2026-10-18-settings-app.md)。

## Resolution

产品 Settings 的本地源码、System bridge、页面资源和部分产品范围验证已有历史交付；原交付使用了错误的 `firmware/components/espocket_settings` 目录。
Native App 目录迁移及蓝牙配对的完整交付由 04 重新持有，完成前本 Effort 不关闭。

用户随后授权本会话接管统一烧录与测试，由 02 持有独立候选、静音设备证据及未验边界；01 的源码交付不作为完整构建或真机通过。

统一候选 `755e7277b` 已完整构建并部署；最终镜像的自动导航、Settings 安全操作与重启持久化、Launcher、五张表盘、八项 Native 和部分旧 App 有实际设备证据。布局缺陷、Weather 快照及偶发输入未解决，02 保持未关闭，物理和音频验收不继承自动结果。详见 [2026-10-18 统一接管记录](records/2026-10-18-launcher-unified-integration.md)。代码未提交。


2026-11-04 当前生产后继：原版本宏失败已由53132窄修复，经独立审查／SOURCE回归接受并串行至a9c9；完整新组合、production/manifest和设备／物理仍开放，当前存储回收前置按用户持续自主授权执行。见[本轮记录](../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md#settings-生产版本宏修复独立接受与新组合)，不将旧V7或目标单对象通过提升为新候选通过。

2026-11-07 用户优先级（Tech Lead转交）：“性能问题不要阻塞开发，最后解决”“告诉 main，让 main 加快进度吧”。启动耗时、Loading流畅度、Water／页面帧率和性能比较保留到集中收尾，不作其他已授权独立功能前置；崩溃、死锁、数据完整性及基本功能正确性继续处理，单串口、当前候选、备份／读回／回退门槛保持。Weather04／05／06／09已解除对03整票设备／性能关闭的等待，仅复用已接受的03源码前置；04→05→06共享代码串行，09独立资源任务按容量补位。

2026-11-07 039协作体系已由用户取消／退休；本业务不等待039机制开发、演练、自动接续或整体验收。既有业务源码、失败记录和验收条件保留，继续按实际功能依赖、当前完整检查／production候选、唯一设备数据备份／读回／回退与基本正确性推进。性能优化／测量集中收尾，不阻塞独立功能开发。

2026-11-07 新单次备份方案的最终范围材料已在root执行聊天发出一次直接问题，固定SHA256 `f31185aab0a61ad21e4386b487d7dc8c530da80060be144a21f61059357fad37`，当前尚无该问题的用户答复。旧gen11精确退役批准及实际9fd回执已落实，不因新方案重问或重用旧C授权。新范围NO_DEVICE_GO；未创建新预约、代次、token、可运行入口或触设备。源功能／PR线独立推进，不把等待当授权。

2026-11-07 GOAL-D7B1逐项完成审计通过：littlefs缺失输入／独立复验、固定0f原七命令、正常production与closure冻结候选均由实际记录及文件哈希证明，见[完成审计](records/2026-11-07-d7b1-goal-completion-audit.md)。未重跑长检查，未变更旧immutable记录；设备独立采集决定继续等待。

2026-11-07 当前root用户已直接批准最终f31185aa单次备份方案；固定新task stub-backup-once-20261107-f31185aa，先实施及独立复验／实际前检，尚无新设备预约或Device GO。旧“等待该问题答复”阶段由此实际决定接续，不回填旧材料。范围及并行准备见[直接批准与单任务绑定](records/2026-11-07-single-backup-direct-approval.md)。

2026-11-07 原chat已恢复实际工具执行，沿原两项operation接续；旧进程清理因当前沙箱不可见保持UNKNOWN／占用，独立新目录只读前检已启动。单次批准仍有效，未新预约、无Device GO。见[执行恢复及保留条件](records/2026-11-07-original-chat-execution-recovery.md)。
本轮 finish action 对账与首个 Host 后继见[2026-11-08 finish action accounting](records/2026-11-08-finish-action-accounting.md)。
ROM-entry 离线后继、板级 BOOT/PWR 事实与一次性人工准备边界见[2026-11-08 ROM-entry offline follow-up](records/2026-11-08-rom-entry-offline-followup.md)。
精确 Waveshare 1.75C 官方产品页、资源页、FAQ 的 ROM/download mode 与电池边界见[2026-11-08 官方资料核验](records/2026-11-08-official-waveshare-rom-entry-research.md)。
本次受限 query-only 入口拒绝与固定 runner 复用核对见[query-only retry 结果](records/2026-11-08-query-only-retry-result.md)及[固定 runner 后继结果](records/2026-11-08-query-only-fixed-runner-result.md)；设备仍 recovery/UNKNOWN，未执行物理动作。
正确冻结 v2 后的唯一实际尝试及 ASCII boot-log 失败见[query-only frozen v2 结果](records/2026-11-08-query-only-frozen-v2-result.md)；未获得有效 ROM，未发送 20B query。
完全断电后恢复、固定 ESP-IDF Python 预检与后继 query-only attempt 见[固定 Python query 结果](records/2026-11-08-power-cycle-fixed-python-query-result.md)；仍未获得有效 ROM，设备保留 recovery/UNKNOWN。
attempt-3b5745e9 后的 019/023/028/035/041 Host frontier 重算见[frontier recheck](records/2026-11-08-frontier-recheck.md)；无 ready=true 且依赖满足的独立 Host 任务，未派发新 claim。

## 2026-11-08 执行记录索引

本日新增的设备准入、恢复、端口、机制修复和 Orchestrator 现场记录统一由本 Spec 索引；设备仍保持 recovery/UNKNOWN，以下记录不构成新的物理授权：

- [快速设备检查 08](records/2026-11-08-quick-device-check-08.md)
- [新端口检查 09](records/2026-11-08-new-port-check-09.md)
- [新端口 ROM 阻断 10](records/2026-11-08-new-port-rom-blocked-10.md)
- [机制修复准入 11](records/2026-11-08-mechanism-fix-admission-11.md)
- [设备连接复核](records/2026-11-08-device-connected-recheck.md)
- [断电查询结果](records/2026-11-08-power-cycle-query-result.md)
- [固定 Python 查询结果](records/2026-11-08-power-cycle-fixed-python-query-result.md)
- [固定 runner 后继结果](records/2026-11-08-query-only-fixed-runner-result.md)
- [query-only 重试结果](records/2026-11-08-query-only-retry-result.md)
- [冻结 v2 query-only 结果](records/2026-11-08-query-only-frozen-v2-result.md)
- [query-only reopen 阻断](records/2026-11-08-query-only-reopen-blocked.md)
- [保留 command closure 契约缺口](records/2026-11-08-retained-closure-contract-gap.md)
- [ROM-entry 离线后继](records/2026-11-08-rom-entry-offline-followup.md)
- [Waveshare ROM 资料核验](records/2026-11-08-official-waveshare-rom-entry-research.md)
- [完成动作对账](records/2026-11-08-finish-action-accounting.md)
- [frontier 重算](records/2026-11-08-frontier-recheck.md)
- [实际修复 13](records/2026-11-08-actual-repair-13.md)
- [恢复集成 14](records/2026-11-08-resume-integrate-14.md)
- [机制修复基线归属](records/2026-11-08-mechanism-fix-baseline-ownership.md)
- [一次性准入决定 11（Markdown）](records/2026-11-08-admission-decision-11.md)
- [文档基线修复与检查回执 15](records/2026-11-08-docs-baseline-15.md)
- [隔离 provenance 提交、独立审查与设备三栏回执 18-20](records/2026-11-08-provenance-review-device-gate-18-20.md)


2026-11-08 当前源码恢复进展：035/04 的 Native 唯一入口恢复固定240366a已独立审查／正式SOURCE接受，并由唯一writer集成e1d7978；其自身25条代码/Host命令全0（Host260、3显式opt-in skips），原Native真实CMake/staging补证2项0skip、完整Product五场景12命令全0。原票记录精确不可变交付／集成与日志摘要。Markdown完整门禁仍按用户选择等待较小闭包，production／RC／设备未通过。035/02 同gen12一次受管security查询已获得真实20B，但因字符串化dict与结构化identity不匹配被严格后端记FAIL；用户仅重新授权离线身份修复／独立审查，设备已停止、不再查询／备份／刷写，原失败和UNKNOWN保留。

[全局执行板修复收件](records/2026-11-09-global-board-repair-receipt.md)保存本机原生交接事实与后续机制归属。
