# 2026-10-18 — 环形 Launcher 接管与统一候选

## 授权与归属

用户要求「重设计 Launcher 交互」完成后由本会话接管统一烧录验证。已读取该会话完成交接及 [034 离线记录](../../034-radial-launcher/records/2026-10-18-radial-launcher.md)；其原任务未访问设备、未完整构建成功。新增统一验收由 [035/02](../issues/02-unified-build-device-acceptance.md)持有，构建证据回链 [034/01](../../034-radial-launcher/issues/01-radial-launcher.md)。用户的最新授权取代 035/02 此前不合入环形 Launcher 的范围限制。

## 冻结输入

来源 `/private/tmp/espocket-product-settings-source-v7-20261018`，基于已完整构建并部署的 Settings v6 冻结来源，仅叠加 Launcher 实现、相关 host tests 与设备 profile。共享 GUI 按解析后的 JSON 核对，只有 `launcher`、`launcher_region`、`launcher_item` 三项 asset 变化；两套主题只有四项 `shell.launcher*` style 变化，其他语义内容与 v6 一致。保留五项表盘、Companion、Settings R4、存储与 BLE 修复、既有 App 和底部反馈。

交接记录中的 GUI／主题字节属于较早的快照，随后 Companion 的独立样式已被移除；没有盲目恢复这些旧资源。此次以当前字节与 v6 的上述语义差异为边界，完整 SHA 清单保存在 `build/product-settings-device-20261018/freeze-v7.json`。

旧 v6 的完成候选、源码与不可变输入完整移到 `/private/tmp/espocket-product-settings-build-v6-completed-20261018`。旧 manifest 保留历史构建路径与内容，当前部署索引指向归档位置。独立 stage 新一代 v7 输入后，在原 workspace 路径复用依赖检查的编译缓存，不改写旧 snapshot；v7 输入指纹为 `336742c4dbbc7b37d0c5feb5e60e7d88af8f70a36562b6481714807b42eae8af`。

## 测试准备

本地统一测试 profile 合入六槽环形入口，同时保留产品 Settings 的页面坐标；所有通用回归 suite 明确使用统一 profile，避免再回落到旧列表坐标。八项 Native App 脚本改用环形分组与槽位，进入组前捕获画面、点击后核对真实 App Owner；Settings probe 改用环形 Settings 入口。脚本语法检查通过，但分组中的动态 App 顺序与坐标仍待真实帧校准，不能将旧列表的设备结果继承给环形布局。

另准备本地 `test-launcher.py`：由校准帧确认总组数后，比较组号区域的实际 RGB565 像素摘要，核对中央循环、左右首末边界、逐组滑动、Quick Settings 恢复原组、每组下拉 Home、重进首组与短拖动不误点。记录完整帧、真实 Owner snapshot 和日志；只准备脚本并检查语法，本轮没有执行设备测试。

## 设备门槛

本轮未访问串口或烧录。当前设备仍运行 v6 `3742a22f9`，触摸 I2C probe 失败的证据与物理断电请求继续有效，见 [Settings 统一记录](2026-10-18-unified-settings-acceptance.md)。用户尚未确认彻底断电重启，不能把本次接管请求解释为已恢复硬件。

设备恢复后先核对启动、实际页面与 Mute，再统一执行 Launcher、Settings、表盘／Companion、Native／Runtime、联网与亮度回归。保留设备文件系统，禁止写入候选空白 LittleFS；恢复出厂只验取消，Developer mode 保持开启，不执行语音、声音播放或实际 HID 主机输入。物理触摸、听感／回音／打断及主观帧率仍需独立证据。

## 完整构建与检查结果

统一候选 `d362ac046` 完整构建成功，App 14,554,336 bytes，SHA-256 `21935f29c8b905d8a64e24c82d618c6c7de3914e3bf7c2287f22f12ff2d07626`。App 分区 `0xe00000`，剩余 125,728 bytes；相比 v6 增加 13,872 bytes。空间门槛通过但余量约 123 KiB；没有把 Flash 余量当作运行时 RAM 或实际 FPS 证明。

