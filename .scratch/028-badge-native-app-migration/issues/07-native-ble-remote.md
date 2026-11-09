# 07 — 迁移蓝牙遥控 Native App

**What to build:** 一个蓝牙遥控 Native App 提供触控板和空中鼠标两种模式，使用现有导航、GUI、IMU 与 BLE Owner。

**Blocked by:** 源码修复、完整Product／统一门禁及固定候选证据已完成，当前剩余真实peer连接／输入／Home至WatchFace后进入Launcher的短链、设备与物理条件。须先取得新任务精确授权并完成可信双32MiB备份／独立读回／退出方案；不重跑已成功BLE前置，不重开旧大矩阵。

当前剩余验收（不阻止本票候选复验与设备执行）：a8a／build905651 production 已成功，独立 manifest／closure 复验、同一候选的短连接／输入／返回真机链、真实 peer 与物理项继续推进；自身完整 check6649 已通过，不能以 Host 或旧 Home ACK 关闭。

**Status:** ready-for-agent

- [x] 原作鼠标交互经 02 的公开触摸能力适配：移动、点击、拖动、滚动及两种模式；中文界面、连接状态与重试入口保持可操作，不迁入原作 Home handle。
- [x] 首次手动配对，后续打开 App 尝试重连已配对电脑；开机不自动启动遥控。保留主机切换和按电脑保存灵敏度，设备管理以明确入口/确认忘记配对，取消隐藏长按清空。
- [x] Quick Settings 暂停输入、释放持有状态并保留连接；息屏/Home 释放输入并断开。原因在 Paused 期间变化也生效，不能只依赖第一次 on_pause。
- [x] 恢复同次 App 时保留模式，清除移动队列、拖动/长按状态和旧采样；必要校准期间不发送运动，不补发暂停期间输入。息屏恢复尝试重连，连接失败可重试。
- [x] 全局系统手势优先，待决下拉不产生 HID 输入；取消/丢失触摸、模式切换、主机切换与实例停止不会留下按键或旧鼠标报告。
- [x] 仅有效前台遥控输入报告活动；IMU 不可用时明确提示并可切回触控板，不注入模拟值。App 不关闭 Wi-Fi，不创建新的蓝牙/采样 Owner。
- [x] on_stop 和失败清理撤销订阅、timer 与资源，迟到连接或输入不会作用于新实例；不增加 AI 鼠标/配对操作接口或后台遥控。
- [x] host 验证上述输入状态与失败路径，运行 firmware 检查。macOS/Windows 实际体验归 [09](09-device-acceptance.md)。

## Comments

2026-10-09：原作 LVGL timers 不由 Core Paused 自动冻结，需显式适配。重连不是强制电脑接入，配对与 HID 报告需独立硬件证据。

2026-10-12：自绘与经过系统仲裁的多点接入由 [10](10-native-content-and-pointer-seam.md) 持有，属于本票实施前置。不得直接编入原作全局 LVGL/driver_data 路径来绕过该依赖。

2026-10-15：已交付离线 Native App、触控板/空中鼠标状态机和受控输入清理；标准 HID endpoint 尚不可用，因此不会发送伪造 GATT 数据。实现边界见 [蓝牙遥控 README](../../../firmware/native_apps/ble_remote/README.md)，实际连接与主机验收仍归 [09](09-device-acceptance.md)。

2026-10-15：核对当前实现，拖动持键、主机切换/持久灵敏度、配对管理/重试 UI 和按不同暂停原因处理连接尚未完成，不能归类为仅差真机。后端接入边界及 Endpoint 需要补充的 readiness/释放结果见 [Owner 核查](../records/2026-10-15-hid-owner-integration.md)。当前 host 中命名含 drag 的测试只覆盖移动，不是按住拖动证据。

## Resolution

