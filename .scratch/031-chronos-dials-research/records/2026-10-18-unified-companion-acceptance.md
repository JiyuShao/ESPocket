# 2026-10-18 — 精灵与静态表盘统一验收

对应 [12](../issues/12-unified-companion-acceptance.md)。用户要求接管「设计并移植表盘切换」已完成的源码，统一编译、烧录与静音验收。该会话的完成范围是源码与 host，并非完整固件或设备通过。本轮结果按下列实际证据单独记录。

## 范围与执行边界

基于上一轮已验收四张静态表盘、底部反馈、四行 Launcher 和 registry Settings 的隔离副本，接入 Pokemon Companions。同目录并行的环形 Launcher 与产品 Settings 改版不在此候选中，也不回滚共享 checkout 的相关修改。

设备 `c60a29d3b`，只写 App `0x60000`；分区上限 `0xe00000`，后方 LittleFS `0xe60000`。NVS、LittleFS、模型、bootloader、partition table 均保留。旧普通候选 `a37684dbd` 已从设备读回核对，14,328,000 bytes，SHA-256 `ecbc06fc8df14245d7afb9b1951aec3a318c7284380497c6a3057b53cd18f9eb`。本地证据在忽略目录 `build/unified-watchface-20261018/`，原始串口日志不写入公开文档。

全程保持静音，不启动聊天或实际 HID 主机输入。合成触摸／PWR 经真实 Owner 执行，USB 硬件复位单列；不将这些操作称为物理手指或 PWR GPIO 验证。

## 构建及设备实际暴露的问题

1. 初始 App `0xea3f20`，超过分区 671,520 bytes，构建正确拒绝，未烧录。静态索引图采用 LVGL 原生无损 RLE：1,364,105 → 494,087 bytes，节省 870,018 bytes，分辨率、透明度、RGB565 像素和四张资源范围不变。
2. 第一份可启动普通统一候选 `8f80d3eee` 通过链接和启动，但精灵实际截图有损坏、时间停留 `00:00`，长按输入亦出现 timeout／清理 internal。该候选不作为验收完成结果。未压缩精灵的对照也复现过长按失败；增加串口诊断后的三轮长按通过，仅属诊断，不能替代最终普通镜像复验，也未放宽固件超时或错误分类。
3. 实际 LVGL 软件渲染回归在未修复变换路径触发 `decode_indexed_line` 越界／ASan 失败。逐行 ARGB 源图无法直接满足缩放／旋转采样；在真实绘制 Owner 请求完整源图，仅为有变换的索引图生成完整 ARGB，平面图片继续紧凑图＋单行解码。受维护补丁准确应用于隔离副本，原 managed components 不手改。
4. 实际日志明确拒绝动态值 `${image.espocket.companion.digit_…}`。模板语法被错误用于要求已注册原始资源 ID 的 binding API；时钟帧和精灵帧均改用原始 ID。生产资源清单的全部帧注册检查及 Shell 实际更新回归先失败、修复后通过。
5. 选择器实际帧暴露精灵根容器的方形黑底；首次尝试的 `bgOpacity` 不受锁定版接口支持，普通 v7 截图仍复现。最终移除实心 `shell.petPage` 引用及未使用主题键，让透明圆形底图直接叠在选择器背景上。完整资源编译还暴露 `companion_resources()` 16,640-byte host 栈帧；改为 reserve 后逐项构造，资源保持一致，新增完整清单 4 KiB 栈帧门槛并通过；最终源码用真实 Xtensa 编译参数另测 `companion_resources()` 为 96 bytes。v6 在普通候选归档前停止，未部署；最终修正版从新隔离目录构建。
6. 临时诊断首次烧录在校验未完成时被我方复位采集干扰，保留失败，不计通过；重新独占串口完整写入／校验通过后才测试。截图工具也调整为传输后立即 release，避免截图会话跨后续输入占用资源。

## 离线验证

实际编译锁定 LVGL、RLE、allocator 与软件绘制，比较 I1／I2／I4／I8 和完整 ARGB 的逐像素结果，涵盖部分行、奇数宽度、缩小／放大、旋转、父容器缩放、裁剪、文件图、错误压缩长度／流、解码及完整 ARGB 分配失败、重复关闭释放。Host 以 ASan 检查实际越界；原逐行测试本身不足以确认变换正确，故保留最初失败证据。

设备测试客户端新增拒绝实际 `Failed to apply batched binding update` 日志的回归，防止 Owner 快照健康时把缺图／错误绑定误判为可视化成功。它与资源预算分类分开，不改变产品接口。