候选位于 `/private/tmp/espocket-product-settings-build-v5-20261018/candidate/`，输入指纹为上述 v7 指纹，以 `manifest.json` 与来源代次区分同路径复用历史。构建前后配置、精确 registry lock、所有 maintained patch 与不可变输入校验通过，实际选择 `firmware/components/espocket_settings`，未选择 registry Settings。归档镜像、ELF 的大小与 SHA 全量核对通过，Launcher 的冻结文件逐项复核通过。52 个 Settings package 文件与已部署 R4 迁移清单全量一致；因此后续仅更新 App 即可，不需要再次替换 LittleFS。候选自身保留 `deployed: false`，旧设备部署索引仍指向 v6。

`python3 scripts/check.py` 此轮单次退出 0：22 组、347 tests、3 skips，日志 `build/product-settings-device-20261018/host-v7-final.log`。与此前磁盘满的 v6 检查记录分开保存，不覆盖历史失败。文档初次独立检查发现新增 record 未被其他文档链接，补上 035/02 的入口后复验通过，最终共 447 个 Markdown 文件；`git diff --check` 通过。没有修改图或运行无关图检查。

034/01 的离线构建条件已满足，关闭该源码交付票；035/02 保持触摸 I2C／物理断电 blocker，Launcher 的实际帧校准和设备回归均未勾选。代码未提交，本轮没有串口操作。


## 物理断电后的接续

用户确认已拔 USB、PWR 关机后重新开机接回。旧 v6 独占串口启动检查通过，Wi-Fi 已连接并取得 IP，静态 RX 为 10；started 时 internal free 36,803、largest 25,600 bytes，PSRAM free 5,135,052 bytes。此前阻塞启动的 touch probe 超时本次没有复现，不能据此认定初始化 patch 修复了硬件；日志仍有一次早期 `ESP_ERR_INVALID_RESPONSE` 触摸读取错误，物理触摸保持待验。原始证据 `boot-v6-after-physical-cycle/`。随后开始按授权写入统一 v7，仅 App 分区；完成与验收结果另行追加。


## v7 首次设备失败与构建缓存纠正

`d362ac046` App-only 写入及 Flash hash 校验通过，启动及联网通过，RX 10；Mute 实际帧确认 On。started 时 internal free 36,987、largest 25,600 bytes，PSRAM free 5,012,628 bytes。随后实际帧显示三组环形 Launcher，但点击中央回到 Watch Face，校准 FAIL。独立两步复现也失败；改变按住时长、中央位置和空白／Native 位置，均出现回 Home，因此不直接归因于按钮绑定或截图。

查到复用缓存时保留源文件旧 mtime，原 build.log 没有 `shell_gesture.cpp` 编译命令。新源码及新 `shell_gesture.hpp` mtime 均为 1792254078 左右，旧 object mtime 为 1792273780；Ninja 依赖检查没有因内容 hash 改变而重编。新旧 `ShellGestureState` 布局混用足以让距离／阈值读取错误，此时输入字节一致性验证不能证明 object 与输入匹配。

这是本地整合脚本的缓存处理错误，不能将原 `d362ac046` 视为有效最终候选。原 candidate 已完整保存在同 workspace 的 `candidate-v7-rejected-stale-cache/`，原 build.log、identity 和设备 FAIL 仍保留。全部 1,536 个本地 product input 的 mtime 更新时间，触发生产源码和头文件依赖重编；字节 inventory 与输入指纹保持不变，未修改任何手势源码或放宽测试断言。新的链接身份、最短复现 green 与后续验收须分别记录；在此之前不宣称根因纠正已获真机证明。


## v7 缓存纠正后的设备证据

