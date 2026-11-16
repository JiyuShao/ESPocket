# 02 — 完成全量停机与正常重复生命周期

**What to build:** 实现 OVR-012、OVR-014 与 LIF-007–008，停止所有受管 App/产品执行入口，同一 System 对象正常 stop→start、deinit→init 不复活旧状态。

**Blocked by:** 当前941全新Product同对象三stop/start、三deinit/init及8样本、不同作者复验、组合check4ffd和对应firmware tree的production905已通过；目标设备重复生命周期／并发资源曲线及物理路径仍需独立设备采集，不以Host证据替代。

**Status:** ready-for-agent

- [ ] stop 覆盖前台、后台受管 App 和产品入口；deinit 释放实例、GUI、绑定和订阅，Service 按实际 Owner/binding 寿命处理。
- [ ] 停止先失效外部访问，处理在途 callback 与 GUI 等待，明确失败结果；清理不依赖 Shell 仍可接收任务。
- [ ] 同对象正常重复运行重新建立输入/请求/订阅关系；旧 Running Instance、句柄和迟到结果不能作用于新运行。
- [ ] 回归覆盖 Native/Runtime、后台 App、pending input/dialog 与重复循环；连续三轮各自 stop→start 和 deinit→init 记录资源及身份结果。
- [ ] 统一检查、独立完整构建和新增真机重复生命周期路径记录通过；引用已接受 Runtime 隔离证据并验证本次相关路径不回退。

## Execution Notes

2026-11-03 按用户“完成人工验收之外全部工作”的授权及 Tech Lead 同号补充，代码／Host 前置不再等待 01 整票物理验收关闭。01 已接受并进入用户已合并 PR12 的初始化、callback／GUI 清理和真实 Product 装配证据是本票当前代码基线；本票须独立验证同对象三轮正常生命周期、后台 App、pending dialog／input 和迟到 callback，不能引用失败装配测试代替。最终组合与设备验收仍须同时核对 [01 初始化与失败清理](01-close-initialization-cleanup-gaps.md) 的适用未完成条件；原 checklist 不变。分阶段依赖依据见[非人工工作执行回执](../../039-parallel-delivery/records/2026-11-03-complete-nonhuman-execution-receipt.md)。

不承诺关键启动失败后的原地重试。通用导航与 App 回收证据继续引用既有 007/008，不重复其全部矩阵。

## Isolated Candidate

2026-10-04：本线在隔离副本实施并验证源码候选，详见[候选记录](../records/2026-10-04-isolated-lifecycle-candidate.md)。状态和未勾选门槛保留；原 checkout 未整合、设备未操作，不以 host 结果代替 callback/视觉/真机重复生命周期证据。


2026-10-05：隔离交付已三方整合入当前 checkout；新增 Core 补丁按当前组合重新准确应用，整合中两处空 Overlay 重试回归已修复。联合 host checks、构建和设备结果见[联合整合记录](../records/2026-10-05-joint-integration.md)。此前隔离阶段记录保留；本票未满足的条件继续开放。


2026-10-09 当前核对：已整合实现、离线证据及缺代码／物理条件见[统一收尾核对](../../027-reliability-closeout/records/2026-10-09-reliability-audit.md)。历史“原 checkout 未整合”只描述当时快照，不代表当前源码。

2026-10-12：新增隔离构建专用的[可靠性测试入口](../../../firmware/test/device/fixtures/reliability/README.md)，注入先于输入冻结。产品初始化关键资源边界、三轮外部生命周期协调及主题回退故障已有执行入口；不修改 NVS 偏好。未访问设备，完整 Core 分配点/GUI 锁/真实 callback 竞争矩阵仍开放，不据入口存在勾选真机条件。

新增入口的完整构建、九模式目标编译与未验边界见 [2026-10-12 离线证据](../records/2026-10-12-offline-reliability-fixtures.md)。