2026-10-15：交付真实 Endpoint 接入、触控板／gyro 模式、长按持键拖动、校准、主机切换／持久灵敏度、明确配对和确认忘记；Quick Settings 保留连接、息屏／Home 断开，暂停原因升级及旧实例输入均有实际 App 代码回归。实际主机效果仍由 09 验收。最终检查与候选身份见 [硬件后端与离线收尾记录](../records/2026-10-15-hardware-backends-and-offline-closure.md)。本结论替代 Comments 中早期“尚未实现”的阶段状态，不改写历史记录。


## 2026-11-04 15:44 UTC — BLE 连接后返回闭环

沿用户当前卡死反馈和闭环切片纠偏，仅重开已连接 BLE 的输入／停止／返回链诊断与有因果依据的修复。旧迁移与 09 退休的大矩阵不重开。当前累计 f3ce08d1e51c9af8e353cedb5bb7a4a289262f15 仅基线；本切片不依赖 Mario 或 Water。

- [ ] 固定真实已连接状态、输入、停止与 Owner snapshot 的因果链；旧 ready 页面与 Home ACK 不计连接或返回通过。
- [ ] 保持 Home 返回 Watch Face 的现有产品契约；另记录从 Watch Face 进入 Launcher 的后续导航。用户所述“无法返回 Launcher”不能以 Watch Face 截图替代，不能静默把 Home 改成 Launcher。
- [ ] 真实源码 Host 链有失败复现和相同断言的修正后结果，保留失败／取消／迟到／释放控制；不可仅重放协议报文推断根因。
- [ ] 固定窄源码交付、不同作者 review、当前完整检查及 production 前真实关键源码／依赖／磁盘峰值门禁。门禁失败先修复，不重复 production。
- [ ] 本切片 production／manifest／closure 齐备即独立进入一次短真机连接／输入／返回验证，备份、恢复和合法释放；物理及真实 peer 缺项分别保留。

前沿报告 `/private/tmp/espocket-ble-mario-frontier-readonly-20261104-153643/report.json` SHA acb67455fff1c05033ea9a01b30c09f7977b8e91c03d2a6aee046702bdfcf687。原 FAIL 与未知不改写。


2026-11-04 15:58 UTC：原生诊断固定 `7a7dd4f0ee5f147d8e531c7871db5fd84d6f7b09`／deliverya3a041，真实 BoardEndpoint + 精确 patched MouseProfile 在 CONNECTED_READY→CLEAR_BUTTONS_ENTER→同步NOTIFY_TX回调后重复超时 raw1；缺同步回调的旧transport对照raw0。IDF6同步回调链证据已固定，支持锁前过滤Owner不消费事件的窄HAL修复；不得把Host因果等同原真机唯一归因。诊断领取已合法released，下一新范围包含维护patch／manifest和原覆盖回归，累计相对f3ce独立审查；旧red不接受为green产品。

2026-11-04 16:29 UTC：真实修复固定 `87d55487e993dce1a92351e24afd420b55fa1b6c`／delivery578e1，维护 patch016 在锁前过滤非消费 GAP 事件，作者同断言 red→green 与 HID9 raw0。不同作者独立复验 claim978b 已实际准入、原生绑定并启动；当前未接受、未 target 编译、未 production／真机。完整 System Home→Watch Face→Launcher 与实际 peer 仍分别待证，不用旧页面或 ACK 抵扣。

2026-11-04 16:49 UTC：87d窄修复已获不同作者正式独立check1cb81与review4c060，Host连接链1/HID9 raw0及独立同断言红绿通过。真实完整Product Home→WatchFace→Launcher后继已领取claim11010、原生绑定并GO；本票保持未关闭，尚无新target/full组合/production/peer/设备验收。