刷新 1,536 个 product input 的时间后实际重编 `shell_gesture.cpp` 等依赖，产出 `354bf60ec`，App 14,554,288 bytes，SHA-256 `7b46d9e60a6e8cfdeacd7933ca8a847fc7ab300a57226ee677f51fe5ac6faa73`，相同输入指纹。仅 App 分区写入并完成 Flash hash 核对，启动、Wi-Fi 和 RX 10 通过。started 时 internal free 36,803、largest 25,600 bytes，DMA free 29,015 bytes，PSRAM free 5,002,308、largest 4,456,448 bytes。完整 v7 候选与输入移至 `/private/tmp/espocket-product-settings-build-v7-completed-20261018`，保留最初无效候选和失败日志。

`center-green-v7/` 的同一两步最短复现通过，中央点击后实际帧为 2/3。`launcher-77e9eafc-4194-4db2-b51e-40a3f1ee96a8/report.json` 完整通过：三组中央循环、左右首末边界、Quick Settings 恢复末组、每组返回、重进首组和短拖动抑制误点；以实际组号像素摘要和 Owner snapshot 联合验证，不等同于物理触摸。`ble-v7-corrected/` 进入 BLE 页面并观察五秒未再触发此前分配 panic，但截图上状态为 Starting，不能认定 Ready 或主机互操作通过。

Settings 首次息屏脚本由于列表保留滚动位置，预期 Sound 实际进入 Display，已保留 `timeout-v7-corrected/` FAIL；实际帧校准后重跑，不能以此直接判定产品功能失败。

## v8 默认图标修正候选

v7 第二组实际帧暴露 Native App 默认图标缺字：动态 fallback U+F03A 在实际字体中不存在。改用现有字体已支持且固定 Native 入口已使用的 U+F0C9。生产字体回归用冻结旧资源实际失败（`launcher-glyph-red.log`），修正后的两项 glyph tests 通过。v8 基于 v7 冻结来源，仅叠加此 GUI 字符与测试；输入指纹 `50aa9844e5bc59ff461e85a65d6e353e46fec7d3860386c242326de749f9f020`。

独立 stage 使用 APFS file clone（45,416 文件、fallback 0），无符号链接／硬链接；字节校验通过后，在复用缓存前刷新所有 product input 时间，实际日志确认再次编译 `shell_gesture.cpp`。完整构建和最终设备结果在完成后另行记录。


## v8 完整构建和主机检查

最终统一候选 `755e7277b`，App 14,554,288 bytes，SHA-256 `f1bae5b99997325417e96d754c9abe03fe9cc57cf468b2844458d3fbc347e786`，分区剩余 125,776 bytes。候选 manifest、所有归档字节与 SHA、冻结资源、Settings 实际选中来源再次核对通过；同代 `freeze-v8.json` 与 `candidate-identity-v8.json` 保存完整结果。候选 LittleFS 不写入设备。

`python3 scripts/check.py` 单次退出 0：22 组、348 tests、3 skips；`host-v8-final.log` 保留输出，其中 patched-stage 故意让模拟 idf.py 失败的负向测试输出不代表检查失败，最终为 All host checks passed。Markdown 检查 447 文件通过，`git diff --check` 通过。代码未提交。


## v8 部署与系统静音回归

`755e7277b` 仅写入 App `0x60000`，Flash hash 校验通过；本次不写 LittleFS、NVS、models、bootloader 或分区表。部署回执 `deployment-identity-v8.json` 的指纹为 `3cc6142c3f16bca71c9d6b975e4813294850e2738011e63aef30e9323e539ab8`。`boot-v8-final/` 启动及 Wi-Fi/IP 通过，RX 10，started 时 internal free 36,895、largest 25,600 bytes，DMA free 29,107 bytes，PSRAM free 5,010,628、largest 4,456,448 bytes；仍有一次早期触摸 `ESP_ERR_INVALID_RESPONSE`，不认定物理触摸已通过。

