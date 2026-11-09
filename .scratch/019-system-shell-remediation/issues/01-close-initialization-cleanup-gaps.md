# 01 — 修复初始化与失败清理

**What to build:** 在 System、Display、Core 和 Native Shell 的真实 Owner 内补齐失败路径获得/释放关系，实现 OVR-011 的可诊断关键失败。

**Blocked by:** [018/01 审计与设计确认](../../018-system-super-reference-audit/issues/01-audit-system-and-shell.md)。 当前剩余：当前新 production 候选及真实 Owner 失败清理／显式重启设备证据；现有离线接受与历史失败保留，物理资源回收未验不改通过。

**Status:** ready-for-agent

- [x] 核对补丁后的实际控制流，覆盖 source.start 后角色选择失败、Core partial init 和 Native Shell start 失败，不直接把原 managed source 当生产行为。
- [ ] 逐失败点验证已有资源被回收，不双重释放；仍可用显示提供错误信息，不能显示时保留诊断；恢复方式为显式重启。
- [ ] 验证 callback 停止、GUI 锁/调度失败与清理结果；不能仅因业务 on_stop 成功就宣称全部回收。
- [x] 框架修复遵守 ADR-0016，独立副本、精确版本/hash、补丁回归和移除条件完整。
- [ ] 统一检查、独立完整构建和关键失败后的真机诊断/显式重启路径分别记录；资源结果由真实 Owner 的可观察证据支持。

## Execution Notes

2026-11-02：018/01 已 resolved，本轮仅规范依赖链接，将“已完成”移出机器读取的 blocker 值；本票未勾选的资源回收、callback/GUI 竞争及真机诊断条件继续开放。前沿复核见[本轮记录](../../039-parallel-delivery/records/2026-11-02-execution-frontier-and-device-diagnostics.md)。

先复现审计矩阵中的具体失败边界，再修复；不创建统一 rollback manager。正常重复运行归 02，失败后的同对象重试不在本票承诺内。证据写本 Effort records，链接 [审计事实](../../018-system-super-reference-audit/records/2026-10-04-system-shell-audit.md)。

## Isolated Candidate

2026-10-04：本线在隔离副本实施并验证源码候选，详见[候选记录](../records/2026-10-04-isolated-lifecycle-candidate.md)。状态和未勾选门槛保留；原 checkout 未整合、设备未操作，不以 host 结果代替 callback/视觉/真机重复生命周期证据。


2026-10-05：隔离交付已三方整合入当前 checkout；新增 Core 补丁按当前组合重新准确应用，整合中两处空 Overlay 重试回归已修复。联合 host checks、构建和设备结果见[联合整合记录](../records/2026-10-05-joint-integration.md)。此前隔离阶段记录保留；本票未满足的条件继续开放。


2026-10-09 当前核对：已整合实现、离线证据及缺代码／物理条件见[统一收尾核对](../../027-reliability-closeout/records/2026-10-09-reliability-audit.md)。历史“原 checkout 未整合”只描述当时快照，不代表当前源码。

2026-10-12：新增隔离构建专用的[可靠性测试入口](../../../firmware/test/device/fixtures/reliability/README.md)，注入先于输入冻结。产品初始化关键资源边界、三轮外部生命周期协调及主题回退故障已有执行入口；不修改 NVS 偏好。未访问设备，完整 Core 分配点/GUI 锁/真实 callback 竞争矩阵仍开放，不据入口存在勾选真机条件。

新增入口的完整构建、九模式目标编译与未验边界见 [2026-10-12 离线证据](../records/2026-10-12-offline-reliability-fixtures.md)。

2026-10-16：本批重新运行 Core/Shell partial-init、GUI lock/retry、迟到 callback 和 stop cleanup host 矩阵；离线资源回收证据见[批次记录](../../027-reliability-closeout/records/2026-10-16-offline-next-batch.md)。真实 callback 竞争和设备诊断仍开放。


