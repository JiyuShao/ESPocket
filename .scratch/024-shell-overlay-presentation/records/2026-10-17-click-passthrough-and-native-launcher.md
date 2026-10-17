# 点击透传与 Native Launcher 故障修复

## 范围与授权

2026-10-17 用户报告 App 点不进去、新 Native App 不可见，并补充除下拉 Quick Settings 外点击普遍失效。用户要求继续自主诊断、部署和测试；聊天因安静环境暂不测试。设备为 `c60a29d3b`，USB `/dev/cu.usbmodem2101`。只写 App 分区 `0x60000`，不擦整片 Flash，不覆盖 NVS、LittleFS、模型或其他分区。

## 可重复故障与根因

- 普通 `apps` 自动回归在 `Native Root` 失败：预期 `espocket.app.hello/root`，实际仍为 Launcher。复现镜像 `8066d1959`；本轮失败 attempt 为 `/private/tmp/espocket-click-resume/20261017T052438Z-6673cd16-9177-4a79-8265-09fc9c504fdf/report.json`。
- 诊断镜像 `d76b40415` 收到完整 PRESSED／SHORT_CLICKED／CLICKED／RELEASED，`moved=0`、`suppressed=0`；事件命中全屏 `0,0–465,465` 的可点击对象，没有事件回调，父节点为不可点击的系统层。原始日志在 `/private/tmp/espocket-click-target.log`。
- Quick Settings 的关闭占位页 `quick_settings_closed` 挂在 SystemTop。它只声明 `hidden=true`，没有关闭点击；真实 GUI mount 会清除活动 screen 的 HIDDEN 标记，所以空页成为底层按钮的输入遮挡。下拉手势来自 Display 事件，仍能工作。
- Native App 不可见是独立问题：System 的动态列表只承认 Runtime package receipt，Shell 投影还额外要求 `runtime=true`，将已安装且可见的 Native App 全部排除。改为保留固件安装的 Native App；Runtime 仍要求身份／版本／实际包验证匹配。

## 修复与回归边界

- 关闭占位页明确 `clickable=false`、`scrollable=false`，与既有空 Overlay 的透传规则一致。不绕过正常 GUI action routing。
- 撤销诊断期间移除 `lv_indev_wait_release`、重置 pointer epoch、提前清空 suppression 的试改；保持系统手势取消点击契约。
- 保留真实 release sample 可能为 `(0,0)` 的修复：只在持续按下样本间计算移动距离，避免静止点击被误判拖动。实际 LVGL event dispatch 边界回归覆盖正常点击、拖动和零坐标 release。
- 动态 Launcher action 只保留带 path 的订阅；检查订阅失败并清理连接／callback owner。失败注入覆盖该获取点。
- 资源回归在修复前明确失败于 `quick_settings_closed`；修复后通过。生产 System admission 方法回归覆盖 Native、有效 Runtime、缺 receipt、版本失配、包失效及开发者模式。
- 原始 managed components 未修改；临时点击对象/action 日志不进入最终源码。

## 构建过程

首次正式构建在 CMake 的 sysctl 检测处被本机沙箱拒绝；重试副本使用相同配置与修复源码。第二次在归档 GUI interface 静态库时因磁盘空间不足中断。清理失败副本和旧诊断的可再生 build 后，使用既有构建模块的输入指纹、锁、配置、麦克风、字形及组件路径检查，从第二份冻结副本增量续编；成功归档前再次复核输入。未将手工改动过的诊断副本冒充正式候选。

## 点击修复候选验证

- 全项目 `python3 scripts/check.py` 通过：21 组、296 项（常规环境跳过 LittleFS 两项；已用已有构建的 LittleFS 专用环境分别补跑通过）。`git diff --check` 通过，源码中临时 `InputDiag`／`action received` 日志已移除。
- 正式候选：`/private/tmp/espocket-click-final-20261017b/candidate`，镜像 identity `51d567713`，App 12,742,496 bytes，14 MiB App 分区仍余约 13%。116 个 artifact 的大小及 SHA-256 全部核对通过；修复源码与冻结副本匹配；临时 Render Profile 关闭。
- 输入 fingerprint：`f1d176ceaa681ed6478a2741c6afb8cc6a99e3b78a6965fc8d754806b3501188`。
- candidate manifest SHA-256：`3ff526e0ad4f7997edf29eefeaa4d62b86ad690b53766e6c329ee392be0483ff`。
- App 分区部署成功，esptool 校验通过；设备确认 identity `51d567713`。候选 manifest 的 `deployed=false`／`physical_validation=false` 保持构建时事实，部署证据单独记于本记录。
- `apps` 合成输入回归 56 步通过，覆盖 Native／Runtime、详情、Back、确认弹窗、超时、息屏／唤醒、Home／重开。报告：`/private/tmp/espocket-click-final-tests/20261017T054523Z-0f68634f-93fd-4fb0-a05e-a19b4fc04698/report.json`。
- `surfaces` 合成输入回归 22 步通过，覆盖 Quick Settings→Settings、收起／Home、Launcher 手势取消与正常翻页。报告：`/private/tmp/espocket-click-final-tests/20261017T054749Z-491ec59f-6b27-4e19-b17f-a36bb2101979/report.json`。

