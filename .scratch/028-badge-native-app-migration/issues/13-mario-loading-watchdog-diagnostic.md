# 13 — Mario Loading 看门狗限定诊断

**Status:** ready-for-agent
**Blocked by:** 固定11bd诊断源码、六命令完整门禁、fresh2 production及独立候选复验已完成；剩余目标仪表开销／actualBlocked因果、Loading终态与动画时钟、设备／物理证据。需要新任务备份及安全退出范围获批；性能测量后置，不重建已验候选或借正常0f当诊断镜像。

## Scope

沿用户当前 Mario Loading 不消失／不转反馈及 `release-after-v7-pass-20261104-01` 授权，只诊断 generation 5 已捕获的 CPU1／SvcNES0 task_wdt：核对安装镜像 dfe600f18 的固定源码、符号化回溯，与当前 1c7d 的实际差异，产出受限可验证修复契约。原 [12](12-super-mario-nes.md) 的迁移完成决定和物理／玩法边界保留，不重开整项迁移；不加入当前 1c7d 发布批次。

## Acceptance Criteria

- [ ] 固定安装 ELF／源码及当前代码身份，解释真实 watchdog 调用链和任务／周期／让步边界；区分假设与已证因果。
- [ ] 使用最小离线复现或现有测试给出可验证因果；没有因果证据不能直接刷写或无变化重试。
- [ ] 返回固定诊断、受限源码修复路径及原覆盖保留方案，交父协调者安排独立实现／审查／组合。
- [ ] Loading 终态、动画时钟、panel／物理显示和流畅度分别保留，不能以 NES 内部或 USB 截图吞吐替代。

## Current evidence

Mario attempt `device-attempt-0857b01e0d4646d987218053d1049d8f` 真实失败；符号化 `/private/tmp/espocket-cycle3-mario-watchdog-symbolization-20261104.json`，完整证据 `/private/tmp/espocket-user-bugs-cycle3-v2-20261104`。generation 5 已成功恢复并合法释放；本票仅离线诊断，不占串口。


## 2026-11-04 离线诊断结果

原生 worker 已终态、领取合法释放；固定 dfe/current1c7d 的 Mario、NES／lib_utils／Boost 输入逐文件一致，6 项既有离线测试通过（0 skip），ELF 独立符号化成功。CPU1 IDLE1 watchdog 与运行中的 SvcNES0 已确认；单次回溯不能证明持续占用。调度器已有1ms阻塞，1000Hz下不支持零tick延迟解释，未选择任意yield／watchdog禁用修复。具体因果仍需target dispatch／frame／block／Idle progress低开销测量，证据与可证伪后继见 `/private/tmp/espocket-mario-watchdog-offline-evidence-20261104/report.md`。原MarioFAIL保持，Loading／panel／物理NOT_RUN；限定target诊断准备仍是后继，不因六项测试绿灯关闭。


## 2026-11-04 仪表修复复验

首版仪表438568a独立审查确认两个目标编译缺陷，原交付及拒绝保留。后继固定 `b30ae44df52e62cf1b0eb3095c9074667e8084db` 已登记 `delivery-64fdd4e33acb48a5a0caaa7c5667fc05`，作者执行10项窄Host测试及真实目标三模式编译／可重定位链接；尚未接受。不同原生身份的独立审查 `claim-3f08280fed0f48d8aa716b0f88519e7a` 已在独立目录实际绑定并开始复验。源码审查、正式检查、最终固件ELF／map、目标运行开销与因果采集分别取证；actualBlocked仍NOT_CAPTURED，原设备FAIL和Loading／物理门槛不变。仪表不进入当前a9c9产品批次。见[当日执行记录](../../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md)。


### 2026-11-04 12:54 UTC 离线仪表源码接受

固定b30ae44／tree0ca844的不同作者review报告 SHA `d47216fab725ac2332fa643ef422f078c32dcacbcf562ba465f279649e9378eb` 已通过目标9编译／3可重定位链接、Host10和并发探针。正式sourcecheck原3f7因新snapshot缺ignoredNES而失败；父改准备输入，以manifest对canonical与同一新snapshot逐文件核对129文件，保留原全部4＋6测试，`check-b9aaac51fc65428b848f55edd2fe67d4` raw0，所有日志重新复哈希，record SHA `2a289cfb223abb4bc43d5c6c738b6d740a92f60dc795d0991e6304949f823c77`。独立review-d94b545d7f0846a19646a89913f9b6aa已accepted。

这只接受离线诊断准备；最终ELF／map／目标开销／故障捕获／物理仍NOT_RUN，actualBlocked仍NOT_CAPTURED，不进冻结产品a9c9/batch35f5。下一步为独立诊断组合／完整检查／测试镜像构建与开销验证，设备预约仍按唯一入口；原P1拒绝、环境失败、容量准入拒绝均保留。


