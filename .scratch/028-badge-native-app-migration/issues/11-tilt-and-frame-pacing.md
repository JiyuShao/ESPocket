# 11 — 倾斜坐标、物理时间步与游戏性能

**What to build:** 修复真机反馈中发现的倾斜转换与迷宫时间步错误，并依据测量优化游戏更新、模拟及绘制成本。

**Blocked by:** 固定6cc诊断源码、完整九命令、production及独立manifest已完成；剩余同候选真实Water帧率／页面帧间隔与仪表开销、物理条件。按用户性能后置决定集中收尾，且需新任务备份／安全退出授权及唯一设备预约；不重复离线实现或构建。

**Status:** ready-for-agent

**当前授权切片：** 仅执行2026-11-04续接的Water／页面性能采集能力、可信基线与有因果依据的单项改善；旧迁移和倾斜物理范围继续按2026-11-02退休决定保留，不因本票重开而自动执行。源码分析已交，现装镜像FPS采集能力缺失，沿本票准备固定诊断测量前置；实际设备／完整组合／仪表开销和人工边界仍须分别通过。

- [x] 明确传感器原始坐标与屏幕坐标的转换 Owner；以锁定板级资料建立方向回归，修复水池、打砖块、弹球的轴/符号错误。原始 Sample 的单位和含义保持明确，校准、死区、增益等游戏策略由 App 持有。
- [ ] 分别定义水池绝对方向、打砖块控制增益和迷宫启动参考；不能将 mg 当作角度。以已知重力向量验证方向与幅度，再用同一轮物理姿态验证实际板卡，不凭 host 测试关闭物理验收。
- [x] 迷宫使用有界、与回调频率无关的物理时间步；生产模型测试覆盖相同总时间的不同分片、暂停恢复、延迟上限、碰撞及控制输入，不累计暂停时间。
- [x] 优先优化 App 内可证明的多余更新及热点。水池分别评估流体子步、轮廓、光栅成本和低帧率下的追赶策略；太阳系分别评估球体生成、运动/静止质量和无效区。记录单变量优化前后数据及玩法/画质影响，不仅调快定时器。
- [x] 基于测量评估 Native 输入查询与绘制提交的同步等待。若确需公共接口调整，保留 Running Instance、挂载 token、activity epoch、取消及系统手势仲裁，不绕过 GUI/Display Owner 或读取原始触摸。
- [ ] 保留首次合成输入 LVGL 锁失败作为独立问题，定位并回归其等待/清理路径；短音效访问未运行的 AudioPlayback 所产生错误日志也需核查，不能将它推断成已经证实的主要瓶颈。
- [x] 完成生产代码 host 回归、统一检查及带输入记录的隔离构建；真机测量使用同一玩法/输入，区分 Playing/Ready、实际绘制与空闲，报告刷新次数、帧间隔和峰值。诊断固件不得作为发布候选，测试结束恢复正常镜像。
- [x] 将结果回写 [09](09-device-acceptance.md)；性能改善和倾斜物理验收分别判定，未验证项目保持未完成。

- [ ] 追查 IMU 成功初始化后持续无新样本的重开/恢复路径：本轮后段水池平放复测没有新 `imu_raw`，不得以初始化成功或采样调用成功推断倾斜仍可用；已补真实驱动／会话的新鲜度与有界恢复失败回归，并部署 `5b8076f76`；静置观察中打砖块仍记录到一次重开，需进一步区分具体读失败与无进展恢复，不以自动重试存在推断底层原因已经消除。

## Comments

2026-10-17：用户反馈倾斜与实际角度不符、游戏明显卡顿，要求系统分析。本轮完成生产路径的可失败复现与静音真机诊断，未提交推测性性能修复；证据、测量限制和处理顺序见[诊断记录](../records/2026-10-17-tilt-and-game-performance.md)。本票持有后续修复，09 继续持有物理验收。

2026-10-17 修复批：板级屏幕转换、迷宫固定时间步与差分更新、太阳系运动渲染、停止 Playback 检查已实现；完整 host 检查与正式隔离构建通过。系统 GUI 派发/取锁及 Display 分块成本已拆分，同机 Orbit A/B 吞吐约提高 59%；水池模拟优化因收益未证明已撤回。失败的长合成输入和后段无新 IMU 样本继续保留，不能关闭本票。详细事实见[修复与系统成本记录](../records/2026-10-17-game-fixes-and-system-cost.md)。