2026-11-02：真实 Core 分配前置固定 `516a9f5859e5cca194ddfe136e6e37d588bb0cd1`，四文件 test-only；正常初始化与 GUI 获得后的 RuntimeFunctionBridge 精确分配失败控制均在独立 native 构建通过。失败清理断言在同一 System 对象仍存活、首次显式 deinit／析构前完成，实际 Scheduler／GUI worker／guard 与 Core FunctionGuard 执行，不以构造函数抛错或分配 ordinal 代替。作者已登记交付并释放；独立归档 SDK prepare、定向 1 test／0skip／182.716s 与两个控制通过，两轴无 actionable findings。正式源快照全量检查仍在原 session 71461，尚未接受或集成。准确输入、原 Device 缺依赖 fixture 失败、资源与限制见[本次证据](../records/2026-11-02-real-core-init-allocation.md)。只覆盖八处分配中的一处，其余七处、callback／GUI 竞争、完整候选和真机诊断／显式重启继续开放，不解除 02 的原依赖。


2026-11-02 接续：原正式源check017791四命令已实际raw0，定向1／0skip及完整Host288／2既有skip通过；日志hash核验后按独立review接受516a交付。独立5704基线串行集成和当前组合自身完整检查为下一步，不改变其余七处分配、callback竞争、设备和整票未完成条件。见[分配证明记录](../records/2026-11-02-real-core-init-allocation.md)。


2026-11-02 当前接续：516a正式源check-017791已raw0并独立接受，串行组合4cab自身check-73996d raw0（777发现／774执行／3既有skip）且交付同PR10；前文“仍在session71461”仅属当时状态。八个真实Core分配边界的test-only增量d4be已登记delivery-cf07并合法释放原claim；独立全新源码归档、全81SDK／crypto复制与202TU完整native重建通过，normal+八fault共九控制raw0，两轴无actionable findings，报告SHA256 `cd3e16fd9596257bc4b585e7d9f3cb3393b1aee13348a805c992974b12ff1af1`，父复核57引用。正式固定源check-f7d1仍健康在途，尚未接受d4be或整合；callback／GUI竞争、显示诊断、完整候选与真机显式重启门槛仍未验，019/02依赖不解除。详见[分配证据](../records/2026-11-02-real-core-init-allocation.md)及[本轮执行记录](../../039-parallel-delivery/records/2026-11-02-execution-frontier-and-device-diagnostics.md)。


2026-11-02 后继复验：d4be 正式固定源 check-f7d1cfead7e04252ae593b45c2d4b38a 四命令真实 raw0，完整 777 发现／774 执行／3 既有 skip；不可变记录 SHA256 `7c3efa259d7e9ace67538c92176fc8a6f6a69664431c8bc1a1ef51f96a1cb53c`，四日志和独立审查产物均核验后接受。唯一串行集成 integration-b645aa5dcc864c35a0598017998dbae6 固定 `56b3d73cb34736ad091b6cf0f0b5075e017d9aab`，双亲为4cab/d4be、精确两个测试路径、tree2212与源相同；父复核54项报告产物、原生完成及实际进程闭包后合法释放writer（release理由中“55”是计数笔误，以54项逐文件核验记录为准）。已启动56b3自身全新组合prepare／scripts/check.py／diff，尚未交付该head到PR10。八处分配Host矩阵通过不等于callback／GUI竞争、显示诊断、production或真机显式重启通过，019/02依赖继续保留。


2026-11-02 最新交付：56b3 自身 check-86652347e5584ac6924d00752e9748b4 三命令全部 raw0、cleanup_unknown=false（777发现／774执行／3既有skip）；父核验不可变记录SHA256 e5c2c1effcbab6c7294e216348aec3a6d9a6f0807d16b28944c7b65664bf6ec6及完整日志。PR10 已真实普通快进至56b3，受保护正文更新、open／非draft回读和七项integration关联登记完成，等待用户merge；云CI用户停用、ci_passed=false。下一独立离线前沿为真实callback停止、GUI guard与实际调度拒绝／清理竞争的有界因果证明；八处分配通过不替代此项或真机门槛。


2026-11-02 callback／GUI因果前置作者固定 `d7620db1511fff051125c82660cc0a54420fa217`，基线56b3，精确五个新测试文件；1test／5模式／0skip／190.619s及202TU完整native闭包全部raw0。真实App strand callback FIFO排空、pending timer取消、GUI持锁争用、init取锁前异常和TaskHandle精确分配拒绝后的guarded fallback已执行；不是实际App execution撤销或物理证明。首轮fallback中要求weak过早expiry的oracle abort与小型诊断完整保留，依真实HostBridge延后释放引用修正中间预期，最终Owner清空／weak expiry／一次销毁／平衡guard门槛未删。报告SHA256 b8cb35f87c3e9351b5495988f03cb8f751509d39f9042f685d0c1057f029d5cb，metadata5500a19f；父核验24个唯一引用与23899实际输入文件、原生completed／idle和实际OS闭包后先登记delivery-31480ae5d63048409aa8925923c63acb再合法释放作者。独立审查、正式源full、串行组合及同PR10仍是后继，不关闭本票或019/02依赖。