### 2026-11-04 18:24 UTC 九路径累计采用正式接受

固定08b→`efd86d516ca1b2188b1b495ee4042cd12a60e79d` 完整九路径，含CMake/App接线，与原accepted b30逐字相同、全diff等原a9c9→b30。交付 `delivery-563639c0efdd4888a522e775e7d93544`；不同作者native01a1a7c4独立Standards/Spec无新阻断、原4+6测试/guard关source+symbols/负控制通过。正式 `check-456cd531547b42d3912d3a2680ee9209` 四命令raw0、NES129/libutils217 source/snapshot逐文件校验，父核immutable4f230b26和原日志后 `review-1377dbda0e6044d0b66840fa129578d8` 接受。作者/review/check预约均合法released。

仅接受离线诊断累计采用；本线独立组合/完整check/当前target/最终ELF/map/目标开销/actualBlocked/Loading终态动画及物理仍待，不加入或阻塞BLE产品切片。原WDT设备FAIL保持；原time-wrapper raw1、snapshot输入失败与后继修复不覆盖。


### 2026-11-05 当前目标准备元数据修复

9a7独立诊断组合的真实target准备发现单项 lib_utils patched_files 声明过期，217原始输入和六patch正确，声明等旧五patch输出；零编译／零链接，报告5a0f94bf/raw1保持，不能忽略后称target通过。两路径修复539b8a7c912ce5026325fda84c1fe6e4eb629acd已固定并登记delivery-39fab4fe75024f10a9d1aaebdbbeddb3，真实新回归旧声明红、现217全输出绿，原trace4＋原NES6覆盖保留，现共11测试／0skip。父复哈希278证据、clean和实际ps后合法释放作者；独立审查、正式源check、当前组合／target重新验证仍为后继。未新增验收例外，最终ELF/map／开销／actualBlocked／Loading和物理仍未验。


2026-11-05 独立Standards/Spec审查已PASS，原trace4和三旧NES模块覆盖完整保留，现11／0skip，旧hash负控制raw1／当前raw0，291引用及45精确PID父核。报告 `/private/tmp/espocket-mario-manifest-independent-review-evidence-20261105/report.json` SHA `e0dd592203d1edf8a0a391c9befa839cc9034d912bd423aa422ff6dfdd340da9`；review claim47c934标准released。正式sourcecheck被真实磁盘准入拒绝，未创建attempt／0tests，报告6fe21fd6；不能记作源码失败或正式通过。已授权固定terminal452旧ignored SDK副本已复用逐成员hash／mode重验归档后清理，operation1d412标准released；BLE完整检查并行增长后余量仍不足新1024MiB正式检查，保留既有拒绝，等待当前完整门禁收束或继续已授权容量恢复后才准入。未改变原验收或旧失败。

### 2026-11-05 当前组合目标前置及草稿交付

容量恢复后正式sourcecheck-a377dabe64bc4875be408a7f467ebc0c四原命令raw0、11测试／0skip、NES129与utils217完整来源库存核验，review-efe227b9d4bf4507bb2fc15c2ac9dc32接受。唯一integration-4fd6df76ae3e4e0e938ad65b2289569d固定0c0ef775b05fb7f31b77a69b198fc2cd66a546a9，真实9a7/539双亲、tree8ede8等接受来源、clean。

本固定current的累计target前置已通过：前序attempt2九编译和y/zero两次可重定位链接，本次completion-3只补absent链接及三模式symbols／atomic ABI比较，未重复编译。九objects、.d、response、配置及1615实际输入fresh rehash无漂移，未产生新atomic运行时helper；不能写成单attempt全部raw0。report SHA `039344b502b6f509ee0ef50995e637517bcf741c7ae637a8566b612c7ac907ff`，manifest709b9d59、metadata c96da8d4，父89refs／源码／freshps闭包核验后claim5a8标准delivered/released。此前错误specs/raw1、256MiB超限wrapper120/child-9及本次pre-link KeyError/raw1全部保留。