正式 `b55810007` 已只刷 App 分区并通过 Flash hash/设备 identity 检查；五 App 各两轮及覆盖恢复的 97 步合成输入冒烟 PASS，结束 Home/release，静音保留。该轮四倾斜 App 恢复截图显示可用，不能据此关闭初始样本质量/后段新鲜度及密集长输入可靠性排查，也不替代第二条的物理倾角验收。

2026-10-17 上下方向纠正：用户确认上一批上下完全相反。已在三 App 的生产路径先复现方向断言失败，再将 IMU 屏幕下分量从 `-ax` 改为 `ax`，横向保持。上游注释不足以替代当前实物验证，详见[方向纠正记录](../records/2026-10-17-vertical-tilt-correction.md)。第二条物理验收保持未完成，不把本次 host 期望写成独立的板卡实测事实。

上下方向修正候选 `0dc24ea1f` 已只刷 App 分区，Flash hash/设备身份/静音检查完成。三个受影响 App 的独立启动、交互、覆盖恢复与 Home 自动检查通过；固定列表行号的首次整轮失败与后续实际定位分别记录。当前仍待用户同一倾斜动作确认方向，未关闭物理条件。

2026-10-17 左右方向与断流恢复：用户确认上下正确、左右相反，并报告倾斜可用状态间歇变化。公共屏幕右分量改为 `ay`，上下保留 `ax`。真实 BoardSource／锁定驱动／SamplingSession 的失败回归证实：初始化成功后持续 not_ready 原先不会重开；现新增 1 秒无进展释放、下次读取重试，并保留 100ms 新鲜度门槛。此为已证实的恢复缺口，不认定为设备偶发断流的底层根因。左右物理验证、长时间稳定性与其他未完成条件仍保留，详见[左右与可用性记录](../records/2026-10-17-horizontal-and-imu-recovery.md)。

### 2026-11-02 用户完成决定

用户确认 Badge 原生应用迁移已完成，后续不再继续；既有实现、构建和设备限制证据保留。 未完成验收不再执行；原历史证据保留，不能据此反推新的测试通过。


### 2026-11-04 独立性能工作线续接

用户后续反馈 Water／页面刷新体验，授权 `independent-performance-lane-20261104-01`、`device-idle-resource-frontier-correction-20261104-01` 与 `parallel-performance-device-workflow-design-20261104-01` 仅恢复对应性能诊断切片；2026-11-02 其他退休范围不自动重开。先取得可信基线及采集能力，按[已确认设计](../../039-parallel-delivery/records/2026-11-04-independent-performance-and-device-scheduling-design.md)再选单项改善、独立review、当前组合与设备A/B。

独立源码报告 `/private/tmp/espocket-water-display-source-analysis-20261104/report.md` SHA `8e25c20f89c75356ac8cfb1251fe03bb4a3e0509c8aaad5d66ac78edd4066a0f`、audit SHA `40b80aaf3cc040684810591e4025f6dd164478810b60a5d7744760bb733cf557` 已父核验。Water21文件及9个链路文件与a9c9/bd一致；实际覆盖8行buffer、33ms请求、单pending／双Frame背压和lastflushready分别解释，尚无实测瓶颈。installed dfe无相关计数，截图强制刷新不能证明FPS或面板扫描。

本次gen6单次Water实际启动，与production进程存在重叠，但主机写满导致raw120、缺最终报告和第二次截图0字节；后端按原合法恢复入口保存missingevidence FAIL，不能称Water产品失败或有效FPS基线。独立恢复cf333 raw0及父ps/lsof／16偏好／其他数据／亮屏Home复核后，gen6合法released，最新NVS adfecf为后续数据下限。旧UNKNOWN及物理未验保持。下一有信息增益采集需真实采集能力／固定仪表及开销，当前无资格报优化收益；不重复无变化截图轮次。细节见[当日执行记录](../../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md)。


2026-11-04 18:35 UTC：现装dfe没有可信Water计数，原只读报告明确请求／模拟／提交／flush与光学FPS不同；继续重复截图无信息增益。本票已明确ready的“性能采集能力”前沿先准备Water包内部、仅测试guard启用的有界阶段测量，不改变调度、玩法、buffer、Owner或公共接口，不先选择优化。记录请求/合并/槽等待/solver与raster/发布及取帧等实际内部事件，明确这些不等于末次DMA或可见FPS；跨Owner/面板指标仍需后继契约和当前候选。新交付须原覆盖、guard关编译移除、bounded/wrap/迟到/退出回归、独立review/组合/target及开销，任何公共契约或玩法变化先停止回报。旧Blocked by物理条件已移至文字边界，仅解除其对本次离线前置的歧义，不关闭物理验收。