2026-11-02 callback／GUI独立审查已完成：固定d762全新202TU、五模式／8命令均raw0，canonical1test／0skip／177.036s，Standards0／Spec0；报告3217a62a76ead1ea6aa50dec71c6e0d9eb75ad1ce782efd92480ea3b65c08ecb及57引用由父复核。SDK26104文件、crypto2117文件和6个相对链接前后身份一致，首次prepare DNS沙箱失败与受支持网络retry0均保留。native完成／实际OS闭包后合法释放review；正式源check-4df8c816e143414992534409217cc1d7正在同一独立snapshot运行prepare／定向／完整scripts/check.py／diff，定向已raw0，full未结束。源接受、唯一串行、组合自身full和同PR10为实际后继；不代替实际App撤销、显示诊断、production、物理或019/02显式重启验收。


2026-11-02 d762正式源完成并接受：check-4df8c816e143414992534409217cc1d7的prepare／定向／完整scripts/check.py／diff四命令raw0、cleanup_unknown=false；778发现／775执行／3既有skip。父逐hash核验不可变记录04e4abc9a1ca4a8a30c72d0a912925bd45cf21129fe331597ee165639ea1f5b1及完整日志47a1b37cadc20f4b3ad27b433296f1e6bc2c05005e4c8368cfa329bafd3160ce，按独立review3217a62a登记accept。下一实际步骤为唯一writer串行进入069c的005累计集成线，再对最终组合运行自己的SDKprepare/fullcheck并更新同PR10；当前源通过不代替组合、production、物理或019/02依赖条件。


2026-11-02 组合交付接续：d762已由唯一integration45cd串行进入069c生成3047，固定head自身check3423实际raw0（779发现／776执行／3既有skip），已普通FF更新同PR10、受保护正文及真实open／非draft身份回读登记。production准确复用5704产品输入，3047仅host增量且未另造binary。当前下一独立范围为仍可显示／不可显示时的真实诊断与显式重启路径；allocation／callback／GUI Host通过不代替此项或真机，019/02依赖保持。具体组合及磁盘恢复证据见[同日执行记录](../../039-parallel-delivery/records/2026-11-02-execution-frontier-and-device-diagnostics.md)。


2026-11-02 有界启动诊断链路新增固定源978f22d4645d198d3b17910140fb6193ce1f8726／treef305062ed1b2fe94413f7308a0f48415b5e52a39，delivery-f320d52cc7a345eab6daf76c322b9574，仅4新增测试路径、2722原blobs／modes不变。独立Standards／Spec无可操作发现，fresh202TU／28controls／30commands全部raw0，1test／0skip／206.655s，peak492814336bytes；报告83db974a6561f8f7d7489ae7d32c6a1f4c32b8a2a4746b3cfe7bc5b9f4410915及52引用父逐hash复核，实际nativecompleted／idle和OS无残留后已正常释放review。执行真实Core expected init/start失败及FunctionGuard清理、完整原文app_main/report_startup_failure/start_display/stop_display；明确ProductSystem装配adapter与partial fatalguard、Display／LVGL受控boundary。bad_alloc异常未伪装为expected诊断；新process仅重启软件模型，LCD／物理reset／250ms仍未验。作者首轮driver TypeError、ENOSPC、sandbox拒绝和独立JSON宏warning原样保留。正式源full、accepted串行、最终组合自身full和同PR仍待，不关闭整票或019/02依赖。


2026-11-02 最新远端核实：PR10／11均已由用户合并，develop=f39f907bd91e6c2833800386212921b5ce7c4052；合并SHA、未发布固定后继及生产／设备边界见[合并与后继记录](../../039-parallel-delivery/records/2026-11-02-pr10-pr11-merged-successors.md)。本轮最新指令明确保持UNKNOWN设备占用，现场释放暂停；受限入口实现和独立复验继续，原业务验收不提前关闭。收费云CI保持用户禁用／ci_passed=false。