已实际发布并attach草稿 [PR #17](https://github.com/JiyuShao/ESPocket-Private/pull/17)，完整head0c0／base develop bd285d，fresh身份pr-record关联当前与9a7两integration。云CI user_disabled／ci_passed=false，用户最终merge保留；当前自有完整check、最终ELF/map、目标开销、actualBlocked、Loading终态／动画和物理仍待。草稿交付不关闭这些条件，也不加入BLE产品候选。


2026-11-05 14:12：Water6cc真实configure首次raw1，原因是薄runner遗漏实际managedPGID及HOME；未build／stage／消费case，原失败保持且operation已父核释放。新受限入口修复13真实控制通过，父110refs及49身份／19组闭包核对后交不同作者operation4d553独立复验；通过后各自新Product构建与freshcase，再保持原Water9／Mario6完整门禁。未借941 binary或把专项绿灯当本票完整通过；BLE短闭环不等待本票。详见039当日日期record。
2026-11-05 15:00：共用薄runner的扫描删除竞态与stdout背压修复已不同作者33＋2控制独立接受，仅运行器准备通过；Mario0c0各自新Product attempt3尚未执行，原6命令完整gate／production／Loading终态和动画时钟／设备／物理仍待。当前Water真实Product前置独立推进，不借941二进制或以Water通过代替本票，详见039当日执行记录15:00。


2026-11-05 15:40：当前0c0实际Product attempt3原生0，861新TU／894配置／新binaryfc84b415，原同对象3+3／8samples通过；父1714typed refs和fresh2398身份／8组闭包后释放作者，已实际补位不同作者operationeeab1d0c。原6命令完整gate／当前target最终ELF/map／Loading终态动画时钟／目标开销与actualBlocked、设备／物理仍待；unused gatecase未消费，不以作者前置通过代替完整验收。详见039日期记录15:40。


### 2026-11-05 21:03 — 当前完整门禁失败恢复

当前发布 head 仍为 `0c0ef775b05fb7f31b77a69b198fc2cd66a546a9`，完整六命令 `check-77d8c011fd5f4de5886ae2bd4bb189c0` 失败保留；旧 Product gate case 已消费，环境字节绑定、trace 输出复用、scheduler source inventory 与 Settings 非空输出分别需要恢复。不同作者报告 `b61b55dd` 不构成通过。新鲜隔离输出的旧9a7诊断短验4项已通过，但不借作当前0c0完整门禁。现正用固定0c0原861TU fresh-build/provenance准备全新独立 case／receipt／输出与六命令绑定，未重跑 binary／完整门禁；准备完成后须独立复核与正式新attempt。PR17身份已新鲜读回并登记；云CI继续user_disabled／ci_passed=false，最终镜像／Loading时钟／actualBlocked／物理条件保持未验。详见[本轮执行记录](../../039-parallel-delivery/records/2026-11-05-orchestrator-cycle.md)。

2026-11-05 21:34 当前后继：三行scheduler测试提取修复7c674f7已真实不同作者窄复验和正式source checkfe201（4tests／0skip）接受，唯一串行集成至11bd45e/tree13ae。真实nativeUUID由app read_thread原生活动映射取得，现有control bind实际接通，无新增后端或伪造身份；旧未绑定delivery和sandbox失败保留。新组合自身六命令输入绑定／独立case接受／完整gate继续推进，原861TU binary仅在完整编译输入等价证明后复用。未宣称完整gate、target因果、production、Loading物理或设备通过。详见[本日执行记录](../../039-parallel-delivery/records/2026-11-05-orchestrator-cycle.md)。

2026-11-05 后继：保留原断言的三行scheduler提取修复经正式check-fe201f45/独立review-fe8033后集成11bd45e5（integration0cb42），PR17已实际更新该head并保持draft。新固定绑定cec8c222由不同作者复验中；自身完整六命令、production、Loading终态/时钟与物理门槛仍待，不借来源窄测升级。

2026-11-05 23:15：当前11bd自身六命令checkd26f已真实全部raw0（Host369／0skip），父复哈希并按现有API接续旧9a7。目标production尚未构建：固定前置a18d实际完成检查分支暴露worktree字段错误，父新薄继任仅改source_worktree并真实no-exec验证，待不同作者复验再freeze；不借Hostbinary当目标镜像。WDT原失败、actualBlocked、Loading终态／动画、设备／物理门槛不变，证据见[日期记录](../../039-parallel-delivery/records/2026-11-05-orchestrator-cycle.md)。


2026-11-06 00:00：当前11bd六命令完整checkd26f真实PASS保持；ROOT单字段source_worktree修复已不同作者49e9 READY并父核133refs／fresh3PID闭包，实际batch64e7冻结0。首次全新目标production build-26fc3e85c8ff4b64b38300a384f93cee在IDF configure因psutil sysctl受sandbox拒绝而原始1，尚无最终ELF／manifest；record SHAa745dbfa，cleanup_unknown=false且op5c56released。原workspace／日志保留，不同作者正准备同source／gate／batch／config的fresh2受控权限入口，保留全部输入／预算，不改IDF行为／不跳componentmanager／不重跑已通过完整产品gate；PR17仍draft。Loading／actualBlocked／动画／真机250ms与物理边界保持。


### 2026-11-06 — 收取 fresh2 当前 production 及候选复验

只读恢复核对确认 fresh2 已完成，不能按旧“待准备”文字再次构建。固定 `11bd45e534fed5379e47ec43a570c37c4a8db681`／tree `13ae06cf2e848f51ef0b515fc10dceb9e49bbfe0`、batch `64e7a1dee61e48c480742cc55c68b454` 的 `build-349f00cb89f04a00b09ccb8bda74a1d3` 已真实 raw0／`built_candidate`／`cleanup_unknown=false`。本轮不同作者 `claim-640f381e25214ba69cc8f11edf0e8c11` 对不可变 build、当前六命令 checkd26f、175 项候选产物、manifest、构建日志及原配置／冻结配置逐项重哈希匹配，并核对实际执行 backend 与 11bd worktree 的 `closed_slice` 硬门禁加载；未重跑已通过的 369 项检查或构建。报告 `/private/tmp/espocket-current-mario-production-prep-review-20261106/report.json`，SHA256 `1c5cf7374d8f37a763e52d264895aee71d6c3897a9e2031a93ba8f0b0ba90f28`。

原 build26fc 的 sysctl sandbox 失败保留；上述只接收固定诊断候选身份与构建事实，不扩大为可交互产品发布或设备通过。目标仪表开销、actualBlocked 因果、Loading 终态／动画时钟及真机／物理条件继续未验。唯一设备 operation `operation-5de789ebd4444feca0175f29a0de5db4` 仍 held/stale，未知占用不释放；云 CI 保持 `user_disabled / ci_passed=false`。

2026-11-07 当前前沿核对：上述已完成软件证据继续保留，不因解析到ready-for-agent重派。原所有验收checkbox不变，未通过项不升级。旧gen11预约已由用户直接批准的精确退役回执9fd679823118735aefaea278ee6da0ac8193bab4e2b24aed3250a56df601a728真实released，final_settings=UNKNOWN／restore_ok=false；不是正常恢复或本票真机通过。新单次备份范围f31185aab0a61ad21e4386b487d7dc8c530da80060be144a21f61059357fad37已在root直接问题中等待实际答复，不复用旧C、无新设备预约／入口。云CIuser_disabled／ci_passed=false。


### 2026-11-08 — 最小独立真机调度包

调度包 `028-mario-loading` 已生成，状态 `BLOCKED_NOT_DISPATCHED`，票据验收仍待；没有打开串口或设备实际运行。固定复用候选 `11bd45e534fed5379e47ec43a570c37c4a8db681`，manifest SHA `617d15474f8dd339c8531648c4f6288a3ce85add0bd36a91d41e508aa70b6f51`；仅覆盖该候选的明确切片，不冒充当前完整组合。

共同设备阻塞为 `DEVICE-COMMON-ADMISSION-20261108`：同一 gen12 recovery / UNKNOWN 预约保留，candidate_verified、physical_verified、preflight、restore 未成立；可信当前备份、独立读回、可用回退仍缺。Owner 为 Orchestrator／受派唯一 Device Operator；恢复条件是同一 operation 完成未知占用与健康／当前镜像核对、可信备份／回退及精确候选绑定预检，再串行派发。不等待无关文档、其他票或后置性能；不新预约、不重复构建、不绕过备份。

任务包的设备身份、实际被动枚举端口 `/dev/cu.usbmodem2101`（不是占用清理证明）、步骤、范围、owner、停止及恢复条件见本机执行账本 `.agent-runtime/supervision/device-slice-schedule-20261108.json`；逐候选完整 SHA／目录／flash_files／实存校验见 `/private/tmp/espocket-built-candidate-admission-audit-20261108/report.json`。状态分别记录为票据待验收、包已生成、设备未运行。


### 2026-11-08 — 调度草案 revision 3 与独立审查发现

`028-mario-loading` 仅为 `DRAFT_BLOCKED_NOT_DISPATCHED`：Mario Loading/watchdog diagnostic only; no arbitrary game migration reopening。本包除共同设备条件外，明确缺少 Candidate-bound managed runner argv/hash and bounded timeout/resourcebudget not fixed or independently reviewed；Fresh output/cleanup/restore runner and exact rollback inputs not fixed。Owner为Orchestrator收敛本包输入、受派唯一DeviceOperator执行；本包输入固定并独立审查、共同设备条件成立且最新设备停止范围明确解除后才可派发。

上一版“已生成任务包”仅表示草案文件存在，不表示受管执行合同完整。runner argv／SHA／超时仍未固定者保持null与local blocker；冻结profile的实存hash已核对，CLI/support发现不等于对应专用case存在。019普通smoke不冒称reliability fixture，Water internal不冒称面板FPS／页面帧间隔；精确lease字符串identity与被动USB整数观察分开。最新授权保持offline-only／设备停止；没有查询、备份、刷写、新预约或重复构建。原revision1/2及审查失败保留。完整九包、owner、步骤、输出／恢复计划、各缺项和恢复条件见 `.agent-runtime/supervision/device-slice-schedule-20261108.json`；无关文档、其他票及后置性能不得成为独立基本正确性包的前置。
