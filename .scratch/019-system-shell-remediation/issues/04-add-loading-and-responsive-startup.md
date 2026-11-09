# 04 — 增加 Loading 并验证启动期间 PWR

**What to build:** 实现 INT-033–034 的启动等待/App 主动等待反馈，保持 App 启动期间有效 PWR 短按识别后至 Watch Face 不超过 250 ms。

**Blocked by:** 当前候选、Loading终态与基本导航／失败恢复的设备正确性仍待实际验收；启动耗时、250ms、动画流畅度与页面性能按2026-11-07用户决定集中收尾，不作其他独立功能开发前置。

**Status:** ready-for-agent

- [x] 接入锁定 Core 的 App loading seam，覆盖启动成功/失败与 App 主动等待；反馈不改变请求 Owner。
- [ ] 对齐 Super 实际 Startup overlay 和 Shell launch overlay/图标动画，完成圆屏资源与缺图标回退；不因 Core launch transition 被关闭而遗漏 Super 自有启动链路。
- [ ] 检查同步启动与 PWR 消费的真实执行路径，在 Owner 边界解决阻塞；只增加 Loading UI 不构成完成。
- [ ] 具体操作的进度、超时、取消和结果由实际 Owner 定义；Home 后已提交操作的迟到结果不恢复前台或作出虚假取消结论。
- [ ] 在慢 Native/Runtime 启动、失败启动与输入竞争中记录 PWR 识别时刻和 Watch Face 到达时刻，各场景三次测量均满足 250 ms，保留实际值与失败。
- [ ] 统一检查、独立完整构建及真实 PWR/显示验收通过；Loading 的显示与退出分别有证据。

## Execution Notes

2026-11-03 按用户“完成人工验收之外全部工作”的授权及 Tech Lead 同号补充，独立 Super Startup／Shell launch／图标动画、圆屏资源及缺图标回退的代码／Host 工作不再等待 01 整票人工验收关闭。当前基线为用户已合并的 PR12；不重复健康的 023/04 GUI 修复，Runtime／Settings 后继也不能替代本票余项。最终组合和设备验收继续关联 [01 失败清理](01-close-initialization-cleanup-gaps.md) 的适用条件，250 ms、三次测量、Owner 结果与真实显示验收全部保留。分阶段依赖依据见[非人工工作执行回执](../../039-parallel-delivery/records/2026-11-03-complete-nonhuman-execution-receipt.md)。

250 ms 起点是短按已被识别，不能把按钮按下时间混入同一指标；同时记录识别耗时以免隐藏输入阻塞。测试注入只在测试入口，不能留在普通产品行为中。

## Comments

2026-11-02 用户范围决定：本 Effort 仅保留 01／02／04／08／13，03 已按用户决定退役。移除 03 的执行前置，不把它记为验收通过；01 的失败清理前置继续保留。本票的 Super Startup 对齐、慢启动／输入竞争、Owner 结果语义、每场景三次 250 ms 及真实显示条件全部保持。Chat 的异步服务准备是 023/04 的已授权实现，不能替代本票其余实现或物理测量。范围来源与原回执见[范围决定](../records/2026-11-02-core-lifecycle-scope-decision.md)。

2026-10-04：隔离副本完成 Core App Loading seam 和启动/主动等待的兼容反馈；同步 startup/PWR 阻塞已核实，250 ms 无测量且尚未解决。Super Startup 与 Shell launch/icon 动画尚未迁移；01、03 前置没有关闭。详见[隔离实施记录](../records/2026-10-04-overlay-isolated-implementation.md)。本票保持未完成。


2026-10-05：隔离交付已三方整合入当前 checkout；新增 Core 补丁按当前组合重新准确应用，整合中两处空 Overlay 重试回归已修复。联合 host checks、构建和设备结果见[联合整合记录](../records/2026-10-05-joint-integration.md)。此前隔离阶段记录保留；本票未满足的条件继续开放。


2026-10-09 当前核对：已整合实现、离线证据及缺代码／物理条件见[统一收尾核对](../../027-reliability-closeout/records/2026-10-09-reliability-audit.md)。历史“原 checkout 未整合”只描述当时快照，不代表当前源码。

启动动画和单个阻塞阶段治理仍缺代码，不能仅标为设备待验；250ms 条件继续开放，沿用 [023/04](../../023-owner-seam-remediation/issues/04-phased-app-start.md)。

2026-10-16：Loading owner 分离、创建/隐藏失败重试、不可点击和 stop 清理均由现有 Shell fixture 覆盖；本批未伪造启动动画或 250ms 测量，仍需实际 Super 对齐和设备时序证据。

