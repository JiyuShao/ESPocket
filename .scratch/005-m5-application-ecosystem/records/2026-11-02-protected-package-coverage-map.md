# 受保护包与运行实例覆盖对账

本轮只读核对已接受 `46b0f2d453bf4de7210e214be864cea28df05015` 与待正式接受的 `608795037ae2d35573d3b832be5072b0542a8af1`，不从旧 unchecked 推断缺实现，不把候选 review 记成接受。

## 已有证明与真实缺口

旧 858a 矩阵 28 项已逐项重算。完整原始对账 `/private/tmp/espocket-owner-next-coverage-map-20261102/report.json` SHA-256 `5e65aaab88c4b49e871ba1078bfd72823d2461f1d95424d159502ba225affcf5`；父复验 185 份保留输入哈希和 41 个精确源码行锚，真实 native/OS 闭合后结束同一账本的只读预约，未运行测试或修改产品实现。

| 边界 | 当前证据 | 仍需证明 |
|---|---|---|
| seal/KV、旧记录、失效、普通 data/cache/files | 已接受的实际 Core package/validation 与 Storage 回调，含 seal/key 故障、真实磁盘失败 | 物理断电/重启持久性独立；不重复已有 Host 故障矩阵 |
| 正向发行签名 | 三个完整 Core TU，锁定 PSA RSA-PSS，官方 packager 包正例与六负例 | 不提升为实际安装事务或设备通过 |
| 排队 Context、Runtime token | 实际 ServiceBase/Scheduler 与 Runtime/HostBridge/FunctionBridge 回归已交付 PR10 | live Core update/developer-off/uninstall 的资源组合仍需串联 |
| 旧 GUI 事件跨 Running Instance | 固定 608 作者与独立归档均证明旧实例事件拒绝，两种 preload 新实例正控有效 | 正式源码检查、接受、串行组合、新 production 与 PR10 是后继；不借此关闭性能条件 |
| protected recovery→discovery | 各自组件与 pending seal 拒绝已有测试 | 三个完整 package_scan/package/package_validation TU 在同一真实保护上下文中的顺序、故障及注册效果尚缺组合证明 |
| Settings 开发者关闭 | 实际链路已定位：Settings handler→产品 bridge→DeveloperMode 保存/原子发布→既有产品轮询/tick→Core enforce | setter 与 stop 的替身测试尚未证明 live Runtime/GUI/Promise/队列撤销；不静默改成立即同步 enforce 或新增订阅 |

## 可执行后继

已提出最窄 test-only 后继：从已接受 46b 新增 `firmware/test/host/test_core_package_recovery_discovery.py`，编译完整且哈希核验的 package_scan.cpp、package.cpp、package_validation.cpp，实际执行保护、恢复和发现。注册是可观察协作者，不能声称实际 Runtime install/start 或完整 System::init。

四组条件为：恢复有效旧备份先于一次正确注册；恢复 rename/remove 失败时零注册且备份仍可恢复，解除故障后新 attempt 正确恢复；已提交新版本先清理旧备份再注册；未提交孤儿/安装残留清理后仅发现稳定包。用真实 Storage effect trace、注册时目录/版本/私有数据与任务内跳过恢复的负控验证，不能只检查源码顺序或替代恢复函数。此后继不需要新公开 API 决策，但仍须正常准入与独立 review、正式检查和组合交付。

live Runtime/Settings 后继须基于正式接受的实例修复组合，复用完整真实闭包并扩展磁盘/受保护 mutation 协作者，分别验证 update、开发者关闭轮询和 uninstall；不得把 fake stop/unload/setter 当该链路通过。真实 Runtime/USB caller→Storage、物理 reboot/powerloss、NVS 和性能仍分开记录。

019/01 的只读核对还列出八处 Core init 实际分配表达式；现有 16/19 个失败边界、替身 Scheduler/GUI 和 stop 结果片段不能证明真实分配失败或 callback 竞争。最窄独立前置是 GUI 获得后的 RuntimeFunctionBridge 分配失败，随后再扩展其余点与真实 callback/GUI drain。019/02 的原依赖及真机资源/重启条件不解除。

## 固定候选交付位置

608 作者报告 SHA-256 `654cfca6ac36f0b451773ebb7164e3d2fd2b89d0b492ae0fc0fe92154a4411d9`，交接 metadata SHA-256 `4d278ff6ade246c1b3abe6c7234cb24ee9ae287cd658d7f1dd756d44d8dd45d5`；761 discovered、3 个既有 skip、完整检查 raw0。独立 review SHA-256 `c2110a92c8d249c19f1b7ec5f7938783d208265cad830a3294956b21b069dc00`，新归档 staging 38、canonical 1/174.513s、related 4/7.360s 全部 raw0/0skip，两轴无 actionable findings。父核对作者 67 产物、13 源文件和独立 41 保留引用及真实进程闭合后，先登记 delivery-f8b404 再释放作者。