2026-11-04 18:24 UTC：完整Product测试固定 `30bf95a6bf513c9d99ba179e0f6a6d0b090f09c5`／delivery1942a79c，15文件仅原3测试scope，原5场景全部raw0、旧lifecycle断言字节保留。真实App触摸持键→同步notify成功/失败→Home至WatchFace→独立Launcher→新实例/旧session/activity/timer全覆盖；同其余objects/断言仅替换旧Profile的红对照8秒超时、kill/wait raw-9，实际mutex重入栈保留。精确原包argv补跑通过；初argv缺项拒绝、冻结副本额外pyc拒绝及原130中断保留。父核41引用/clean/actualps后作者已合法released，下一不同作者独立review/正式check、串行组合和本身完整门禁；尚未关闭。

限定target预检在当前累计08b已累计10TU编译raw0/.d实际头身份全部核验，报告 `/private/tmp/espocket-ble-target-preflight-evidence-20261105/attempt-4/delivery.json` SHA3848e5701f02261289e992807775ed19aabcfa0190c394a534f1d3ee05db84a8。512/768MiB超限raw-9原失败保留，最后1536MiB预约实测峰值998688KiB、25.645s，父50引用/actualps闭包核对后标准released。选定prepared配置及生成头逐字一致、所有实际CONFIG_赋值一致，最终文本仍不同；未称全Kconfig递归/production通过。Product测试合入新HEAD后须重绑/复核受影响target输入，不能借08b身份冻结候选。


2026-11-05 接续：当前a8a自身完整check6649已通过，PR15 draft已更新a8a；production第二次build-a7fb在最终链接树RSS2,245,232KiB超2GiB后受控停止，CLIraw1／builderraw-15，未生成ELF或candidate。父15引用与811PID／370PGID复核后确认失败operation已释放，旧失败保留。后继为已授权容量恢复后独立准入新fresh build及适当预算／逐PID采样，设备与物理验收继续未通过。见[本次执行记录](../../039-parallel-delivery/records/2026-11-05-orchestrator-cycle.md)。

2026-11-05 后续：a8a新production build905651已built_candidate，173产物和manifest b134fc99父核验通过；独立候选claim0c77已绑定执行，设备准备发现promote后runtime data未消费的具体后端前置，正精确诊断。尚未刷机、hello／真实BLE／返回／物理／最终恢复未验，旧失败全部保留。见[本次执行记录](../../039-parallel-delivery/records/2026-11-05-orchestrator-cycle.md)。


2026-11-05 当前941完整门禁前置：旧统一检查中的BLE完整Product项仍为skip，不能当作本项运行通过。新受管operationa912按固定审计包在全新root复制已核当前源码与六根冻结输入（不复用旧build／binary），执行原完整BLE unittest／replay及五个原模式；旧attempt只读，原1024MiB／2048MiB replay guard和全部断言保留。当前刚实际准入／派发，尚无新build/run通过；独立review、组合完整gate、peer／设备／物理仍待。详见[本轮记录](../../039-parallel-delivery/records/2026-11-05-orchestrator-cycle.md)。


2026-11-05 10:20：当前941 BLE完整Product在全新源码／依赖root真实新编译863TU，原unittest1test／0skip、原replay全部12命令与五模式raw0。父40427typed members及fresh进程闭包核实后收取a912，已实际接出不同作者新case五模式复验operation1cf221，尚未收到通过。固定report ad83bd18f860700080943b8950b2bb9126ab4936687f2a7e2f7dc1baa92632b2；未复用旧build/binary、未放宽原guard。当前组合完整gate、真实peer／设备／物理及恢复仍待，见[本轮记录](../../039-parallel-delivery/records/2026-11-05-orchestrator-cycle.md)。


2026-11-05 10:32：独立五case review00d48c9c8a2e5c0bc4a0d8ba554297c7a3d297f43d805e5e8d12d0c0c671fc9d已父收取接受，10stage/run原断言全raw0、896configured／863实编／33未建／21archive谱系核对通过，旧作者unittest1pass／0skip另行核实；仅Host完整Product链。当前七命令fullgate、peer／设备／物理和恢复仍未完成，见[本轮记录](../../039-parallel-delivery/records/2026-11-05-orchestrator-cycle.md)。