2026-11-04 实际独立执行回执：固定0cf49c7的完整累计15路径独立静态审查无新增发现，正式check-9c3d8bf15203420484542064d2cd3ce5按原声明Shell46／launcher2／startup4实际raw0、0skip，停止失败／重试修复已证实。仅接受源码增量；完整统一SOURCE／新组合、production、三次真机250ms和真实显示仍未完成。待以共同cc7真实累计谱系交付并串行进入PR14，详见[本轮记录](../../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md)。


2026-11-04 真实cc7共同基线累计15路径delivery7f395b保持固定0cf，与完整独立review同字节；新正式snapshot check5a13d5cd的SDKprep及52测试全部raw0、无skip，限定源码接受。已串行进入同PR14当前ccc1c0ee，保留Settings／Weather／Runtime等先前输入。完整当前组合、production／manifest、同对象3+3与250ms／显示设备物理验收仍开放；[实际链路记录](../../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md)。

2026-11-05 当前Mario已接受三行scheduler提取修复并串行集成11bd45e5，PR17 draft同步；当前组合六命令仍待独立绑定复验后执行，旧0c0失败保留。最终Loading终态、动画时钟、250ms与真实显示未验条件保持。

2026-11-07 用户优先级调整：“性能问题不要阻塞开发，最后解决”。本票性能优化／测量进入集中收尾；全部原验收项与失败记录保留未完成，不将Loading终态错误、崩溃、死锁、数据丢失或基本功能错误降为性能问题，也不要求其他功能等待本票整体验收关闭。


### 2026-11-08 — 最小独立真机调度包

调度包 `019-basic-startup` 已生成，状态 `BLOCKED_NOT_DISPATCHED`，票据验收仍待；没有打开串口或设备实际运行。固定复用候选 `0f66580049ed3b3214310742dc0c7a16cbb975bc`，manifest SHA `fb5f1cbedb29a072a0875a1b18068ade8925b271ae23aed1c8d19a1a32e51f48`；仅覆盖该候选的明确切片，不冒充当前完整组合。

共同设备阻塞为 `DEVICE-COMMON-ADMISSION-20261108`：同一 gen12 recovery / UNKNOWN 预约保留，candidate_verified、physical_verified、preflight、restore 未成立；可信当前备份、独立读回、可用回退仍缺。Owner 为 Orchestrator／受派唯一 Device Operator；恢复条件是同一 operation 完成未知占用与健康／当前镜像核对、可信备份／回退及精确候选绑定预检，再串行派发。不等待无关文档、其他票或后置性能；不新预约、不重复构建、不绕过备份。

任务包的设备身份、实际被动枚举端口 `/dev/cu.usbmodem2101`（不是占用清理证明）、步骤、范围、owner、停止及恢复条件见本机执行账本 `.agent-runtime/supervision/device-slice-schedule-20261108.json`；逐候选完整 SHA／目录／flash_files／实存校验见 `/private/tmp/espocket-built-candidate-admission-audit-20261108/report.json`。状态分别记录为票据待验收、包已生成、设备未运行。


### 2026-11-08 — 调度草案 revision 3 与独立审查发现

`019-basic-startup` 仅为 `DRAFT_BLOCKED_NOT_DISPATCHED`：Frozen0f normalboot/Launcher/navigation/Loading smoke only; no reliabilityfaultinjection orsameobject lifecycle acceptance。本包除共同设备条件外，明确缺少 Candidate-bound managed runner argv/hash and bounded timeout/resourcebudget not fixed or independently reviewed；Fresh output/cleanup/restore runner and exact rollback inputs not fixed；Loadinganimationclock/terminal collector or supportedcase not fixed; genericnavigation onlyproves its actualscope。Owner为Orchestrator收敛本包输入、受派唯一DeviceOperator执行；本包输入固定并独立审查、共同设备条件成立且最新设备停止范围明确解除后才可派发。

上一版“已生成任务包”仅表示草案文件存在，不表示受管执行合同完整。runner argv／SHA／超时仍未固定者保持null与local blocker；冻结profile的实存hash已核对，CLI/support发现不等于对应专用case存在。019普通smoke不冒称reliability fixture，Water internal不冒称面板FPS／页面帧间隔；精确lease字符串identity与被动USB整数观察分开。最新授权保持offline-only／设备停止；没有查询、备份、刷写、新预约或重复构建。原revision1/2及审查失败保留。完整九包、owner、步骤、输出／恢复计划、各缺项和恢复条件见 `.agent-runtime/supervision/device-slice-schedule-20261108.json`；无关文档、其他票及后置性能不得成为独立基本正确性包的前置。
