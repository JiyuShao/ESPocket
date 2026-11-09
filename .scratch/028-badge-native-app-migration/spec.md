# The-Badge Native App 迁移

**当前恢复范围（2026-11-04）**：07 仅 BLE 连接后卡死的输入／停止／导航切片；13 仅 Mario 限定诊断；11 仅页面／Water 性能。旧迁移和09大矩阵的退休决定保留。三个切片独立候选，不累计等待；Host、production、设备和物理证据分别持有。

Sequence: 028

Status: active
Blocked by: 当前07／13／11限定切片有可执行离线前置；候选／设备／物理条件分别保持。旧迁移范围仍按2026-11-02决定退休，不重开09大矩阵。

## Problem Statement

用户希望将 The-Badge 的圆屏游戏、玩具与蓝牙遥控迁移到 ESPocket，保留原作玩法与视觉，同时不改变现有分层和设计。原项目的 C/LVGL 应用不是现有 JavaScript Runtime package，硬件与启动器职责必须按 ESPocket 契约适配。

## Solution

以七个独立可见 Native App 交付：泡泡纸、打砖块、弹球、水池、太阳系、重力迷宫、蓝牙遥控。蓝牙遥控包含触控板和空中鼠标两种模式。应用使用现有 System Core、导航和 GUI 生命周期，硬件能力保持真实 Service/HAL Owner；来源锁定、自绘/受控输入接口与暂停/活动接入已完成。六个游戏/玩具已有独立实现，实际 QMI8658 板适配和既有 BLE Owner 内的 HID profile 已接入；遥控补齐拖动、校准、主机管理与暂停连接策略。最终统一检查和启用 BLE 的候选构建已完成，离线实现条件已满足，物理效果仍须设备验收。离线源码、完整构建和设备证据分开记录。

## User Stories

1. 用户从现有 Launcher 启动各 App，获得中文界面及原作的圆屏玩法和视觉。
2. 用户在所有迁移 App 内仍可使用现有 PWR Home 和全局下拉 Quick Settings；App 不拥有系统导航或显示恢复状态。
3. 用户通过蓝牙遥控 App 使用触控板或空中鼠标；实际配对、连接、IMU 和鼠标体验需真机证明。

## Implementation Decisions