### 2026-11-05 12:04 当前组合失败终态与即时修复

check985于04:00:42Z真实终态failed，driver raw1、cleanup_unknown=false；七原日志父逐hash／bytes核验，原4身份／组fresh空。Host365／3155.084s只有1error／0skip，精确为BLE完整Product在crypto inventory预检即失败：误指attempt/crypto后再查其mbedtls，950项实际0；原摘要只显示前三条。正确旧完整provider与当前snapshot官方目录均950项hash完全一致，未修改候选。sameobject实际方法report1af416e9c214efaa98e16352ee2808388cfed862a0bf96312fffafabc3a78cbc通过；原case lease已FAILED消费，journal／failed record d6fed2dbb4b8b2a46286d1796f4584d7b1ece0785404df4e44016b1a846fdf2f不回写。

终态释放后立即真实准入并派发三个后继：3c919准备修正provider、真实950官方预检和新freshcase的薄7命令包；58250独立Standards／Spec复验当前941 wrapper；8d3ac固定旧终态生成物清单、父GO后自主清理。各512MiB／128MiB／CPU1／worker1，非计划空转，无新协调者／账本／设备预约。清理恢复9GiB门禁空间后，直接新attempt，不复用本次case或把专项绿灯当完整通过。BLE a8a短闭环优先，Water／Mario性能不串作前提；完整机制成功检查、包装独立review／实际加载及设备前置仍如实待验。详见TL-20261105-1144-product-progress-terminal-receipt.json。


2026-11-05 12:22：错误crypto provider薄继任经不同作者独立接受，官方950项及真实binding／clone环境探针raw0；新case222项未消费，原check985失败保留。固定终态生成物清理已实际执行，实测空间通过后立即新七命令完整gate。Water／Mario新Product命令包已收并独立review在途，未build／test；BLE短闭环优先。设备wrapper仍指failed旧gate、尚不可执行；云CIuser_disabled／ci_passed=false。详见039日期执行记录12:22。


2026-11-05 12:29：精确终态生成物清理与父闭包已完成释放；当前941正确crypto binding的全新七命令check4ffd／session97968已真实准入运行，旧985失败保留。独立Water／Mario runner清理缺陷已实证退修，新包装gate ID薄绑定并行准备；两者不冒称完整验收。当前941同PR15增量、成功组合结果及唯一设备短闭环仍待，云CIuser_disabled／ci_passed=false。详见039日期执行记录12:29。

2026-11-05 12:57：当前941 check4ffd健康进入Host；99／60／两次461已过，最终统一检查仍待。Water／Mario runner已独立9控制接受；实际Water因容量raw2未执行，已接旧bc0e精确重复文件清理operationd1e一次执行，终态父闭包后即时重新准入。check4ffd wrapper薄绑定已独立离线接受，actual backend加载、READY及唯一设备BLE短闭环仍待；当前941同PR15增量尚未发布，云CI保持user_disabled／ci_passed=false。证据见039日期执行记录12:57。

2026-11-05 13:16：当前941 actual device.py导入／真实CLI help／清理回执d79aee94通过；check4ffd仍原生健康等待，新独立最终review在途，未提前READY或开串口。bc0e209483精确清理已父收释放；Water重准入仍容量raw2，旧check8e933三fixture的69091精确前置清理已父GO一次执行，不扩大范围。PR15当前941与BLE设备短闭环仍待，云CIuser_disabled／ci_passed=false。详见039日期记录13:16。