2026-11-02 主机容量核对：先前570MiB是检查运行期间Mac宿主实际可用空间，末段启动诊断低于runner的768MiB安全保护线；不是设备存储，也不表示用户清理失效。并行检查／构建临时目录与保留的历史production ELF等占用须分别计入。历史失败／immutable evidence／设备备份及用户文件保留，不中断健康检查；容量恢复优先限定于已结束且可按固定hash重新构建的重复缓存。当前已补齐独立littlefs-python0.19.0环境，并对最终cb33aa3组合实际执行check-0f378805ef7a4a2c845f530391b3c3f5（exec41651），完整Host／后端及差异检查尚在途；不以环境准备或源检查通过代替最终结果。最终接受／构建／PR与准确容量见[本轮日期记录](../../039-parallel-delivery/records/2026-11-02-device-release-r1-review.md)。


2026-11-02 容量恢复结果：compression30在ENOSPC处原始1，保留22607个已完成文件的逐项journal和1366278144 bytes回收，未宣称全量成功。后续仅删除已停止、按当前固定registry逐文件hash及mode完全相同的重复依赖缓存：两旧production中158个目录（media_lib_sal差异完整保留），六已通过check快照中486个目录。后者receipt `/private/tmp/espocket-duplicate-snapshot-cache-retirement-20261102/receipt.json` SHA256 `aa0a7798cf0b0445f24942da929d734ccf6e3973b960512845f231c1db4ac2c3`，486库存重哈希无误；前者receipt SHA256 `6b750d346dcc0c4a6b10b7fa398327071c637788aa4e792e9113fe1648046a74`。实际exec36650／28754原始0，OS进程闭包后合法释放相应operation；快照版本化源码、immutable证据、日志、ELF／manifest、设备备份和用户数据全部保留。回执时可用7493308416 bytes，之后检查继续消耗，最新约5.1GiB；这是Mac宿主容量。健康最终check0f378未暂停、未重派，完整结果仍待收取。


2026-11-02 当前组合结果纠正：cb33首次check0f378已终态failed，四命令0/1/0/0；Host306项中真实异步服务fixture复制Boost输入遇ENOSPC，backend359项0skip与diff通过。失败不追认。已完成仅逐文件hash／mode一致的旧ignored依赖缓存容量恢复，新的原四命令完整快照重试exec86561／operation7292c46在途；本轮尚无新production／PR／设备或物理验收通过。原失败、用户停用云CI和现场UNKNOWN释放HOLD均保持，详情见[同日证据](../../039-parallel-delivery/records/2026-11-02-device-release-r1-review.md)。


2026-11-03 实际 Shell 拒锁缺陷后继：固定 eb5136c9d356a009b76dbc3757d0518490fb2d7f，五文件窄修复／回归；installed filter 在 GUI 拒锁后仍保留其手势裸指针 backing，同时先撤销 Owner、排空已准入 provider，并完成非 GUI 资源清理。原 early-return 单变量红灯、作者 6／46 项 raw0、独立两轴 findings0、fresh 6／46 项 raw0／0skip 与独立 ASan／UBSan 红绿均有原始证据；45 个原测试／support 文件与 21 份 AST 未变。父核验作者48引用、review915引用、两次真实 completed／idle 及实际 OS 闭包后已合法释放作者／reviewer。正式完整固定源 check-bc2041d0ca8f47f8b165a64465f170f4／session82304 在同一全新快照执行 SDKprepare、定向、完整组件、完整 scripts/check.py、diff，尚未接受或集成。完整 Product System 装配失败链路仍是独立离线缺口，未把它或物理／诊断／显式重启／01902 条件改记为通过。详见[接续记录](../../039-parallel-delivery/records/2026-11-03-controlled-release-and-shell-cleanup.md)。

2026-11-03 后继：bc2041完整Host两旧夹具编译失败已保留，修正夹具后的c76七文件SOURCE六命令真实通过并独立接受，串行组合2f0baf8自身check39c39在途，不借用源通过。完整Product装配测试另固定59446a2，作者clean literal的2tests／5控制／12真实命令均通过，真实Ninja取消红绿、冻结输入和父92引用／3279PID／24组核验完成，登记delivery5696后合法释放作者。独立审查／完整SOURCE／最终组合及适用production和真机门槛仍待；12Native与3Runtime未安装的Host边界、旧失败和incident02未知保留。详见[真实装配证明交付](../records/2026-11-03-real-product-assembly-proof.md)，整票及019/02依赖不提前关闭。