- 2026-10-09 第一轮用户答复“全部同意”：采用编译进固件的 Native App；六个游戏/玩具分别独立，触控板与空中鼠标组成一个蓝牙遥控 App；保留原作视觉和玩法，用户可见文字中文化，不强制统一系统主题配色。
- 独立应用源码和资源遵守现有 Native App 组织方式；不迁入原项目 Launcher、Settings、锁屏或电源策略，不复制 Core、导航或生命周期管理器。
- 使用 CONTEXT.md 既有 App、Owner、Service、HAL 等术语；本次未产生新领域词汇，也未重开既有 ADR。
- IMU 与 HID 的真实接口兼容性必须先核实，优先复用厂商驱动和官方实现。平台暴露能力，App 实现业务策略；所需具体缺口与接入方案仍须核查，不从缺接口推断硬件不支持。
- 当前暂停方向复用既有 Core on_pause/on_resume，由 System 接通 Quick Settings 与息屏触发，App 回调负责自身动画、采样和业务工作；不解释为系统冻结全部线程。暂停期间的平台 App 定时更新停止，正常运行仍须保持系统手势、GUI 调度和 PWR 响应，不能读取原始输入绕过系统仲裁。早期 Q5 允许不暂停的选择已被后续讨论替代，保留在记录中。
- 用户接受 Q6：Quick Settings 时蓝牙遥控停止输入并保留连接，返回丢弃积累移动；Home 或息屏释放按键并断开。策略由 App 执行，平台提供事实与能力，实际停止/失败资源清理由真实 Owner 保证。两种暂停原因对应不同连接策略，所需既有公共事实及最小接入缺口仍待核查。
- 用户接受 Q7：BLE 首批验收目标为 macOS、Windows；首次手动配对，之后打开遥控 App 尝试连接已配对电脑，开机不自动进入遥控；连接失败仍可操作页面。
- 用户接受 Q9：保留原作短音效，经现有 Audio Service 播放并遵守系统音量/静音；其他业务占用音频时跳过音效，游戏继续。
- 已核实既有 Core 提供 on_pause/on_resume，但当前 Quick Settings 覆盖和屏幕开关没有调用它；本次方案需补齐触发接入，不能以接口存在认定场景已实现。完整共同理解尚未最终确认。
- 生命周期方向及恢复行为已在后续问答中收敛为复用 pause/resume、暂停实际更新并自动继续同次进度；早期允许继续运行或建议独立交互通知的讨论仅保留为 records 中的历史，完整方案尚待最后确认。
- 该方向要求暂停只作用于真实被覆盖的普通 App；Quick Settings 与息屏两个原因都解除后才恢复同一个仍有效且未被其他前台取代的 Running Instance。隐藏 Shell、持续 Service 和 App Card 保持各自既有 Owner，不能调用旧 resume_app 复活停止实例或强抢新前台。
- 用户接受 Q11–Q13（“都同意”）：收起 Quick Settings/亮屏后自动继续同一次游戏进度，暂停时间不累计，恢复时清除旧触摸状态；Home 后重新打开仍从 Root 开始。息屏断开的遥控仅在返回同一次遥控 App 时尝试重连已配对电脑，连接完成前不发送输入，不补发暂停期间移动，失败提供重试入口。默认保留 Wi-Fi，由既有 HAL/Service 处理 BLE 共存，不由 App 擅自关闭系统网络；实测延迟不达标时再讨论产品取舍。
- 用户接受 Q14–Q17（“全部同意”）：IMU 失效时保留不依赖传感器的交互，受影响功能明确提示不可用并允许重试/退出，空中鼠标可切回触控板；生产版不使用模拟数据冒充硬件。遥控保留主机切换与按电脑记忆灵敏度；忘记配对采用明确的设备管理入口及确认，取消原作隐藏长按清空。有效遥控移动、点击与滚动算活动，沿用系统息屏超时，主动息屏立即生效，游戏动画不算用户活动。
- Exposure Decision：用户接受首版不增加这些 App 的 AI 操作接口，包括代玩、鼠标移动/点击及配对管理；不改变现有 Launcher 的能力或建立第二个 AI Owner。
- 不修改原始 managed_components；若确需上游补丁，遵守 ADR-0016 的隔离、版本/hash 与回归要求。本轮尚未授权或实施某个具体补丁。

## Testing Decisions

- 源码、host 行为、完整隔离构建和真机验收分别记录；不能以模拟数据或成功编译认定实际 IMU/HID 可用。
- 设备不在用户身边，当前阶段只完成设计与允许的离线工作；不刷写、不配对电脑、不发送实际 HID 输入。
- 后续 ticket 明确游戏计时/碰撞、实例停止、迟到回调、资源回收、系统手势竞争及硬件失败路径；具体矩阵在共同理解确认后定版。

## Out of Scope

Excel 快捷键、录音机、原项目计算器/时钟/Settings/Launcher/锁屏、USB 导出、原项目分区和电源管理、新增 AI 操作接口。首版不新增 App Card 或后台遥控，不实现新通用框架或改变 ESPocket 现有分层。

## Tickets