## Native App 资源故障与回归

新 App 启动 sweep 在 BLE Remote 失败：Launcher 点击已进入启动，GUI parser 拒绝 `font: default`，随后 Core 正常回滚启动。失败报告：`/private/tmp/espocket-native-launch-final/report.json`；日志记录 `Field 'font' must use '${font.<id>}'; direct resource ids are no longer supported`。该失败没有被 Apps／Surfaces 的通过覆盖。

在 `test_gui_parser_allocation.py` 复用实际锁定版补丁 GUI parser，增加遍历全部 Native App `resources/gui.json` 的回归。修复前稳定发现 BLE Remote、Brick Breaker、Gravity Maze、Pinball、Solar System、Water 六处同类错误；将各 App 自有资源改为 `${font.default}` 后，实际 parser 的全部三项测试通过。产品已有 default font 注册，不增加平台 App identity 特判，也不修改上游 parser 接受规则。

## 资源修复后的统一候选

- `/private/tmp/espocket-native-font-final-20261017/candidate`：identity `6e8ed02e2`，App 12,743,536 bytes，14 MiB App 分区余约 13%。116 个 artifact 的大小与 SHA-256 全部匹配，18 个修改／新增的 firmware 文件与冻结副本逐字节匹配。诊断 Render Profile 关闭。
- 输入 fingerprint：`ae55c66cb297df3d39c81c15dbafece97660861adfe24fa0f898ad44e008e7d2`。
- candidate manifest SHA-256：`022fa3c6760b3c672ecb557606a12c2d0d1c546a227b6d86ebf2add2c61f1d45`。
- 全项目检查 21 组、297 项通过；默认 Python 跳过的两项 LittleFS 回归，使用该候选的 LittleFS 专用 Python 分别补跑通过。日志：`/private/tmp/espocket-native-font-host-check.log` 与 `/private/tmp/espocket-native-font-littlefs-check.log`。
- App 分区部署与 Flash hash 校验通过，设备 hello 确认 `6e8ed02e2`。会话中断后临时构建／脚本目录已不在本机；源码及设备镜像仍在。后续日志改存 checkout 内被 Git 忽略的 `build/native-device-20261017/`，关键事实继续提炼到此记录。

## BLE 初始化崩溃

`6e8ed02e2` 的真实启动回归在 BLE Remote 首次打开时复现设备重启：页面已解析并挂载，HID 初始化进入 BT controller／PHY 后触发 `spi_flash_disable_interrupts_caches_and_other_cpu` 的 `esp_task_stack_is_sane_cache_disabled()` 断言。栈地址为 PSRAM 范围 `0x3ce12…`。失败日志与报告保存在 `build/native-device-20261017/attempt-01/`。

实际 BoardEndpoint 使用独立 `hid-owner` 线程执行 `MouseIface::open()`、设备管理和关闭，原 6 KiB 栈显式放在 PSRAM。BLE 初始化及 NVS 操作可关闭 Flash cache；改为同大小内部 RAM 栈，不改 Core 或 GUI 线程栈，不放宽 ESP-IDF 的 cache 安全检查。生产 endpoint 回归的 HAL open 边界断言 Owner 的栈分配能力：修复前失败，修复后通过，仍覆盖配置失败、暂停、会话失效、停止期间启动和失败后重试。NimBLE 自身沿用 IDF 的普通内部栈任务，外部动态数据分配配置不改。

`attempt-02` 在重启后的第一条 hello 超时，未进入 App 测试；`attempt-03` 成功显示打砖块，但脚本误把 App 内 PWR Home 当作息屏，因错误预期失败。该项是测试错误；修正为等待实际闲置息屏后，用新的 attempt 重测，不改产品 PWR 语义。

## 六 App 基线及重力迷宫可见性

