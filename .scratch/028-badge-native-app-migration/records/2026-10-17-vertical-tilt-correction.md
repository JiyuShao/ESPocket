# 上下倾斜反向修正

2026-10-17。[上一批正式固件](2026-10-17-game-fixes-and-system-cost.md) `b55810007` 部署后，用户反馈游戏上下方向完全颠倒，并询问是否为系统接口设计问题。

## 原因与修正边界

上一批把锁定上游注释中的“屏幕下 = -ax”直接写入 `board_screen_acceleration`，但没有取得当前实物上下方向的确认；回归也沿用同一个假设，因而不能发现映射与用户观察不符。上游源码说明只能证明移植参考，不能代替当前实物验收。本次按用户反馈将纵向转换反向，目标映射为屏幕右 `-ay`、下 `ax`、朝外 `az`。

修改仍位于 IMU 能力组件的当前板/默认屏幕方向转换；水池、迷宫、弹球统一消费屏幕分量，打砖块只使用横向分量。本次没有修改 Core、生命周期、GUI 输入仲裁、原始 Sample、gyro 单位/符号或游戏物理系数，也没有在 App 内叠加补偿负号。这是公共转换实现和物理验证不足，尚无证据表明需要重设计 Core 接口。

`board_screen_acceleration` 仍只适用于当前 Waveshare 1.75C 与默认显示方向，不宣称支持任意旋转。当前游戏倾斜主要使用含重力的加速度，不能将这次修正称为陀螺仪角速度校准。

## 可失败回归

在改生产转换前，先修改/增加实际生产路径的上下方向断言：

- 水池：执行真实 `WaterApp::on_timer` 和 `SamplingSession`，以方向输入检查 worker 收到的重力；测试命令 `python3 -m unittest discover -s firmware/native_apps/water/test -p test_water_app.py`，旧映射在方向角断言失败。
- 迷宫：执行真实模型，先取中性参考，再分别输入四方向；断言屏幕下倾增加 Y、上倾减少 Y，左右保持原方向，垂直输入不串入横轴；`python3 -m unittest discover -s firmware/native_apps/gravity_maze/test -p test_gravity_maze_model.py`，旧映射在向下位移/速度断言失败。
- 弹球：执行真实 App 回调/采样/模型，以相同初始玩法比较下倾、中性、上倾的纵向速度；`python3 -m unittest discover -s firmware/native_apps/pinball/test -p test_pinball_app.py`，旧映射在纵向速度顺序断言失败。

三条路径均已先失败、修改后通过，迷宫模型共 5 tests；现有横向方向与时间步回归继续保留。这些样本编码了本次纠正目标，不能反过来作为独立测得实物轴向的证据。静态代码核对表明三条路径没有额外纵向反转，打砖块横向转换不变。

原始红/绿日志、构建及设备报告位于 ignored `build/imu-vertical-20261017/`。最终仍需用户用同一个上下倾斜动作确认；自动触摸/页面检查无法代替人移动硬件。

完整 `python3 scripts/check.py` 已通过；末组 191 tests、2 skipped，所有 host checks PASS。Markdown 检查通过（394 文件），差异空白检查通过。正式候选正在独立目录构建，以上不构成部署或物理验收结论。

## 正式构建候选

独立工作区 `/private/tmp/espocket-imu-vertical-20261017` 完整构建通过，产物归档于 `build/imu-vertical-20261017/candidate/`。116 项产物的大小与 SHA256 核对通过，30 个本轮 firmware 修改文件与工作区逐字节一致。Core/Render profile 均 OFF，没有诊断插桩。

- App identity：`0dc24ea1f`。
- App 大小：12733632 字节。
- App SHA256：`ab367eb114e5e0cddbb8489f038e7959d9eef3d8b21c6583c7f78a6ecc67d283`。
- 输入 fingerprint：`95fdaede913c7ab6cf92d7756a9638a324a9e4d2618a2287b4a6769f30239457`。

初次构建启动因缺少本地 `ESP_IDF_VERSION` 环境失败，第二次因组件管理器读取进程信息受沙箱限制失败；修正环境并使用既有授权执行构建后成功。两次失败均留日志，不作为成功构建计数；没有修改组件管理器绕过校验。

## 部署与自动复测

已仅刷设备 `c60a29d3b` 的 App 地址 `0x60000`，Flash hash 验证成功；hello 返回新 identity `0dc24ea1f`。NVS、LittleFS、模型、bootloader、分区表均未写入。Sound 截图确认 Mute ON，未运行聊天、声音播放或 HID 配对/输入。

开机日志观察窗口没有捕获 `ESPocket started`，该观察 report 的 `boot_ready_seen` 为 false，不能写成启动日志检查通过；窗口看到了正常自动息屏，随后独立协议 hello、Settings 操作及 App 流程确认新固件已运行，未发现 panic 证据。

首次 `vertical-smoke` 完成打砖块启动、触摸及 Quick Settings 恢复后，在预期弹球入口实际打开水池，整轮 **FAIL**，原报告保留。截图核对到当前第 5 页顶部为 Water，第 4 页底部为 Pinball，第 3 页底部为 Gravity Maze；原脚本固定页/行号不适用于当前列表。没有凭 Owner 的 `launcher` 状态假定具体列表页面，也没有将此失败包装成整轮通过；未据此修改生产 Launcher 或认定某个导航根因已修复。

随后按启动器实际截图定位，分别执行真实可见按钮与 Owner 状态校验：

| App | 结果 | 验证范围 |
| --- | --- | --- |
| 打砖块 | 首轮完成段 PASS | 启动、开始/拖动、覆盖恢复、Home，截图核对 |
| 水池 | 独立 9 步 PASS | 启动、搅动、覆盖恢复、截图、Home/release |
| 弹球 | 独立 10 步 PASS | 启动、开始/挡板、覆盖恢复、截图、Home/release |
| 迷宫 | 独立 8 步 PASS | 启动、持续更新、覆盖恢复、截图、Home/release |

三 App 独立报告 hello 均为 `0dc24ea1f`，恢复后截图显示倾斜可用；最后 snapshot 为 `watch_face`、无前台 App、`inputBusy=false`、导航可用。截图验证渲染与可用提示，未把它当作真实倾角或物理方向验证。

新旧正式候选的产品输入清单相比，实际差异只有 IMU 转换 header、三组方向测试，以及三个独立工作区绝对路径；路径归一后 Board Manager 文件相同，实际 sdkconfig 的所有 CONFIG 值相同。未混入 Core 或资源/配置语义修改。

当前物理方向仍需用户使用此前报告反向的同一个动作确认；不重复索取整套人工测试。此前 IMU 初始参考/新鲜度、密集合成输入、语音与无线验收仍保持原票状态。最终文档与差异空白检查独立执行。