最终镜像 Launcher 全套再次通过，证据 `launcher-07ab186b-d9b0-4288-964d-24e854fb3795/`；三组实际帧确认 U+F0C9 默认图标正常显示。统一系统结果 `regression-6370802c-c548-4480-a32c-06163ceb4813/report.json` 全部通过：navigation 34 步、resources 三轮循环共 45 步、Native/Runtime 生命周期 apps 56 步、真实 Battery/Brightness Card 与其余 surfaces 22 步、Store 实际在线写入及重新打开 9 步、亮度压力 107 步。普通 production 候选没有 M8 fixture Card，专用 fixture suite 明确不适用；不能把它列为通过。

亮度压力包含 100 次交替拖动，每次实际 Display Owner 调用均大于零，总计 330 次，没有 service timeout。Store 通过要求 Refresh 后真正提交远程 index，缓存启动不计通过。App 生命周期覆盖 Root/Detail、即时及待确认 Back、超时取消、自动息屏及原页唤醒、Home 后新实例恢复 Root。

`timeout-v7-calibrated/` 实际保存 60 秒；v8 Flash 重启后 `timeout-v8-before-apps/timeout-persistence-after-flash.png` 仍显示 60 秒，证明已保存值跨重启保留，再通过真实滑块恢复 30 秒并由帧确认。此准备步骤在两个已关闭的 suite 串口连接之间执行，既有 App 自动息屏 35 秒上限保持不变。Settings 列表滚动位置由实际帧校准；未修改 firmware deadline、Owner 错误断言或生产测试。


## v8 Native App 与五项表盘

`native-apps-a23b0bdd-ffed-4e61-933d-822a78cb9456/report.json` 八项全部通过：BLE Remote、Brick、Bubble Wrap、Calculator、Gravity Maze、Orbit、Pinball、Water。每项实际启动、有限交互／运行、全局 Quick Settings、恢复原 App 与 Home 通过；八个独立十秒观察窗口的 QMI8658 reinitialization 次数均为 0。Water 另验证自动息屏、唤醒同一 App 与继续运行。没有执行 BLE 主机输入，也不把它们当作倾斜角度、物理方向或 FPS 测量。

表盘 `switching-066a176f-dd16-4655-8ef3-331563fbe386/` 首次 FAIL：移动 16px 的长按后，PWR 预期直接息屏，实际仍亮屏。`drift-4c903086-ceec-4dbf-bd06-360407a04a38/` 的最小路径在长按后增加真实帧采集，未复现；原输入与原断言不变重跑 `switching-9db86313-3985-4e4f-aefb-4418b0ac48ca/` 完整通过。不能仅据重跑通过将首次失败归因为采样、硬件或产品代码，也没有为此修改手势源码。此偶发项保持观察，并计划在 Companion 恢复后复验原短路径。

通过项包括移动长按取消、静止长按进入、五张缩放预览、前后切换、Quick Settings 恢复选择状态、边缘横滑切换、PWR 确认不息屏、再次 PWR 息屏和点击确认。`full-d70ca5e6-ed62-45a6-82af-420cbed096ec/` 五张全尺寸渲染通过，实际截图逐张核对 TIGER、Blue Arctic、A Clean Outline、BatSlap 和 Pokemon Companions；缩放与全尺寸均没有再显示 face update failed。物理面板、颜色和刷新率未验。

随后 Companion 首次采集进程退出 120，`inspect-caac05be-022d-4e95-a24b-410ce6dba9f1/` 只保留截图读取 offset 512 前后的日志，没有 report，不作设备通过或 panic 判定。主机可用空间较紧，先 SHA-256 验证完整候选 ELF 与 build ELF 完全相同，再仅删除可重建的 build ELF 副本，保留 candidate、所有源码／输入及回滚数据，释放 426,305,036 bytes；退出原因没有被证实为磁盘。重新连接后 `restore-953c5b18-dc0d-4bc2-9a10-76b9b426ef59/` 通过，确认当前 Companion 全尺寸与选择状态正常。