共享 checkout 的 v7 检查通过：21 组共 340 项（各 Owner 135 项、跨模块 205 项），2 项环境跳过。v8 加入输入推进回归后重新运行 `python3 scripts/check.py`，21 组共 341 项（135＋206），2 项环境跳过；Markdown 444 份及 `git diff --check` 通过。早期在新增栈门槛尚未修复时失败的完整检查另保留，不计为最终通过。

## v7 普通构建身份（长按未通过）

- image identity `6b4a776ff`；App 14,496,432 bytes，SHA-256 `e73e84e5fd405c9a71646d681ad2af250923c29391c9231cc71205750f2fec91`。
- App 分区余量 183,632 bytes，约 179 KiB；未扩分区。后续新增资源须重新完整链接预算。
- 输入 fingerprint `1ae0210b95873f91fa420814f37887bf3adbabf99b9273ef78829aa61f27605f`。隔离源码 `/private/tmp/espocket-unified-watchface-source-v7-20261018`，完整候选 `/private/tmp/espocket-unified-watchface-build-v7-20261018/candidate/`，含 lock、配置、补丁字节与摘要、资源／生成器摘要、App 与 ELF。
- 静态 DIRAM 246,057 bytes、IRAM 16,384 bytes、External RAM 14,448 bytes、RTC 36／24 bytes，与第一份统一候选及此前静态普通候选一致。它们不是运行时 heap 的余量；启动 heap 单列记录。
- candidate manifest 保持不可变的 `deployed:false`／`physical_validation:false`；实际写入和设备证据在本轮独立报告中，不回写或冒充发布签名。

v7 完整烧录校验与启动通过，实际 Sound 页确认 Mute On，真实选择器截图确认精灵像素与时间已恢复；但三轮严格长按在首轮仍报 `Synthetic input tick failed: timeout`。将客户端静默窗口从 1.6 秒延长到 4 秒的差分仍失败，不能仅以减少查询掩盖问题。后续整轮验收因此停止。

## 输入阻塞定位与 v8 修正

临时低干扰诊断 `c622d3284` 只在序列完成／取消后输出内存计时。静默条件下六轮长按通过；持续请求快照则复现：触点注入约 0.2–0.4 毫秒，第二个按住点之后 worker 出现 1,352 毫秒空档，松手尚未投递即超时。快照回调在同一 USB worker 同步等待 Owner；页面创建／更新期间等待会阻塞该 worker 的输入推进。诊断通过不作为普通候选通过。

实际生产构造回调及真实 `TouchInputSequence`／`OwnerSnapshotQueue` 的 host 回归先失败（Owner 延迟 1.7 秒时触点 0、取消 1 次），修正后通过。快照等待期间继续调用既有 `tick_test_touch()`，仍由同一 worker 执行，不引入第二输入线程，不延长输入 500 毫秒 grace 或快照两秒截止；输入失败原样返回并记录严格错误标志。回归同时检查 Owner 不返回、已过期输入和正常松手。

v8 冻结副本仅加入该修正、上述背景修正与回归，保留独立输入与补丁清单。完整构建通过：普通 image identity `507968166`，App 14,496,304 bytes，SHA-256 `72a3fccff7978c6670f7d3662819bf470213e32c6e99319a2e244123a5a93d8c`，App 分区余量 183,760 bytes。输入 fingerprint `b397d5fa721bbfbf62b378094a119bafbd2ccb68fae96e7c0478d75b8a594fc5`；冻结源码 `/private/tmp/espocket-unified-watchface-source-v8-20261018`，候选归档 `/private/tmp/espocket-unified-watchface-build-v8-20261018/candidate/`，manifest 保持 `deployed:false`，设备部署证据独立记录。

普通 v8 完整烧录与启动通过，真实 Sound 页再次确认 Mute On。原始静默三轮长按全部通过；但五轮持续快照查询的压力复测在第三轮出现 LVGL 清理锁失败／`internal`，故不计整体验收通过，继续诊断。实际选择器帧已确认方形黑底消失，精灵与时钟正常；其后整轮设备结果仍待补录。

低干扰 v8 诊断 `20da41943` 再次在持续查询中复现：注入耗时约 0.2 毫秒，松手前 worker 空档 919 毫秒，最终 timeout。USB worker 原优先级为 3，目标 LVGL／显示任务为 6；v9 将测试 worker 使用显示适配器的默认调度优先级，保留每轮 20 毫秒读取等待与全部原截止时间。该调整只影响测试输入调度，不改物理输入或手势判定；是否修复以普通候选十轮压力复测为准。