2026-11-05 14:12：当前941完整check4ffd、独立wrapper READY及actual backend加载均真实通过；PR15已普通FF／REST更新至941并保留draft，392→941显式后继已登记，云CIuser_disabled／ci_passed=false。122346精确文件清理已父核终态释放，保护／候选及历史失败保持；唯一Device Operator已接出新鲜设备准入和BLE短链，真实peer／设备／物理／最终恢复及用户merge尚未通过。Water／Mario入口窄修与各自完整门禁独立推进，不串作BLE前置。详见[当日记录](../../039-parallel-delivery/records/2026-11-05-orchestrator-cycle.md)。
2026-11-05 15:18：原BLE候选与941完整检查/PR15身份保持；设备gen8首health de5cf4、单次无刷写恢复36d34失败，具体为真实hello早于started触发工具同步器误拒。ROM／分区／16设置读回通过且无刷写／NVS写入，进程与串口已关闭；最终恢复谓词未齐，lease和两失败保留。产品health同风险的旧准备包不得执行，已沿自动修复接真实两trace有界同handle同步的新离线窄修／独立复验／新GO后继。真实peer连接／输入／返回及物理仍未验，见039当日记录15:18。



### 2026-11-05 21:03 — gen9 同预约恢复前置

唯一 Device Operator 的新 gen9 operation `operation-ae0ec8d6be164e4a81c755309df1c238`／attempt `device-attempt-cae559db5d6a45138e8f8c8683f2c3a4` 在串口操作与报告创建前被旧 Parent GO/policy 拒绝，失败及缺失报告保留，不当作完整 no-write／恢复证明。当前lease仍recovery，未刷写、擦除或写NVS，candidate/preflight/physical均未通过。纯离线 gen9 successor `5d919902` 已固定、作者13+旧36控制通过，现由不同作者独立复验；尚无GO／设备执行或解锁。用户已批准的当前数据／正常宠物进度和单份missing例外持续有效，不重复征询。PR15新鲜远端身份已登记；真实peer、连接／输入／返回、物理与最终恢复／合法释放门槛保持。详见[本轮执行记录](../../039-parallel-delivery/records/2026-11-05-orchestrator-cycle.md)。

2026-11-05 21:34 gen9恢复接续：R1-R3包e9eb048b不同作者READY952bd9d4，原16＋36＋9与431边界探针通过；真实旧manager终态、immutable cleanup、fresh身份／双端口空闲与当前context已核。父新exactUTC GO9ef9c85通过原prepare，同一generation9/token唯一受管无刷写restore仅启动一次，仍在途；缺失原报告UNKNOWN与历史例外保持，最终数据／Home/input／screenshot／serial cleanup、managed recover、BLE peer与物理验收未升级。云CIuser_disabled／ci_passed=false。

2026-11-05 后继：gen9受管无刷写恢复和recover均真实0，设备/operation已released，restore_ok=true；16设置及已批准当前数据/正常Pet进度、Home/input/screenshot/cleanup通过，旧UNKNOWN不改。最终报告cfc0713e及独立澄清43f204ce见当日协调records。正在唯一Device Operator新预约health前置；候选/BLE连接输入返回/物理仍未验收，generic Home健康不替代BLE证据。

2026-11-05 22:12：新gen10 health实际通过，随后全flash备份因读回子进程实测RSS超512MiB而受控停止，failed203fa保留/cleanup=true，无完整backup、verify未执行；设备ROM/stub、同lease recovery/operationactive。无刷写，不解锁、不重派；独立gen10 noflash恢复包前置在途，之后再修有界读回。具体证据见当日协调records。

2026-11-05 22:35：gen10已按不同作者READY4b64及父新GO执行单次无刷写restore870cd／supportedrecover874967，均原始0；父核对9引用、fresh elevated ps闭包及真实账本state=released/restore_ok=true/command=null/operation555520released。当前dfe600f18、16设置、当前配对／校准及正常Pet保留、Home/input/screenshot/serial和最终恢复谓词通过；未刷写／擦除／写NVS。failedbackup203fa与bytes/digest UNKNOWN、verify未执行保持，已接出512MiB内分块完整备份与独立完整验证修复；这次恢复不替代真实BLEpeer／输入／返回／设备物理验收，后续新任务需新预约。证据见[本轮执行记录](../../039-parallel-delivery/records/2026-11-05-orchestrator-cycle.md)。