## 静音复核与补充观察

后续 `sound-v8-final/` 实际帧显示 Mute Off；日志也显示从 Storage 加载 false。此前 v7 `timeout-v7-calibrated/` 加载 true，v8 `timeout-v8-before-apps/` 已加载 false。何时写入 false 尚未确认，不能据此认定 App-only Flash 修改或清除了 NVS，也不能把重启前的截图当作后续全程静音证明。本次整合遗漏了 v8 烧录后的静音复核，已向用户说明；此前 Native 游戏交互的功能结果继续保留，但包含音效的路径不能保证全程静音。

在任何后续精灵动作前，`mute-v8-on/` 通过真实开关保存 Mute，实际蓝色 On 开关与首页 Muted 摘要双重核对通过，SvcAudio 记录保存 Mute 到 Storage。下一次 Settings Restart 后仍需重新读取确认，而非假定已保持。

`drift-1f72a047-5e48-4dfa-a597-11848dddcb4a/` 连续五次原来的 16px 移动长按→立即 PWR 息屏→唤醒全部通过，未插入原两步之间的截图，也没有修改原 600ms 识别、10px 容差或测试期限。首次偶发失败仍保留。

`actions-b86350f6-188b-4105-9400-ce37fda0853c/` 取得摸摸、投喂和短拖动后的实际帧，但精灵区域长按进入选择器时，USB worker 记录 Synthetic input tick failed: timeout，测试严格停止。设备仍能响应 release 与 snapshot，没有 panic 证据；此项为输入序列失败，不作交互通过，未放宽 500ms deadline grace。接续对原路径复跑，并保留所有失败。

## 最终 Companion 与旧 App 补充结果

原动作脚本直接重试 `actions-231fc0e7-83b7-416a-a0a2-83ce7012f43a/` 虽为 PASS，但开始时仍在选择器，第一次点击实际上确认了表盘，不能证明摸摸动作。仅为本地测试辅助脚本增加可观察的前置状态归一：必要时通过 PWR 息屏再唤醒，取得完整表盘实际帧后才执行动作；不修改 firmware 或输入期限。归一后的 `actions-9e14d6bb-b1bc-4897-85ba-2f54375da8c4/` 全部通过，起始完整表盘与摸摸爱心逐帧核对，投喂、短拖动、长按选择器、Quick Settings 与 Card 返回均有实际帧。首次 timeout 仍是未定位的偶发观察，不能因重跑通过称为修复。

`rotation-39e9f112-177e-408a-b7a7-a5ef6e6bf0d9/` 八次实际息屏／唤醒通过，九帧依次为 Psyduck、Gengar、Eevee、Snorlax、Bulbasaur、Charmander、Squirtle、Pikachu、Psyduck，八个角色及循环逐帧确认。没有通过修改时钟来代替真实 30 分钟、昼夜或跨日验收；这些长期行为仍只有 host 模型证据。

旧 App 回归 `quiet-runtime-9ade411e-2fe9-4f99-9265-92d09ec0fa2a/` 中 2048、Flappy Bird 的启动、Quick Settings、恢复与 Home 通过；Weather 遇到 `snapshot: invalid_state`，整体结果严格为 FAIL。`weather-v8-screen-after-wake/` 随后取得实际天气面板并成功返回 Home，状态为 CAPTURED_AND_RETURNED_HOME，不能代替完整导航通过。此前息屏时截图失败的 `weather-v8-screen/` 继续保留。Runtime 页匹配保护可能拒绝快照，根因尚未定位。AI Chatbot、Music Player、NES 不在本次静音回归范围。

## Settings 安全操作与重启后持久化