v9 完整构建及完整 host 检查通过（21 组共 341 项，2 项环境跳过）。普通 image identity `80bafd5cd`；App 14,496,304 bytes，SHA-256 `885b0a05b6af9cbe32f1fdd2fc0843b7b56e8a1a6282d6fe1231cf29df468f97`，分区余量 183,760 bytes。输入 fingerprint `3132607c91d96c384a9df4f17274a38dc3d53f4ba6ceb42644cb29e3b42e92de`。冻结源码 `/private/tmp/espocket-unified-watchface-source-v9-20261018`，候选 `/private/tmp/espocket-unified-watchface-build-v9-20261018/candidate/`。完整写入校验、USB 硬件复位启动和 Wi-Fi 取得地址通过，实际 Sound 页确认 Mute On。相同普通镜像连续十轮零静默窗口快照查询压力通过，输入 deadline、清理错误检查和快照两秒上限均未放宽；对照 v8 的第三轮失败，该单变量结果支持 worker 调度优先级不足是剩余空档来源。三轮原始长按及表盘、App、系统回归继续单列。


## v9 表盘与 Native App 静音验收

首次普通 v9 启动的实际 `started` checkpoint：internal free 19,327 bytes、minimum 14,023、largest 8,192；DMA free 11,539、largest 8,192；PSRAM free 5,304,264、minimum 4,833,704、largest 4,849,664。Wi-Fi 使用 10 个 static RX buffer 并取得地址。内部连续块仍较紧；未启用完整资源 trace，`resource_budget_validated:false`，不将成功启动或后续生命周期通过写成完整动态 RAM 预算通过。

普通 `80bafd5cd` 的三轮原始长按全部通过；另十轮连续快照压力全部通过。五项选择器已检查移动取消、静止长按、循环／上一项、Quick Settings 覆盖恢复、边缘横滑不触发 Back、PWR 确认后再次息屏／唤醒及点击确认。Pokemon Companions、TIGER、Blue Arctic、A Clean Outline、BatSlap 全尺寸与选择态实际 RGB565 帧均已保存并人工查看。

精灵完成摸摸、投喂、移动取消、长按、Quick Settings／Card 覆盖恢复及息屏轮换。九帧顺序为 `133 → 143 → 1 → 4 → 7 → 25 → 54 → 94 → 133`。初版 Pillow 最近邻参考与 LVGL 像素中心不同，固定坐标匹配仅 0.72–0.86；该工具失败保留，没有放宽 0.99 门槛或搜索偏移。改用相同锁定补丁版 LVGL 9.5.0、实际生成的索引资源、RGB565、相同整数缩放／pivot／antialias 后，九帧角色均逐像素一致；初始、动作前后及覆盖恢复五帧也均为 1.0。设备处于夜间，匹配针对夜间待机帧，不据此声称白天动画已验。

八个 Native App 均通过打开、前台稳定、全局 Quick Settings／恢复和 Home 退出：BLE Remote、Brick Breaker、Bubble Wrap、Calculator、Gravity Maze、Solar System、Pinball、Water；分别 11、12、12、12、11、12、14、17 步。每个 App 的十秒观察期内 QMI8658 重初始化计数均为零；这不是 FPS 或实际倾斜方向测量。Water 还通过自动息屏与原 App 唤醒恢复。八张实际前台截图已拼图查看；BLE Remote 不配对、不发送主机输入，音效类交互保持系统静音。

本地证据位于 `build/unified-watchface-20261018/`：`faces-v9.log`、`native-v9.log`、`native-v9-review.png`；具体步骤与帧归档在对应 `switching-14271836…`、`full-c90b6733…`、`inspect-c3be51b3…`、`actions-1597729f…`、`rotation-cb34ddc5…` 和 `native-apps-977d6469…` 报告内。系统套件、Wi-Fi 和复位持久化单独记录。

## 系统回归配置与失败保留

普通 v9 标准 navigation 35 步通过。紧接的 `cards` 套件首步失败：预期 `app_card.left`，实际 `shell.battery`。核对冻结 `sdkconfig` 与实际 `init_card_samples()` 后确认 `CONFIG_ESPOCKET_M8_CARD_SAMPLE_TEST` 未开启，该套件依赖临时 Native／Runtime 示例 Card 夹具，不适用于本普通候选；不能把它改成通过或伪造 Card 配置。失败保留在 `regression-f5730a79…/cards/20261017T200811Z-2a5e09bd…`。本地后续 runner 在开始前核对候选配置，将此专用套件明确列为 `NOT_APPLICABLE`，实际 Battery／Brightness Card 由普通 `surfaces` 套件验收，不改固件或放宽状态断言。