2026-11-04 18:54 UTC：有界私有Water采集交付 `15a2b19ea598b10e3c9f63778daf7ba16916bcb1`／tree738baafa已登记 `delivery-3e04785ed6b64d7889c74fd81b256866`；七条路径、原公共simulation头与四份旧测试逐字保留。仅acceptance guard启用64事件环／饱和计数、Worker请求合并／槽等待／代次／发布／取帧及真实solver/raster区间，未改玩法、调度、buffer或Owner。作者六命令raw0、共12项测试，父核25项源码／日志引用和实际停止后标准释放claimca82；首次新测试拼写错误raw1保持。报告 `/private/tmp/espocket-water-bounded-stage-probe-evidence-20261105/delivery-report.json` SHA `ca26e858f2b3f3cd879f769d7a7b1997f5b788d846fb28c273c777a49f339b6d`。

当前是采集内部能力的固定源码交付，独立review／正式check／本线完整组合／target／目标开销／实际采集均待；私有snapshot未新增设备传输或UI，不等于已能从现装dfe取得指标。内部taken不是GUI／Display／末DMA或可见FPS，不报告优化收益。BLE产品a8a226完整门禁与本线独立进行；Mario诊断仍是第三独立切片。


### 2026-11-05 私有仪表离线接受及当前目标前置

固定15a2b19私有Water七路径已不同作者审查及正式check1893原12测试／0skip接受，review-b1252261；串行组合e908297c892fadaa9415b4f4dc48e25502cb8e03/tree738baafa与接受来源整树相同，writer核实后released。当前e908真实Xtensa9编译／3可重定位链接raw0，actual.d299个唯一输入逐文件身份核实，guard关无probe，开启引用闭合；报告7314a152、103证据hash和进程闭包父核后targetclaimd78合法released。