1. [迁移契约、能力核查与实施拆分](issues/01-confirm-migration-contract.md)
2. [锁定上游来源与确认公共 GUI 接入](issues/02-source-and-gui-boundary.md)
3. [接通覆盖与息屏生命周期及活动语义](issues/03-system-lifecycle-and-activity.md)
4. [接入板级 IMU 能力](issues/04-imu-capability.md)
5. [接入 BLE HID 与配对资源所有权](issues/05-ble-hid-capability.md)
6. [迁移六个游戏与玩具 Native App](issues/06-native-games-and-toys.md)
7. [迁移蓝牙遥控 Native App](issues/07-native-ble-remote.md)
8. [离线回归与隔离构建候选](issues/08-offline-build-candidate.md)
9. [真机玩法与无线验收](issues/09-device-acceptance.md)
10. [App 所属自绘挂载与多点输入](issues/10-native-content-and-pointer-seam.md)
11. [倾斜坐标、物理时间步与游戏性能](issues/11-tilt-and-frame-pacing.md)
12. [Super Mario NES Native App](issues/12-super-mario-nes.md)
13. [当前 Mario Loading 看门狗限定诊断](issues/13-mario-loading-watchdog-diagnostic.md)（2026-11-04新反馈；原迁移完成决定保留）

## Further Notes