2026-10-16：本批确认现有重复生命周期、请求撤销和迟到结果 host 回归仍通过；未把没有真机的资源曲线或物理重复运行写成完成。


2026-11-03 小型前置已交付90d323e31316687158ebdafabe3dbccdf69004e7／tree657d2b7a6df85a24a63359e0942bb872f3620543，新增真实Product图上的单System对象3次stop/start及3次deinit/init入口，包含Native／Runtime／隐藏后台App、pending键盘／两对话框／旧Shell和导航身份。当前只有Python语法和diff通过，discovery明确1 skip；未C++configure／compile或执行任何生命周期循环，因此未勾选验收。旧594完整二进制不能证明当前cc7，现有cc7装配也未完成；后继建议另准入1024MiB RSS／1536MiB disk／1CPU完整构建并实际执行，当前GUI健康SOURCE占9728MiB时不强行运行。父已核验14引用和4源码／原生idle，登记交付后合法释放小槽；原Markdown79个缺managed_components链接错误保留，主checkout文档另验。详见[完整执行回执](../../039-parallel-delivery/records/2026-11-03-complete-nonhuman-execution-receipt.md)。

2026-11-04：该源码前置已独立审查并串行集成到最新 develop d0df6ec6，当前组合843cf70649049ea1153ef26e90116507f31654f1；[草稿 PR14](https://github.com/JiyuShao/ESPocket-Private/pull/14) 已实际发布并登记。固定组合的独立 snapshot prepare 与完整检查在途。真实同对象 C++ fixture仍 UNCOMPILED_UNEXECUTED，不能以 discovery skip、源码接受或草稿发布勾选三加三循环、production、设备和物理门槛。续接证据见[本轮执行记录](../../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md)。


2026-11-04 当前回执：c828真实同对象三次stop/start及三次deinit/init已经执行，原assertions不变，独立报告52ef15及formal check7ad635通过（1test/0skip）；源码已接受并串行进入当前690af、草稿PR15。此前UNCOMPILED_UNEXECUTED只描述当时前置。当前组合完整检查在途；此结果复用已独立验证的新构建来源，不是690af的新native compile。production／设备重复路径／物理门槛继续开放，原清单不提前勾选。 证据见[当日执行记录](../../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md)。


2026-11-04 当前49f53补验：独立report0697e5精确核对1913源码、860源/对象对、112仓内TU（110Product）、25组件16875文件、950crypto及21归档；16差异均未进入该Host编译／资源图，Settings CMake实际提取块old/current/generated一致。保留binarydd8139仍标c8289构建，不冒称当前重编。在单独operation5e024、全新case执行当前49f53原unittest，raw0/1项0skip；实际同对象stop/start三次＋deinit/init三次、8样本单一System地址均由父复查。证据 /private/tmp/espocket-current-same-object-parent-verification-20261104.json；当前完整统一check976仍在途，production、目标堆／并发竞态与设备物理不由此推断。


2026-11-05 当前941补验：当前Settings与Weather两个真实编译TU已较旧c8289来源漂移，旧binary不再作本次等价证明。新operation5b84在独立新root实际配置并编译当前941完整Product同对象native_proof，原3stop/start＋3deinit/init断言不变，source／工具／i6只读依赖固定校验已通过；当前编译在途，未先记执行通过。后继为真实编译／原测试终态、不同作者review、组合完整门禁，production固件与设备／物理另记。来源与精确预算见[本轮执行记录](../../039-parallel-delivery/records/2026-11-05-orchestrator-cycle.md)。


2026-11-05 10:10 当前941全新860TU／110Product／21静态库已真实编译，原同对象3stop/start＋3deinit/init、8样本同System以原unittest1test／0skip通过；父另新case不同作者实际重跑同一原测试再次1／0skip通过，未重用已执行case。作者manifest e5b67797及父review d070a34e／manifest edb13037均固定并合法释放。当前Product Host路径已补验，不据此勾选完整组合、ESP production、目标并发／设备／物理条件。详见[本轮证据](../../039-parallel-delivery/records/2026-11-05-orchestrator-cycle.md)。


2026-11-05 14:18：当前941组合check4ffd实际passed，原同对象Product case在完整gate中再次执行通过（Host365／0skip），production905与941 firmware tree相同且173产物已独立核验；PR15已更新至941。前四项Host证据不替代目标设备／物理条件，原checklist保留。唯一设备当前gen8初health读到USB启动标记而失败，未backup／flash，原失败与占用保留，已接窄恢复包装离线修复；恢复及后续真实验收另记。见039当日执行record。


### 2026-11-08 — 最小独立真机调度包

调度包 `019-basic-startup` 已生成，状态 `BLOCKED_NOT_DISPATCHED`，票据验收仍待；没有打开串口或设备实际运行。固定复用候选 `0f66580049ed3b3214310742dc0c7a16cbb975bc`，manifest SHA `fb5f1cbedb29a072a0875a1b18068ade8925b271ae23aed1c8d19a1a32e51f48`；仅覆盖该候选的明确切片，不冒充当前完整组合。

共同设备阻塞为 `DEVICE-COMMON-ADMISSION-20261108`：同一 gen12 recovery / UNKNOWN 预约保留，candidate_verified、physical_verified、preflight、restore 未成立；可信当前备份、独立读回、可用回退仍缺。Owner 为 Orchestrator／受派唯一 Device Operator；恢复条件是同一 operation 完成未知占用与健康／当前镜像核对、可信备份／回退及精确候选绑定预检，再串行派发。不等待无关文档、其他票或后置性能；不新预约、不重复构建、不绕过备份。

任务包的设备身份、实际被动枚举端口 `/dev/cu.usbmodem2101`（不是占用清理证明）、步骤、范围、owner、停止及恢复条件见本机执行账本 `.agent-runtime/supervision/device-slice-schedule-20261108.json`；逐候选完整 SHA／目录／flash_files／实存校验见 `/private/tmp/espocket-built-candidate-admission-audit-20261108/report.json`。状态分别记录为票据待验收、包已生成、设备未运行。


### 2026-11-08 — 调度草案 revision 3 与独立审查发现

`019-reliability-fixture` 仅为 `DRAFT_BLOCKED_NOT_DISPATCHED`：Original01901/02 sameobject lifecycle/failurecleanup physicalacceptance; normalcandidate reliability_fixture=null cannot coverthis。本包除共同设备条件外，明确缺少 No existingmatching reliability_fixture testcandidate/manifest; existing0f reliability_fixture=null；Fixed managedserialobserver/timeout/output/restoreinput contract missing; supportedREADME is notphysicalreceipt。Owner为Orchestrator收敛本包输入、受派唯一DeviceOperator执行；本包输入固定并独立审查、共同设备条件成立且最新设备停止范围明确解除后才可派发。

上一版“已生成任务包”仅表示草案文件存在，不表示受管执行合同完整。runner argv／SHA／超时仍未固定者保持null与local blocker；冻结profile的实存hash已核对，CLI/support发现不等于对应专用case存在。019普通smoke不冒称reliability fixture，Water internal不冒称面板FPS／页面帧间隔；精确lease字符串identity与被动USB整数观察分开。最新授权保持offline-only／设备停止；没有查询、备份、刷写、新预约或重复构建。原revision1/2及审查失败保留。完整九包、owner、步骤、输出／恢复计划、各缺项和恢复条件见 `.agent-runtime/supervision/device-slice-schedule-20261108.json`；无关文档、其他票及后置性能不得成为独立基本正确性包的前置。

2026-11-10 Host 后继：生命周期 callback、Owner boundary 与 real same-object fixture 的定向结果见[Host lifecycle follow-up](../records/2026-11-10-host-lifecycle-followup.md)；startup diagnostic 的 host-crypto 依赖仍缺，不改变设备或物理验收状态。