以上不证明完整recursiveKconfig语义、最终ELF/map、全程序TLS／栈／实际开销；现有私有snapshot尚无设备输出，submit/publish/take及solver/raster墙钟不等于CPU／Display／lastDMA或可见FPS。当前组合自有完整check仍待；已创建实际 draft [PR #16](https://github.com/JiyuShao/ESPocket-Private/pull/16)，head e908297c、base develop bd285d；fresh identity 已登记，云CI user_disabled／ci_passed=false。实际采集出口／诊断镜像／A-A测量及物理仍为后继，未优化或改变玩法、调度与公共Owner接口。BLE产品切片保持独立。


### 2026-11-05 停止后有界日志出口交付

固定五路径 bf6d3007b7a05f0c4abbea88c563e7be95fc4b94／tree2c6bb6b7 已登记 delivery-8b4f1101a227469980080b9cca34e439；父核47证据hash、clean和新鲜90个精确PID均已退出后标准释放claim229c。仅现有acceptance guard下，在实际成功join后每次成功启动至多输出一次有界摘要；未启动／拒绝启动／timeout／重复stop及析构重复均无误报。原12加新2测试共14／0skip、六条准入命令raw0，最坏uint64正文636字节／1024缓冲；guard absent/zero预处理字节等基线。报告 `/private/tmp/espocket-water-stopped-probe-export-evidence-20261105/report.json` SHA `079080878eb0ea39f2d639b47b405be7d1cf1a5b0d5f59ad10d4091474e2e80c`。

这是作者Host证据，独立review／正式check／串行集成／新target／自有完整check均待。现有logger在stop调用线程同步执行会增加停止墙钟，不证明250ms；累计跨Worker lifetime，不冒称单run或末DMA／可见FPS。PR16尚为e908，后继交付不得借基线target通过。无新设备采集或优化收益。

### 2026-11-05 停止后日志出口已接受并集成

固定bf6已完成不同作者独立审查437e6166、正式check-1f98d77a8d774449ba4fbb4d993df68b，六原argv raw0、14测试／0skip，原12覆盖保留；review-668fb625fa8f4f098ffd01d27287f457接受。唯一writer已集成当前6cc8f48f9e99ab1eaf3aa75789d2a708faa44331（integration-6a0c2bae01894a6790818aba03a7a711），真实e908/bf6双亲、整树等bf6、五条授权变化及clean均核实，writer已标准释放。报告 `/private/tmp/espocket-water-stopped-probe-current-integration-evidence-20261105/report.json` SHA `11e582cbb207335c440ab520ee6c8b1d3a95a484880e2cfcf8eecd8eb5b9f464`。

新6cc的target、自有完整组合检查、PR16更新与目标实际采集仍待，不借旧e908的9编译／3链接通过；同步logger开销、250ms、Display／末DMA与物理FPS边界保持。正式snapshot经现有受管cleanup验证后自动清理，未另行宣称post-run snapshot重哈希。

当前6cc已普通快进推送并受保护API更新同草稿PR16，fresh observation／pr-record已同时关联6a0与448两integration，base develop仍bd285d。新target、自有完整check、最终镜像／实际开销与物理采集仍为后继；云CI保持user_disabled／ci_passed=false，草稿不代表产品验收。


### 2026-11-05 当前6cc目标前置收件

当前6cc8f48f9e99ab1eaf3aa75789d2a708faa44331已独立运行9次Xtensa编译／3次可重定位链接，317唯一实际输入（1683条.d）全核验，原14Host／0skip。父284证据哈希／163已知PID复核、实际native completed后释放claim76，报告SHA dfbd2341d8ed14ed671a0b441bd02621856c87b84e7aa579d5db489ae1918628。guardoff无仪表／日志，guardon新增标准引用有实际provider，无新增atomic/emutls；不等同最终固件链接、目标开销、250ms、实际采集或FPS通过。PR16同head draft已回填；自身完整检查仍为前置。详见[本次记录](../../039-parallel-delivery/records/2026-11-05-orchestrator-cycle.md)。


2026-11-05 14:12：Water6cc真实configure首次raw1，原因是薄runner遗漏实际managedPGID及HOME；未build／stage／消费case，原失败保持且operation已父核释放。新受限入口修复13真实控制通过，父110refs及49身份／19组闭包核对后交不同作者operation4d553独立复验；通过后各自新Product构建与freshcase，再保持原Water9／Mario6完整门禁。未借941 binary或把专项绿灯当本票完整通过；BLE短闭环不等待本票。详见039当日日期record。
2026-11-05 15:00：实际Water6cc新Product attempt3已准入operationdc067e并单次启动原生session62247，固定runner已不同作者33＋2控制独立接受，新envelope／product初始不存在。预算1024MiB／2048MiB，原3stop/start、3deinit/init、8samples及后续9命令完整gate保持；当前新构建／Product在途，不算完整检查、FPS或设备通过。原失败与物理边界保留，详见039当日执行记录15:00。


2026-11-05 15:40：当前6cc实际新Product861TU／894配置及原同对象3+3／8samples已不同作者独立READY78c402；原9命令薄绑定已父独立非消费复验READY97c5e5，真实父acceptance5c78f859已生成。完整9命令尚未执行／准入，production／FPS／页面帧间隔／目标开销及物理仍待；不用host生命周期证据替代性能验收。详见039日期记录15:40。

2026-11-05 15:53：原9命令完整Water6cc gate已真实准入checkd5efe／operation28bfe／native23310，2048MiB／9216MiB，当前在途不计通过；SDK原0不替代统一结果。详见039日期记录15:53。


### 2026-11-05 23:38 — 当前完整检查及目标 production 构建终态

当前6cc自有九命令check-d5efe3b795884474bfc55d10907a6468已真实PASS，旧e908组合通过显式successor接续；没有借用BLE或Mario检查。固定batch-cbeaa077b2f44fad8c2d51cd614cad10的全新Xtensa production build-d17bfe6e62644ed886f289686576a0b1实际退出0，cleanup_unknown=false且operation143b released；record SHA `f7d8a894603a063efa65485573ffcdb323a26fcd65ce5b166a3918190ac05fe0`，候选manifest SHA `396b711d8406932f267e44295393899fa9a1ff7b5fa74ef60516639724136f89`。当前安排不同作者独立核对完整artifact／配置／closure／真实目标ELF，不提前称已接受。

此候选仅为Water内部仪表诊断，acceptance guard启用；不能调用acceptance.assistant或打开NES，不作可交互最终产品发布。真实采集、A-A开销、页面帧间隔、250ms、末DMA／光学FPS与物理条件仍未完成，也未选择性能优化。设备当前gen10已恢复合法释放，但新备份／独立verify须等有界读回修复独立接受及新鲜预约，不借旧失败称备份通过。


2026-11-05 23:48：不同作者完整候选复验报告592976aa实际READY仅限Water短诊断前置，actual6cc pipeline／closed_slice、1855 Product与18062 patched输入、完整artifact／目标ELF／App内嵌摘要及flash布局均核验。父15refs与fresh进程闭包eced2a通过后标准释放host09f1。PR16已受保护API更新完整九命令／新production与限制，并经真实readiness mutation及REST回读draft=false、head6cc/basebd285未变，fresh pr-record0，用户merge。源码离线交付ready不关闭本票设备性能／物理条件，也不把diagnostic候选作可交互最终发布。

2026-11-07 当前前沿核对：上述已完成软件证据继续保留，不因解析到ready-for-agent重派。原所有验收checkbox不变，未通过项不升级。旧gen11预约已由用户直接批准的精确退役回执9fd679823118735aefaea278ee6da0ac8193bab4e2b24aed3250a56df601a728真实released，final_settings=UNKNOWN／restore_ok=false；不是正常恢复或本票真机通过。新单次备份范围f31185aab0a61ad21e4386b487d7dc8c530da80060be144a21f61059357fad37已在root直接问题中等待实际答复，不复用旧C、无新设备预约／入口。云CIuser_disabled／ci_passed=false。


### 2026-11-08 — 最小独立真机调度包

调度包 `028-water-frame` 已生成，状态 `BLOCKED_NOT_DISPATCHED`，票据验收仍待；没有打开串口或设备实际运行。固定复用候选 `6cc8f48f9e99ab1eaf3aa75789d2a708faa44331`，manifest SHA `396b711d8406932f267e44295393899fa9a1ff7b5fa74ef60516639724136f89`；仅覆盖该候选的明确切片，不冒充当前完整组合。

共同设备阻塞为 `DEVICE-COMMON-ADMISSION-20261108`：同一 gen12 recovery / UNKNOWN 预约保留，candidate_verified、physical_verified、preflight、restore 未成立；可信当前备份、独立读回、可用回退仍缺。Owner 为 Orchestrator／受派唯一 Device Operator；恢复条件是同一 operation 完成未知占用与健康／当前镜像核对、可信备份／回退及精确候选绑定预检，再串行派发。不等待无关文档、其他票或后置性能；不新预约、不重复构建、不绕过备份。

任务包的设备身份、实际被动枚举端口 `/dev/cu.usbmodem2101`（不是占用清理证明）、步骤、范围、owner、停止及恢复条件见本机执行账本 `.agent-runtime/supervision/device-slice-schedule-20261108.json`；逐候选完整 SHA／目录／flash_files／实存校验见 `/private/tmp/espocket-built-candidate-admission-audit-20261108/report.json`。状态分别记录为票据待验收、包已生成、设备未运行。


### 2026-11-08 — 调度草案 revision 3 与独立审查发现

`028-water-internal` 仅为 `DRAFT_BLOCKED_NOT_DISPATCHED`：Existing6cc internal stage/stopped summary diagnostic only; not panelFPS/physicaltouch/pageframeacceptance。本包除共同设备条件外，明确缺少 Candidate-bound managed runner argv/hash and bounded timeout/resourcebudget not fixed or independently reviewed；Fresh output/cleanup/restore runner and exact rollback inputs not fixed。Owner为Orchestrator收敛本包输入、受派唯一DeviceOperator执行；本包输入固定并独立审查、共同设备条件成立且最新设备停止范围明确解除后才可派发。

`028-frame-fps-measurement` 仅为 `DRAFT_BLOCKED_NOT_DISPATCHED`：Originaluser WaterFPS/pageframeinterval goal remainspending; existing6cc internaldiagnostics do not implementcollector。本包除共同设备条件外，明确缺少 Candidate-bound managed runner argv/hash and bounded timeout/resourcebudget not fixed or independently reviewed；Fresh output/cleanup/restore runner and exact rollback inputs not fixed；No pinnedcollector/clock/measurementwindow for Water renderedFPS/pageframeinterval; existing6cc onlyinternalstage summary；Any collector source/candidatechange requires its own authorizedsource/check/build review; no automaticrebuild requested。Owner为Orchestrator收敛本包输入、受派唯一DeviceOperator执行；本包输入固定并独立审查、共同设备条件成立且最新设备停止范围明确解除后才可派发。

2026-11-10 Host 后继：现有 NES frame-pacing contract 定向测试结果见[Host follow-up](../records/2026-11-10-frame-pacing-host-followup.md)；不将其升级为 Water 页面帧间隔、真实 Water 帧率或物理性能验收。

上一版“已生成任务包”仅表示草案文件存在，不表示受管执行合同完整。runner argv／SHA／超时仍未固定者保持null与local blocker；冻结profile的实存hash已核对，CLI/support发现不等于对应专用case存在。019普通smoke不冒称reliability fixture，Water internal不冒称面板FPS／页面帧间隔；精确lease字符串identity与被动USB整数观察分开。最新授权保持offline-only／设备停止；没有查询、备份、刷写、新预约或重复构建。原revision1/2及审查失败保留。完整九包、owner、步骤、输出／恢复计划、各缺项和恢复条件见 `.agent-runtime/supervision/device-slice-schedule-20261108.json`；无关文档、其他票及后置性能不得成为独立基本正确性包的前置。