`6e8ed02e2` 的 `attempt-04` 对打砖块、泡泡纸、重力迷宫、太阳系、弹球、水池各完成 10 秒运行、Root 截图、Quick Settings、真实闲置息屏／唤醒、收起恢复和 Home。Owner 状态回归通过，不代表像素和玩法自动通过。

人工检查渲染截图发现重力迷宫没有滚珠和目标洞：两个对象移除全部 LVGL style 后仅设置背景颜色，没有将默认透明背景改为可见。生产 content 的回归验证两个玩法对象与背景不同、完全不透明且位于实际 model 坐标；修复前失败，增加 `LV_OPA_COVER` 后全部三项重力迷宫测试通过。该发现说明只有 foreground/page 状态不足以验收新 App。

首份 HID 构建在发现显示问题后停止，保留其输入／日志；新隔离候选同时包含 HID 内部栈和重力迷宫显示修复。原始 managed components 未改写。旧临时 sdkconfig 已不在本机，使用仓库现存 `m6-normal` 的完整板级 profile 重建输入，由产品 builder 应用并复核正式 storage／audio／HID／性能配置；不使用禁用 HAL 的根目录旧 sdkconfig。

## Native 合成输入验收链路

`attempt-05` 的脚本试图在一个序列中发送两次按下／释放，被既有协议正确拒绝为 bad_request；不放宽协议格式。`attempt-06` 使用正常单击仍无法从太阳系菜单进入球体：Shell 的 `inject_synthetic_touch(first)` 在每次按下前调用完整 gesture reset，递增 Native delivery epoch，真实 NativePointerDelivery 因此要求新的全释放帧，吞掉整个点击。此链路没有修改物理触摸，但会令 Native App 的合成 UI 验收失效。

修复只在合成序列开始时清掉旧 pending intent，由既有 Press 处理初始化手势，不撤销已全释放的 Native mount epoch；取消／异常结束仍保持完整 reset 和释放屏障。新增回归实际组合 Shell 注入方法、gesture handler 与锁定版 NativePointerDelivery：修复前按下被 cancelled，修复后能交付，同文件取消、覆盖、双指、缓存投影回归均通过。

冻结的第二候选已完整保存在 `build/native-device-20261017/candidate-v2-before-input-fix/`。随后在隔离工程内明确记录这两个文件的诊断差异，进行增量诊断构建；该可变工作副本不作为最终冻结候选，不覆盖已归档的原候选。最终会用包含全部修复的新输入重新构建。

## Native 输入的中立帧准备

诊断镜像 `d86d4a0b2` 已通过 App 分区写入与 hash 校验。Settings/Sound 截图确认 Mute 开启，后续保持安静。蓝牙遥控打开并稳定运行，没有再触发 PHY/NVS 初始化重启；重力迷宫截图确认滚珠和目标洞可见。

`attempt-07` 的正常单击与 `attempt-10` 的 640 ms 按下均无法进入太阳系球体。`attempt-09` 的 Owner 状态及打开返回通过，但画面对比确认 BLE 菜单、打砖块、泡泡纸和弹球都没有实际响应，故不能将该报告的 PASS 视作玩法通过。

只在隔离副本加入 `[DEBUG-native-f1]` 限量输入日志，镜像 `fc8e477c8` 的 `attempt-11` 记录到原始按下帧有效、epoch 非空且 Native root 可见，但 delivery 为 cancelled；释放时解锁，随后硬件 cache 回到无效 sequence 0。重启日志进一步记录 CST9217 首次读取返回 `ESP_ERR_INVALID_RESPONSE`，该中断控制器在静置、没有真实触摸报告时未产生有效硬件样本。不能将无效硬件 cache 当成松手，也不能放宽 Native 释放屏障。

实际 Test Adapter 的 TouchInputSequence 增加可选中立帧准备 callback：在同一输入占用期间，先以至少 40 ms 间隔投递两份新的空触点样本，再投递原请求的按下／释放。System 装配通过既有 Shell 注入方法初始化 gesture 元数据，准备期间不注入 LVGL pressed point。单手势协议格式不变；准备失败或取消仍走相同 cleanup 后才归还输入 slot。没有修改物理采样、传感器驱动或 App 的取消规则。

回归实际执行 TouchInputSequence、锁定版 NativePointerDelivery 和太阳系菜单 Input，从启动时无效硬件样本开始，修复前选择断言失败；修复后菜单选择成功，并覆盖准备失败、取消与 slot 清理。临时日志只属于诊断副本，最终冻结构建必须使用干净生产输入。