当前正式源快照在途，仍未将其记为接受或组合通过。云 CI 保持 user_disabled、ci_passed=false；设备 UNKNOWN、最终设置恢复、hello/自动功能/物理验收及用户 merge 均保留。

## 恢复／发现组合的固定交付

同回合后继已固定为 `433ac306ad2ae2aef8db929bad5ccab319ab5173`，基线仍为已接受 46b，仅新增 `test_core_package_recovery_discovery.py`，不依赖待接受的 608。三个声明命令实际 exit 0；定向一项测试执行四类状态和故障后的独立复制重试，五次正向运行通过；四个跳过恢复的任务内 mutant 均因业务断言失败。实际注册仍是观察 seam，不提升为完整 System::init／Runtime 安装、RSA 或设备证明。

作者报告 `/private/tmp/espocket-protected-recovery-discovery-final-20261102/report.json` SHA-256 `c9477f994dd6a93c3e0d08e3ab636e0df7a92c732114e35352d56d4105b4eb6a`；交付 metadata SHA-256 `16c852ac80129c164d7d6829fb5fb68c649c3fb52599caa25205a3395170c28c`。父协调者核验 422 份保留产物、实际固定 HEAD／范围／干净状态、native completed／idle 与完整进程审计后，先登记 `delivery-5ea2fe148df04fb5b55f8ed1376246b2`，再合法释放作者。原始夹具／编译失败保留，没有据此声称产品失败或全量通过。

独立审查 `claim-f1d0df331f6f4393b74fbdf11aa60cb7` 已通过实际 cwd／HEAD／branch／clean probe 和原生 bind，收到 GO 后在独立精确归档执行两轴审查与定向复验；其结论、正式源检查、唯一串行集成和当前组合检查仍是后继。固定 608 的既有正式检查 `check-e90167f75d1347fc8b33f10981b6e2a8` 同时继续，尚未收到最终退出码，没有重复启动。

## 正式源通过与后继集成

608 的原 runner 已真实 completed／exit 0。`check-e90167f75d1347fc8b33f10981b6e2a8` 五命令均 raw0、cleanup_unknown=false，不可变记录 SHA-256 `108b35fe03413c725724f16363907ca47f02abacfa1f8693c02e38178b178a79`；父级核验五份日志。完整检查顶层 761 发现、758 执行、3 既有 skip；Host 内 15 项负控子测试不重复计数。父级第一次日志复核脚本误读 commands 的 argv 列表而报 TypeError，失败保留；改读 results 后逐份 hash 验证通过，没有将复核错误当作测试结果。

该交付已沿既有独立 reviewer 身份正式接受。唯一原生 writer 后续集成为 `integration-418f055d87e54b1bbc24f9e672238682`，组合 `3c26a0a4035ac3d8c06dbb5c1fc77854202f7a7b`、tree `a738f78161fe92c30716664de0f7ad1882247487`，parents 为 46b 与 608。父级核验 53 份产物、实际 HEAD／干净状态、native completed／idle 和完整进程闭包后正常释放 writer。配置 17、profile 2、pristine 81／26,104 文件保持原 hash，完整 f3bb65ce95242b479cb80d355614d638e6bc935b ancestry 成立；缩写歧义和网络沙箱失败保留，均未替代正式输入。

433 的独立报告 `/private/tmp/espocket-protected-recovery-independent-review-20261102/review.json` SHA-256 `9cd39d7484a5544d78224afe6b3f6e8a0cc6370c5aca470ac7e58bc6533bc4a9`：两轴无 actionable findings，定向 1／18.541s／0skip、原准备命令的新 attempt 及 diff checks 均 raw0。首次 DNS raw1 保留；父级仅允许同一锁定版本官方只读参考，实际 jason-mao/av_processor 0.6.6 的 1,650 文件与本地严格一致，未修改准备脚本或放宽校验。真实故障只覆盖 rename，一条 recovery fault 条件不扩大声称 remove 故障矩阵。父核验 19 份产物及 native／OS 闭包后释放 reviewer。

433 的正式独立源码检查 `check-92289b92cda64be9adc4524e528e2b13` 已实际启动，session 7705，包含 prepare、定向测试、完整 scripts/check.py 和 diff；尚未收到最终结果。其接受和后继串行合并、最终当前组合检查、新 production 与同 PR10 更新继续；不把中间 3c26 当作已完成组合或新候选。


## 433 正式通过与最终组合接续

433 的原 session 7705 实际结束 raw exit 0。`check-92289b92cda64be9adc4524e528e2b13` 四命令及完整 761 项／3 个既有 skip 通过，record SHA-256 `72d77fb1a945be7b42b40c8d976cb3ed989188bbc61f8728a28d3887b0750096` 和各日志 hash 经父级复核。沿同一独立 reviewer 身份接受后，唯一原生 writer 的 `integration-4bcebf9af5014184b0473bc3c841ffe5` 形成 `5704dd817fcc04b673fc3e12b1e5609fc5d4dcbb`，真实 parents 为 3c26 和 433，tree `2e0af5eca410a654cec877ff70aef2fd7befe507`。父核验 53 产物、实际 HEAD／clean、native completed／idle 和 OS 无后代后释放 writer；没有借源分支通过替代组合门槛。