继续同一普通 v9：resources 三轮 47 步、apps 56 步、surfaces 22 步、store-online 9 步均通过，分别位于 `regression-d7677e54…`。覆盖 Native／Runtime Root／Detail、Root 无 Back、延后 Back 允许／取消／超时／过期回调、原 Running Instance 息屏恢复和新实例清理、系统电池／亮度 Card 边界、Quick Settings→Settings、Launcher 滑动取消误点、实际在线索引刷新、Store 停止／重开。严格错误检查保留动态 binding／LVGL 清理错误，不以 Owner 快照正常掩盖缺图；没有启动聊天或下载替换用户 Runtime 包。

同一报告内 Settings 亮度套件 107 步通过，包括 100 次交替拖动；每次均到达真实 Display Owner，总计 296 次亮度调用，单次拖动 2–4 次，没有操作未送达或服务超时。坐标来自已核实 registry Settings profile，未改用并行产品 Settings。加上独立 navigation，本普通候选六个适用标准套件共 276 步通过；专用示例 Card 夹具不计入。

Wi-Fi 专用路径也通过：实际 Settings 显示已连接、可用网络扫描返回 10 个 AP，Quick Settings 显示 Linked；三张实际帧均已查看。记录位于 `wifi-72741a91…` 与 `wifi-v9.log`，不修改凭据、开关或保存网络列表。

## 硬件复位恢复与采集工具边界

普通 v9 共完成四次 USB 硬件复位启动，各次均观察到 `ESPocket started`、Wi-Fi 连接并取得地址，static RX buffer 均为 10；启动证据在 `boot-v9-1` 至 `boot-v9-4`。第二次启动本身通过，但第一次持久化采集在两个 On 快照后刚好发生实际 Off，随后截图正确拒绝 `invalid_state`；保留 `persistence-v9` 与 `restore-eb6778a4…` 的失败，不计恢复通过。

本地 boot 工具原来只在一次串口读取中寻找完成标记；标记分段时，最终合并日志虽可判定启动成功，工具却继续等到 55 秒，错过亮屏窗口。改为在累计字节中识别标记，仍保留 55 秒上限和启动后四秒观察，不修改固件息屏计时、不吞掉截图拒绝。补充两次复位的 `persistence-v9-b` 全部通过：复位前及第 3／4 次启动的实际帧结束均为 On，角色均为 54，与相同 LVGL／生产资源参考的固定坐标像素匹配均为 1.0；不存在额外 Off 导致的合法轮换。最后的 Sound 实际页已再次查看，Mute 为 On，未播放音频。

四次启动均在系统完成前约 6.5 秒出现一次 `Failed to read touch data`，对应 Display touch 读取告警；已记录计数，启动完成后采集窗口未重复。此事实不影响上述启动／合成输入判定，也不被当成物理触摸已通过或已修复；真实触摸与 PWR GPIO 继续单独待验。

## 最终交付

设备保留普通 `80bafd5cd`，没有临时诊断日志或 UI probe。最终实际 Sound 页复核 Mute On；Display Owner 确认逻辑亮度 20%（由候选 20–100 硬件范围换算为 36），Quick Settings 实际帧显示 20%／Linked，返回 Pokemon Companions Watch Face 并检查稳定。最终两张实际帧已查看，位于 `final-7c67a057…`，没有恢复并行 Launcher／Settings 或改写用户文件系统。

本地 `device-acceptance-v9.json` 汇总并核对 22 份实际通过报告及候选身份，明确未验边界；`device-gallery.html` 汇集本普通候选的 66 张实际帧，未混入旧版本、诊断镜像或失败尝试的截图。可恢复旧普通 App 备份继续保留；候选不可变 manifest 与实际设备验收报告分开。

## 保留的验收边界

物理触摸和 PWR GPIO、面板最终主观配色、实际游戏 FPS／倾斜方向、聊天／防回音／打断和声学播放不在本轮静音自动验收中。夜间设备只验证实际夜间规则，不能借用 host 时间模拟宣称白天动态、真实 30 分钟或跨日条件已在设备通过；持续亮屏轮换、跨日陪伴、电量变化与故障 catalog 专用镜像继续保留对应待验项。