准备帧诊断镜像 `fae1961f1` 的 `attempt-12` 共 39 步通过：四球体各进入、稳定渲染、拖动、Edge Back，水池运行及拖动后返回 Home。截图已检查四种不同贴图、水面和船体变化。水池前后截图均显示采样可用，先前单帧“倾斜不可用”不能证明持续传感器故障，也不能用本轮静置采样关闭轴向和漂移验收。

## 首个冻结候选

- 输入副本：`/private/tmp/espocket-native-final-20261017`；持久归档：`build/native-device-20261017/final-candidate/`。
- 镜像 identity：`aed607cd8`；App 12,732,256 bytes；SHA-256：`9f22f5169929711bff34c047f819f55c097617ed43f48541d2563654f9cb5998`。
- 输入 fingerprint：`1571c669798840da5c8543dd90e823c515bb0b107f61ffbde12c27543f329412`。
- manifest SHA-256：`f890a75490cae748aad2bf8ac727812c397ae8c1e1d3512476c9249ff7e9dc3b`。
- 116 份 artifact 的大小/hash 完整匹配；29 个修改／新增 firmware 文件与冻结副本逐字节匹配；App 镜像不含 `[DEBUG-native-f1]`，Render Profile 关闭。原始 managed components 未改写。
- 全项目 `scripts/check.py`：21 组、300 项，通过；默认跳过两项 LittleFS，在最终构建的 LittleFS 专用环境分别补跑通过。Markdown 381 文件检查通过。

`aed607cd8` 已完成 App 分区写入、Flash hash 校验与设备 hello；Settings/Sound 截图确认重启后 Mute 仍开启。`final-lifecycle` 的蓝牙遥控、打砖块和泡泡纸各十次打开／关闭及覆盖息屏恢复通过。重力迷宫在 10 秒运行后的截图传输期间正常息屏，随后 Quick Settings 输入返回 invalid_state；失败最终 snapshot 明确 display=false，无重启。截图传输是观测，不应保持亮屏；脚本改为截图完成后按实际 snapshot 唤醒，并用独立 `aed-resume-lifecycle` 补跑后三类游戏／玩具及太阳系。

游戏触发音效时出现 `AudioPlayback:GetMute: service is not running` 的非致命跳过日志，未导致 App 退出；没有播放声音来验收，也未将静音运行计作音效效果通过。该限制继续归 028/09。

## 重力迷宫采样更新与触摸序号解耦

补查生产模型发现：`advance` 在 pointer 无效、取消、等待释放或 sequence 重复时直接返回，连有效的新 IMU 样本也不会消费。CST9217 是中断采样，未触摸时 pointer sequence 可以保持不变；因此该模型把真实倾斜错误地依赖于触摸报告。新增回归实际执行生产模型，从无效 pointer cache 开始，输入新的 IMU 样本并保持触摸序号不变；修复前滚珠位移断言失败。

修复仅位于 Gravity Maze App：有效 IMU 样本按采样 Session 的独立 freshness contract 继续推进，不受 pointer 取消或重复序号限制；取消触摸仍禁止 fallback 触点，零 elapsed 不推进物理状态。对应四项 App 回归通过。本次仍不能验证真实轴向、手感或校准效果。包含该修改的新冻结候选与后续设备结果完成后补充。

## 统一候选 v2

- 冻结输入：`/private/tmp/espocket-native-final-v2-20261017`；持久归档：`build/native-device-20261017/final-v2-candidate/`。
- 镜像 identity：`ddeec4ed4`；App 12,732,912 bytes；SHA-256：`2a5506e87f8f36f01c4c939358e83daff8defa7e5771e0cd3eca5289ceff485c`。
- 输入 fingerprint：`a7c2669859836ccc735aba198c8ba8e4602cbf41f0656a6f77ac89ed43f092a3`；manifest SHA-256：`01fec209f6f00de199f3b22257babc93f3342d63484ca69bc76b85f18bd3745d`。
- 116 份归档的大小/hash 完整匹配；31 个修改／新增 firmware 文件与冻结输入逐字节匹配；镜像无诊断标签，Render Profile 关闭。
- 全项目检查 21 组、301 项，结果 OK，默认 Python 跳过两项 LittleFS；这两项已在首个冻结候选的专用环境分别补跑通过。本次仅改 Gravity Maze 模型与测试，文件系统输入未变。日志：`build/native-device-20261017/final-v2-host-check.log`。