- `more-v8-safe/` 实际 About 上下页及 BLE 页面可读；随后因返回 More 后滚动位置变动，Developer 坐标点到 About，保留该校准 FAIL，不作为产品入口故障。
- `ble-cycle-v8/` 通过 Pair → Disconnect → Pair → Disconnect；两次配对帧均为 Pairing / Advertising Enabled，最终为 Paused / Advertising Disabled。没有主机连接、真实 HID 输入或删除已有配对。
- `developer-v8/` 实际开关为蓝色 On；未关闭 Developer mode，也未验证关闭后的 USB 准入或 Advanced Debug 页面。
- `power-factory-v8/` 取得真实 Power 页面与恢复出厂确认框；`restart-dialog-v8/` 仅点击恢复出厂的 No，随后进入 Restart 确认。没有执行恢复出厂。
- `restart-v8-final/` 在点击前因为息屏快照 invalid_state 停止，没有执行重启。`restart-v8-verified/` 在同一串口连接中把当前对话框内区 RGB565 摘要与已人工检查的 Restart 参考帧核对一致，才发送 Yes；随后实际重启、启动、Wi-Fi、RX 10、当前镜像 hello 与 Home 通过，仍运行 `755e7277b`。
- `sound-v8-after-restart/` 实际蓝色 Mute On，SvcAudio 从 Storage 加载 true，证明本次显式打开的静音跨此次 Settings 重启保持。
- `timeout-v8-after-settings-restart-verified/` 实际帧显示 Screen timeout: 30 s，证明恢复的 30 秒跨此次重启保持。首次辅助命令把相对计划路径重复拼接，在打开串口前退出；保留该主机命令失败日志，不计设备失败。

`my-device-v8/` 页面导航和截图采集为 PASS，但视觉验收发现设备类型／名称行长字符串与标签重叠；`timeout-v8-after-settings-restart-verified/display-header.png` 也显示 Display & brightness 标题侵入返回按钮。采集 PASS 不等于视觉通过，这两项属于确定的 Settings 布局缺陷，交由 [03 布局修复](../issues/03-settings-long-text-layout.md)处理。设备名称编辑和取消本轮未测，没有修改已有名称。

## 最终设备状态与本轮结论

`final-0a0a1582-c672-4604-ae5e-1fcddcfe1c85/report.json` 为 PASS：Display Owner 确认逻辑亮度 20%，候选硬件范围 10–100 对应硬件值 28；Quick Settings 实际帧显示 20%、Wi-Fi Linked、Developer On，最终实际帧为 Psyduck 精灵表盘。Mute On 与 30 秒息屏已在同一次重启后分别核对；后续收尾没有修改二者。串口进程全部退出，设备后续可按 30 秒策略正常息屏。

最终 App 为 `755e7277b`，Settings R4 与已迁移 LittleFS 保持一致。候选、冻结输入、回滚 App／LittleFS 和失败日志均保留。备份 App SHA-256 为 `885b0a05b6af9cbe32f1fdd2fc0843b7b56e8a1a6282d6fe1231cf29df468f97`；备份 LittleFS SHA-256 为 `a418985f7732d452ef1b0a149466f314862b75f136bbe5b612d5559901265e73`。最终 App 更新没有写 NVS、models、bootloader、分区表或候选空白 LittleFS；此前 R4 逐文件迁移保留 218 个其他／私人文件，52 个资源文件核对一致。

本轮自动验收已经执行并完成证据整理；035/02 不关闭：Settings 两处布局缺陷、Weather 完整导航证据缺口、长按／输入序列两次偶发失败仍未解决。首次 Native 测试静音复核遗漏也保留，不能给出全程静音保证。物理触摸、实体 PWR GPIO、倾斜方向与角度、实际 FPS、声音／回音／打断、面板最终颜色、BLE 主机互操作及真实充放电状态变化均未验，不能从 host、合成输入或实际帧推导为通过。

最终本地汇总为 `build/product-settings-device-20261018/acceptance-state.json`，实际帧画廊为同目录 `device-gallery.html`；均以最终镜像为准，旧失败不覆盖。最终文档与差异检查结果见 035/02 Comments；本轮不提交代码。