该完整组合自己的 `check-af28fb63352645fd830c5b58dc6b30ef` 仍在原 session 69378 运行，SDK prepare 已完成、统一检查健康在途，尚无最终退出码。配置 17／profile 2 及 pristine 81 个组件／26,104 文件已再次逐 hash 核验，f3bb 完整 ancestry 成立；只准备 freeze 输入，未提前冻结或构建。PR10 远端仍为 46b、open／非 draft，更新待组合检查和 production。sandbox DNS 失败保留，项目 REST 入口的只读获准重试成功；未查询／运行收费 CI。


## 最终组合通过与 production 接续

当前 5704 的原 session69378 已实际 raw0，`check-af28fb63352645fd830c5b58dc6b30ef` 的 prepare／完整检查／diff 三命令及各 log hash 均经父复核。record SHA-256 `b5a8dd224a32a3947cc614e4db99b8ce89b1df5ae3ea848025cbfb58881cd7bc`，full log SHA-256 `ed2644bf792754b5f0378f8254c66fbab1239caace680ee21e7dc639f71af934`；762 发现／759 执行／3 既有 skip，Host 内另起的 15 项负控不重复计数。

冻结 batch-49fa366bdf6645929e2c807936be14c6 后，首个新 production 在 ENOSPC 后实际 raw1，结果记录未完成；没有有效候选，原不完整 workspace 与日志保留。父实际 ps 核验停止、沿既有 finish-operation 收尾，再以逐文件 hash 相同且有保留原件的 completed-check ignored registry 副本回收约 8.38 GB；所有版本化源码、records／logs、native input+prepared attempts、候选和设备备份均未删。恢复前实际空间／上一 production 约5GB占用与有界回收证据见[本轮执行记录](../../039-parallel-delivery/records/2026-11-02-execution-frontier-and-device-diagnostics.md)。

同一冻结批次的全新 `/private/tmp/espocket-production-core-running-instance-20261102-fresh-2`、`build-c0adc8a9ea8c4da2a9ab749ea9bb5494`、operation-e197a528df52432dab2edb3966860f09 已实际进入单线程编译，原 session33386 持续跟进；不复用不完整 fresh-1。尚未报告 production／manifest、PR10新head或设备通过。019/01 的516a真实System::init分配proof是独立后继，不能挪用为本批已接受条件。


### 5704 production 与同一 PR10 交付（23:43 UTC）

原session33386已实际raw0，build-c0adc8a9ea8c4da2a9ab749ea9bb5494为built_candidate／production／cleanup_unknown=false，绑定固定5704和batch49fa。父核验immutable record SHA-256 `f51757f7040d5c93d0609fde598665ab238b58ab2407e80a1068c41cf6ff569e`、完整log SHA-256 `d2b01d939da20398b72223e9612302f22dc95fa5b770c149ab573d6492d3123b`，并沿既有candidate_manifest核验167产物、flash map／ELF／完整输入指纹与冻结sdkconfig.original。manifest SHA-256 `69e0a29579d0177cd591c4ae357593fb22b5294dfa11a8b691768930a76d0678`，fingerprint `7da5b628af7a29e8488bf2615d4ed7e3c424d123e175a7ff3bbdfe40becaf1f9`，espocket.bin SHA-256 `0821e2f8e66bc609e1de679efeb1d528e09cf725a4b4d731b0857a905d125296`。原ENOSPC attempt、空日志和不完整fresh-1保留；没有复用为成功候选。

新鲜REST核对同PR10的批次marker00510-trust-owner-20261102／develop858a／旧head46b、clean5704及FF祖先后，普通push raw0，再经scripts/github_api.py受保护更新同一PR标题和正文。实际observe确认open／非draft／精确head5704、base858a，control pr-record已关联fa5e、09a、22887、418f和4bce五个integration。PR11同时只读刷新仍为open／ready／7b6并登记。云CI继续user_disabled／ci_passed=false，未启动、重跑、等待付款或merge。新候选未部署，hello／自动功能／性能与250ms／物理／最终数据设置恢复和合法lease释放保持分别未验；整票不关闭。

构建预算正常释放后，原019/01后继已在独立4cab基线worktree正常领取claim-eb5a0de1176646518e230fe1c502f9eb，原medium Owner实际probe／turn01a1997b／control bind raw0后GO。scope仍为real_core_init_allocation fixture和driver，保留516a断言，证明剩余七个真实allocator边界及可行的callback／GUI调度竞争；若出现产品红灯，先固定因果交付，再由父重排产品scope。仅复制逐hash声明native输入／crypto，明确与正式全量prepare区分；不借旧fixture或硬件替身通过整票。4cab自身完整组合原session11007同时继续，未被源通过替代，尚未到合法退出点。