`v2-source-comparison.json` 对照两个冻结输入：139 个 Native App 文件中仅 Gravity Maze 模型及对应测试不同，其余六个 App 源码／资源相同；88 个 Runtime App 文件相同。224 个 component 文件仅三个 Board Manager 生成文件有工作目录路径差异。sdkconfig 经工作目录路径归一化相同；锁文件依赖版本、hash、来源相同，仅 workspace 计算的 manifest_hash 不同。此前六个 App 的详细证据保留镜像身份，不宣称在 v2 重跑了这些详细路径。

## 首个冻结候选的补充设备结果

`aed607cd8` 的 `aed-resume-lifecycle/report.json` 通过 324 步：Gravity Maze、Orbit、Pinball、Water 各十次打开／Home／重开，包含 Root 稳定运行、Quick Settings、实际闲置息屏、PWR 唤醒、收起恢复。因此结合 `final-lifecycle` 已通过的前三个 App，各 App 十次打开／关闭及这组 Root 恢复路径均有证据；原先被截图耗时中断的尝试继续保留 FAIL。

`final-games/report.json` 46 步通过，截图核对：BLE Remote 菜单和空中鼠标模式能切换；Gravity Maze 的球和洞可见；Brick Breaker 点击启动后生命从 3 变为 2，说明进入运行并发生失球，截图时已回到待发球状态；Bubble Wrap 中央泡泡消失、剩余数从 19 变为 18；Pinball 从待开始进入运动画面并显示得分 10。未据此推断完整关卡或 HID 电脑输入通过。

`final-interactions/report.json` 43 步通过；截图核对月球、地球、太阳、木星的不同贴图及拖动前后变化，逐个 Edge Back 返回菜单。月球详情覆盖→实际闲置息屏→唤醒→收起后仍为同次 `globe` 页面。Water 拖动前后截图可见水面与船体变化，采样可用提示持续存在。所有输入均为设备 Test Adapter 的合成输入，没有人工触摸、摇动设备或配对主机。

同一镜像的标准 Apps 56 步、Surfaces 22 步全部通过，覆盖既有 Native／Runtime Root、Detail、Back 拒绝／确认／超时、Home 后新实例，以及 Settings、Quick Settings、Card、Launcher。证据：`build/native-device-20261017/final-standard/`，总调度报告 `aed-resume-run-report.json` 为 PASS。

## 统一候选 v2 部署

设备 `c60a29d3b`，USB `/dev/cu.usbmodem2101`。按本会话的测试／部署授权，只将最终 App 写入 `0x60000`；没有写入 NVS、LittleFS、models、bootloader 或分区表。`final-v2-flash.log` 确认写入 12,732,912 bytes，Flash hash 校验通过并重启。`latest-sound` 的设备 hello 核对 `ddeec4ed4` 成功；Settings/Sound 截图确认 Mute 仍为开启，全程未做音频播放、聊天、HID 配对或真实电脑输入测试。

最终镜像 `latest-open/report.json` 116 步为 PASS：七个新 App 各重新启动成功，Gravity Maze 十次重开，包含稳定运行、Quick Settings、真实闲置息屏／唤醒、收起恢复与 Home。迷宫截图核对球／洞可见，Launcher 第二页截图能看到 BLE Remote 和 Brick Breaker。其余六个 App 详细交互与十次重开沿用上述 `aed607cd8` 证据，并有冻结输入等价核查，不改写原结果的镜像身份。

v2 首次标准 Apps 回归在 Native Hello 的一次 80 ms 合成单击未触发启动，最终仍在 Launcher，没有崩溃、重启或 inputBusy 遗留；原报告保留 FAIL（`latest-standard/20261017T074237Z-9810386b-abed-4272-a60d-30026fc7f414`），不能写成套件全绿。失败后的截图确认 Launcher 第一页与 Native 行位置正确；同一位置再次单击启动成功。独立 `probe-page-transition` 连续十次“Launcher 第二页→Home→第一页→立即单击 Native”全部通过，尚未复现原单次未触发，根因未确认，不将它归因于已修复的字体／准入错误，也不无证据修改产品输入逻辑。

在相同最终镜像独立重跑：标准 Apps 56 步、Surfaces 22 步均通过，保留于 `latest-standard-retry/`，未改测试协议或添加自动点击重试。最终回到 Watch Face，inputBusy=false。原单次未触发保持未定位事实，不因后续通过删除失败，也不外推成所有物理快速点击均可靠。

该记录不关闭物理触摸、IMU 轴向／漂移、真实 HID 配对、完整玩法、音效或聊天验收。