- [上游项目](https://github.com/curisama/The-Badge)。
- [App 契约](../../docs/design/product/04-app-contract.md)、[分层架构](../../docs/design/architecture/02-layered-architecture.md)、[ADR-0003](../../docs/adr/0003-native-and-runtime-share-the-system-core-contract.md)、[ADR-0016](../../docs/adr/0016-maintained-upstream-fixes.md)。
- [第一轮决定与接口初查](records/2026-10-09-scope-and-capability-frontier.md)。

2026-10-12：用户要求无真机时先完成离线可靠性再继续 028，沿此前已接受方案实施，不再重复索取总体许可。[来源锁定与边界核查](records/2026-10-12-source-and-boundaries.md)记录当前输入、官方驱动和真实缺口；历史“待最后确认”保留为当时阶段描述。

2026-10-13：用户授权完整实现下一批 [03](issues/03-system-lifecycle-and-activity.md) 与首个泡泡纸 App 流程。实现、离线验证与候选见 [本批记录](records/2026-10-13-suspension-and-bubble-wrap.md)；泡泡纸使用说明见 [App README](../../firmware/native_apps/bubble_wrap/README.md)。六个游戏的总体票仍未关闭，IMU、BLE HID 和真机验收继续保持独立门槛。

2026-10-13：[App 接口与 IMU 提案审查](records/2026-10-13-app-interface-review.md)复现暂停原因回调重入后的恢复错误，[03](issues/03-system-lifecycle-and-activity.md)已重开，优先修复并补回归。现有命名优化与 IMU 契约缺口分别记录，尚未实施；v5 是初版候选，不能代表该错误已修复。

2026-10-13：用户授权的 [生命周期接口优化](records/2026-10-13-lifecycle-callback-contract.md)完成，统一原因回调命名/快照、保留旧入口兼容，修复原因回调重入恢复并通过生产回归与新的完整隔离构建；[03](issues/03-system-lifecycle-and-activity.md)再次 resolved。活动凭据、执行快照/策略参数和 IMU 的其他审查建议未由本批实施，04/06/07/08/09 的剩余条件保持。

2026-10-13：继续实施 [06](issues/06-native-games-and-toys.md) 的独立打砖块触摸版，复用既有 App 接口及共享短音效适配，本批未修改 Core；[打砖块使用说明](../../firmware/native_apps/brick_breaker/README.md)和[弹球使用说明](../../firmware/native_apps/pinball/README.md)记录触摸交互与边界；[实现与候选记录](records/2026-10-13-brick-breaker-touch.md)区分离线完成、倾斜控制待接入与真机待验。六游戏总票保持未关闭。

2026-10-13：完成 [06](issues/06-native-games-and-toys.md) 的弹球触摸版，保留原作碰撞球、目标、挡板与定步物理；[实现记录](records/2026-10-13-pinball-touch.md)区分离线完成、倾斜控制与真机待验。

2026-10-13：完成 [06](issues/06-native-games-and-toys.md) 的独立水池触摸版：原作 380 粒子流体、小船、RGB565 绘制和 App 所属有界工作线程；[实现与候选记录](records/2026-10-13-water-touch.md)同时记录弹球移植缺口修正。倾斜控制等待 04，太阳系/重力迷宫/蓝牙遥控与真机仍待完成。

2026-10-14：继续完成 [06](issues/06-native-games-and-toys.md) 的独立太阳系 App，保留原作 Orbit 的四球体材质、投影、光照与触摸惯性；[使用说明](../../firmware/native_apps/solar_system/README.md)和[本批记录](records/2026-10-14-orbit-native.md)区分离线实现与真机门槛。重力迷宫、IMU、BLE HID、蓝牙遥控仍待完成，06/08 未关闭。

2026-10-15：重力迷宫触摸版、IMU/HID 最小契约及蓝牙遥控离线页面已提交；两个生产硬件 factory 均明确 `unavailable`，不视为硬件能力完成。[HID Owner 核查](records/2026-10-15-hid-owner-integration.md)确认 ESP-IDF NimBLE HID 可用，但现有 HAL 的 host/GATT 生命周期、安全与主机接口需先补齐；[05](issues/05-ble-hid-capability.md)、[07](issues/07-native-ble-remote.md)保留实际代码缺口，不能写成仅待设备验收。

2026-10-15：用户要求无真机时完成所有可离线工作，实施实际 IMU/HID 后端、倾斜玩法和遥控交互，见 [本批记录](records/2026-10-15-hardware-backends-and-offline-closure.md)。最终构建与检查完成后更新票据，不将尚在执行的验证写成通过。


2026-10-15：离线范围已完成并由 [08](issues/08-offline-build-candidate.md) 关闭；由于设备不在身边，Effort 仅剩 [09](issues/09-device-acceptance.md) 的物理验收，故当前 Status 为 `blocked`。

2026-10-17：设备可用后，用户反馈倾斜不符与游戏明显卡顿。完成[生产路径复现与静音真机性能诊断](records/2026-10-17-tilt-and-game-performance.md)，发现三 App 轴向、迷宫时间步及水池/太阳系计算成本等实际缺口；新增 [11](issues/11-tilt-and-frame-pacing.md) 持有修复，Effort 回到 `active`。历史离线完成与既有候选结果保留，不代替新缺陷的修复或物理验收。

2026-10-17 修复批：倾斜坐标和迷宫时间步已修复，太阳系增加运动渲染并在同机 A/B 中提高绘制吞吐，系统/App 阶段已拆分；详见[修复与系统成本](records/2026-10-17-game-fixes-and-system-cost.md)。水池未证明帧率收益，长合成输入与 IMU 重开新鲜度保留实际代码/诊断工作，11 不关闭；物理与无线验收仍由 09 持有。

2026-10-17：用户报告优化固件上下倾斜完全相反，进入[纵向方向纠正](records/2026-10-17-vertical-tilt-correction.md)；公共坐标的原上游依据未获当前实物确认，修正及四方向回归由 11 持有，物理验收保持开放。

2026-10-17：上下方向获得用户实物确认；继续修正左右映射并补采样无进展恢复。已确认恢复逻辑缺口，尚不能将间歇不可用归因于调试或某个硬件错误，见[本轮记录](records/2026-10-17-horizontal-and-imu-recovery.md)。

左右与无进展恢复候选 `5b8076f76` 已部署，四倾斜 App 的自动导航与覆盖恢复检查通过；追加静置显示可用状态能恢复，但有一次前台重开及唤醒后无进展恢复时序，底层原因与左右物理确认继续由 11／09 持有，不作为已完全解决。

### 2026-11-02 用户完成决定

用户确认 Badge 原生应用迁移已完成，后续不再继续；既有实现、构建和设备限制证据保留。 Spec 进入 resolved 终态；未完成票不再派工。记录：[用户完成决定](records/2026-11-02-user-completion-decision.md).


2026-11-04 15:44 UTC 仅按当前用户体验反馈重开 07 的 BLE 连接后输入／停止／返回闭环；13 持有 Mario 限定诊断，11 持有页面／Water 性能。三个切片独立形成候选，不恢复已退休迁移大矩阵。Home 仍指向 Watch Face，Launcher 是后续独立导航可用性断言。


### 2026-11-04 18:57 UTC 当前限定切片状态

恢复范围已有实际ready执行，Spec顶层状态据此改回active，仅表示07／13／11限定切片；原迁移resolved与其他退休范围保持。

| 切片 | 固定交付与实际阶段 | 未通过门槛 |
| --- | --- | --- |
| BLE连接／停止／返回 | 87d修复与30bf完整Product链均已独立接受；串行组合a8a226／integration0be140，自有完整check6649健康在途 | 当前完整检查终态、production／manifest、真实peer及物理验收 |
| Mario限定诊断 | 完整九路径efd已独立接受并串行组合9a7dea；当前target前置claimb39a已实际绑定GO | 自有fullgate、最终ELF/map、目标开销、actualBlocked与Loading/物理 |
| Water性能采集 | 私有guard仪表15a2b19／delivery3e047，作者原覆盖及新增测试通过，claimffa独立审查已绑定GO | 正式独立check、当前组合／target／开销、实际数据出口与可信基线；无FPS或收益结论 |

设备gen7保持已恢复并合法released、installed dfe600f18，缺上述候选／诊断前置；未因设备空闲而重刷旧150d或重复截图。云CI为user_disabled／ci_passed=false，PR15仍draft旧a9c9，当前新组合实际PR交付待完整本机门禁。阶段证据见[当日协调记录](../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md)。


### 2026-11-05 当前恢复前沿

BLE 07 的 gen9 同预约仍处 recovery：旧恢复包绑定gen8导致真实失败，新的gen9纯离线包已交付，独立复验与fresh父GO后才允许唯一Device Operator续恢复；不释放未知占用。Mario 13 的当前0c0完整gate失败保留，旧9a7隔离短验4项通过仅为输入诊断；正在准备当前0c0的新case／receipt／输出绑定。Water旧e908已沿现有后端显式接续到已通过九命令完整check的6cc，后续production／设备与物理条件分别保留。所有PR云CI保持user_disabled／ci_passed=false，用户最终merge不变。证据见[本轮执行记录](../039-parallel-delivery/records/2026-11-05-orchestrator-cycle.md)。

2026-11-05 21:34 活动前沿：Mario scheduler三行测试修复已不同作者正式source检查接受并串行至11bd45e，当前完整六命令gate仍待新固定输入／独立case接受；设备gen9 R1-R3恢复包已独立READY，沿同预约无刷写恢复实际在途，尚未释放。所有target／物理／production与用户merge条件继续由原票持有，旧失败／UNKNOWN不改写。

2026-11-05 当前执行：BLE gen9无刷写恢复验证后合法released，新预约health前置继续；Mario三行测试修复已独立接受/串行集成11bd并交付PR17 draft，自身完整gate仍待；Water6cc完整九命令通过后进入production前置核对。证据见[当日协调记录](../039-parallel-delivery/records/2026-11-05-orchestrator-cycle.md)，不改变各票设备/物理及用户merge验收。

2026-11-05 22:35 当前恢复已接续到gen10合法released，完整读回修复仍在途；当前Mario11bd完整gate健康执行、targetproduction前置已准入，Water6cc输入批次仅冻结等待production。最新设备与独立前沿证据见[本轮执行记录](../039-parallel-delivery/records/2026-11-05-orchestrator-cycle.md)，不以恢复替代业务／物理验收。

2026-11-07 039协作体系已由用户取消／退休；本业务不等待039机制开发、演练、自动接续或整体验收。既有业务源码、失败记录和验收条件保留，继续按实际功能依赖、当前完整检查／production候选、唯一设备数据备份／读回／回退与基本正确性推进。性能优化／测量集中收尾，不阻塞独立功能开发。