2026-11-07 用户取消039后，本票不等待协作机制演练／验收关闭；仅保留实际业务所需的当前候选、单串口、设备健康、可信备份／独立读回／回退和基本功能正确性条件。性能优化与测量后置，原未通过项不改判。

2026-11-07 当前前沿核对：上述已完成软件证据继续保留，不因解析到ready-for-agent重派。原所有验收checkbox不变，未通过项不升级。旧gen11预约已由用户直接批准的精确退役回执9fd679823118735aefaea278ee6da0ac8193bab4e2b24aed3250a56df601a728真实released，final_settings=UNKNOWN／restore_ok=false；不是正常恢复或本票真机通过。新单次备份范围f31185aab0a61ad21e4386b487d7dc8c530da80060be144a21f61059357fad37已在root直接问题中等待实际答复，不复用旧C、无新设备预约／入口。云CIuser_disabled／ci_passed=false。


### 2026-11-08 — 最小独立真机调度包

调度包 `028-ble-return` 已生成，状态 `BLOCKED_NOT_DISPATCHED`，票据验收仍待；没有打开串口或设备实际运行。固定复用候选 `0f66580049ed3b3214310742dc0c7a16cbb975bc`，manifest SHA `fb5f1cbedb29a072a0875a1b18068ade8925b271ae23aed1c8d19a1a32e51f48`；仅覆盖该候选的明确切片，不冒充当前完整组合。

共同设备阻塞为 `DEVICE-COMMON-ADMISSION-20261108`：同一 gen12 recovery / UNKNOWN 预约保留，candidate_verified、physical_verified、preflight、restore 未成立；可信当前备份、独立读回、可用回退仍缺。Owner 为 Orchestrator／受派唯一 Device Operator；恢复条件是同一 operation 完成未知占用与健康／当前镜像核对、可信备份／回退及精确候选绑定预检，再串行派发。不等待无关文档、其他票或后置性能；不新预约、不重复构建、不绕过备份。

任务包的设备身份、实际被动枚举端口 `/dev/cu.usbmodem2101`（不是占用清理证明）、步骤、范围、owner、停止及恢复条件见本机执行账本 `.agent-runtime/supervision/device-slice-schedule-20261108.json`；逐候选完整 SHA／目录／flash_files／实存校验见 `/private/tmp/espocket-built-candidate-admission-audit-20261108/report.json`。状态分别记录为票据待验收、包已生成、设备未运行。


### 2026-11-08 — 调度草案 revision 3 与独立审查发现

`028-ble-return` 仅为 `DRAFT_BLOCKED_NOT_DISPATCHED`：ExistingBLE connectionhang/returnchain regression, no currentNativeSettings or multi-hostHID closure。本包除共同设备条件外，明确缺少 Candidate-bound managed runner argv/hash and bounded timeout/resourcebudget not fixed or independently reviewed；Fresh output/cleanup/restore runner and exact rollback inputs not fixed；Exact explicitly authorized BLEpeer identity/hostinput boundary not fixed。Owner为Orchestrator收敛本包输入、受派唯一DeviceOperator执行；本包输入固定并独立审查、共同设备条件成立且最新设备停止范围明确解除后才可派发。

上一版“已生成任务包”仅表示草案文件存在，不表示受管执行合同完整。runner argv／SHA／超时仍未固定者保持null与local blocker；冻结profile的实存hash已核对，CLI/support发现不等于对应专用case存在。019普通smoke不冒称reliability fixture，Water internal不冒称面板FPS／页面帧间隔；精确lease字符串identity与被动USB整数观察分开。最新授权保持offline-only／设备停止；没有查询、备份、刷写、新预约或重复构建。原revision1/2及审查失败保留。完整九包、owner、步骤、输出／恢复计划、各缺项和恢复条件见 `.agent-runtime/supervision/device-slice-schedule-20261108.json`；无关文档、其他票及后置性能不得成为独立基本正确性包的前置。