2026-11-03 当前已发布增量：[PR12](https://github.com/JiyuShao/ESPocket-Private/pull/12)固定2f0baf8c8d944ece399a42415b895a7bbf50fd1c，当前自身check39c39实际通过；全新production build0e31原始0、cleanup_unknown=false，169产物及manifest由父再次核验。manifest SHA2569c9c448e7dc5238640761c8a5509e4cc2951de8578a29172328005781341bcad、firmware SHAbdb1affd71a6abc6047db2c540002000689d994c37299bda8c8db220c8375e73。真实open／非draft身份已回读并通过既有pr-record关联4项未发布integration，云CI为user_disabled／ci_passed=false，等待用户合并；不更新已合并PR10／11。Product594测试交付的正式SOURCE因4GiB资源保护失败，尚未接受或进入PR12；资源诊断和受限新attempt独立继续。设备单缺失观察报告例外仍待明确决定、当前未释放／未部署；原票物理／250ms／显式重启及全部未验条件保持。详细证据见[本日接续记录](../../039-parallel-delivery/records/2026-11-03-controlled-release-and-shell-cleanup.md)。

2026-11-03 Product594 SOURCE9c10终态：完整统一检查851发现／850执行／1既有skip通过（Host308／0skip），但额外独立backend命令被资源observer的临时目录ENOENT扫描错误中断；原整套check保持failed，cleanup_unknown=false，未接受／未合入。父182引用、8459PID-start／190组闭包与自动释放operation均已复核；仅修复一次性observer并保留原资源门槛，独立验证后再接新attempt。具体原退出码／hash／监控实际节奏限制见[本日真实装配证明](../records/2026-11-03-real-product-assembly-proof.md)。设备／物理／显式重启及019/02依赖继续保持。


2026-11-03 Product SOURCE7870失败：literal2项通过，完整统一检查Host未完成；ps0.5s采样超时后触发取消，cmd0／0／-15、4／5未运行，cleanup_unknown与EPERM原样保留。父新鲜20139PID-start／150组闭包后仅释放资源，原日志追加前缀已精确保全。实际RSS短反馈修复与独立清理权限诊断为下一动作，未重试／接受／整合，不关闭整票或019/02依赖。详见[本日控制接续](../../039-parallel-delivery/records/2026-11-03-controlled-release-and-shell-cleanup.md)。

2026-11-03 RSS短反馈已完成原入口红绿与作者／独立76项回归，但独立close拒绝负控另发现清理早退缺陷，固定faa3候选未获SOURCE准入。已领取新窄修复后继并保留全部失败；旧EPERM根因仍未知，不能把权限对照通过当作历史清理修复。后继为新revision独立复验、重新准入和完整SOURCE；Product594仍未接受／集成，设备及整票验收不变。证据见同日控制接续。

2026-11-03 SOURCE17a终态失败：literal2项确实通过，完整Host的Product阶段进程树RSS843360KiB超过本次768MiB，cmd0／0／-15，4／5未运行；backend failed／cleanup_unknown保留。父149引用、15067PID-start／109组与真实native／OS闭包核验后仅释放operation资源。新1536MiB／8192MiB固定资源输入位于原全局预算内，正作配置与独立84项复验，未启动新SOURCE、接受或集成。原五命令和全部验收保持，见[容量后继](../../039-parallel-delivery/records/2026-11-03-source17a-rss-capacity-recovery.md)。

2026-11-03 新SOURCE b04已实际启动：1536MiB配置revision02经作者与独立84／0skip／raw0、AST和全部274断言保全核对；父收件并释放配置预约后，单次admission16d223由原native消费。check-b04dd7f718174e9398c2232634dc82c9／session2346在固定594原五命令执行，仍未通过／接受／集成。原17a失败UNKNOWN、配置首试4fail及短暂改写后原字节恢复、独立环境首试和父校验器失败均保留；完整后继与原验收不变，详见同一容量记录。


2026-11-03 固定Product594正式SOURCE b04完成五命令原始全0，完整统一检查851发现／850执行／1既有skip、Host308及独立backend366／0skip。父242引用与21827PIDstart／201组、新鲜原生终态核验后接受delivery5696；唯一writer沿existing integration343a实际raw0生成7a9f8，tree360c、真实2f0／594双亲及27Host路径精确一致，writer已合法释放。当前完整组合自身fresh检查、新production／manifest及PR仍待，不借源pass关闭原验收。详见[本次收件与后继](../../039-parallel-delivery/records/2026-11-03-product-source-acceptance-and-gui-handoff.md)。

2026-11-03 组合7a9f自身check5085四命令已全0，完整统一851发现／850执行／1既有skip，Host308与独立backend366／0skip。父补齐Owner结果、三命令及198TU索引并核验527引用、native与19045PIDstart／199组后确认组合检查通过；新GUI交付尚未接受，最终组合、新production／manifest及PR更新继续开放，设备／物理／显式重启与019/02原依赖保持。详见[Product与GUI接续](../../039-parallel-delivery/records/2026-11-03-product-source-acceptance-and-gui-handoff.md)。


2026-11-04 V6组合检查终态：Host360／failure1／error1／skip1，Product与Settings共享staging漏System启动文档；窄修复已正式准入并绑定，未改变原断言／产品契约。固定修复、独立复验、完整新组合、production与物理门槛仍待完成，原验收不勾选。见[本轮终态与后继](../../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md)。


2026-11-04 System资源staging独立接受：固定a58d两文件修复已独立接受；受控原Product5模式／Settings11场景22命令真实raw0，正式窄checkd77通过，串行当前组合为1c7d5a3。下一步该组合全新完整检查，production／设备／物理／同PR15仍待接续，不关闭原验收。见[精确证据与限制](../../019-system-shell-remediation/records/2026-11-04-product-system-resource-staging.md)。


### 2026-11-08 — 最小独立真机调度包

调度包 `019-basic-startup` 已生成，状态 `BLOCKED_NOT_DISPATCHED`，票据验收仍待；没有打开串口或设备实际运行。固定复用候选 `0f66580049ed3b3214310742dc0c7a16cbb975bc`，manifest SHA `fb5f1cbedb29a072a0875a1b18068ade8925b271ae23aed1c8d19a1a32e51f48`；仅覆盖该候选的明确切片，不冒充当前完整组合。

共同设备阻塞为 `DEVICE-COMMON-ADMISSION-20261108`：同一 gen12 recovery / UNKNOWN 预约保留，candidate_verified、physical_verified、preflight、restore 未成立；可信当前备份、独立读回、可用回退仍缺。Owner 为 Orchestrator／受派唯一 Device Operator；恢复条件是同一 operation 完成未知占用与健康／当前镜像核对、可信备份／回退及精确候选绑定预检，再串行派发。不等待无关文档、其他票或后置性能；不新预约、不重复构建、不绕过备份。

任务包的设备身份、实际被动枚举端口 `/dev/cu.usbmodem2101`（不是占用清理证明）、步骤、范围、owner、停止及恢复条件见本机执行账本 `.agent-runtime/supervision/device-slice-schedule-20261108.json`；逐候选完整 SHA／目录／flash_files／实存校验见 `/private/tmp/espocket-built-candidate-admission-audit-20261108/report.json`。状态分别记录为票据待验收、包已生成、设备未运行。


### 2026-11-08 — 调度草案 revision 3 与独立审查发现

`019-reliability-fixture` 仅为 `DRAFT_BLOCKED_NOT_DISPATCHED`：Original01901/02 sameobject lifecycle/failurecleanup physicalacceptance; normalcandidate reliability_fixture=null cannot coverthis。本包除共同设备条件外，明确缺少 No existingmatching reliability_fixture testcandidate/manifest; existing0f reliability_fixture=null；Fixed managedserialobserver/timeout/output/restoreinput contract missing; supportedREADME is notphysicalreceipt。Owner为Orchestrator收敛本包输入、受派唯一DeviceOperator执行；本包输入固定并独立审查、共同设备条件成立且最新设备停止范围明确解除后才可派发。

上一版“已生成任务包”仅表示草案文件存在，不表示受管执行合同完整。runner argv／SHA／超时仍未固定者保持null与local blocker；冻结profile的实存hash已核对，CLI/support发现不等于对应专用case存在。019普通smoke不冒称reliability fixture，Water internal不冒称面板FPS／页面帧间隔；精确lease字符串identity与被动USB整数观察分开。最新授权保持offline-only／设备停止；没有查询、备份、刷写、新预约或重复构建。原revision1/2及审查失败保留。完整九包、owner、步骤、输出／恢复计划、各缺项和恢复条件见 `.agent-runtime/supervision/device-slice-schedule-20261108.json`；无关文档、其他票及后置性能不得成为独立基本正确性包的前置。
