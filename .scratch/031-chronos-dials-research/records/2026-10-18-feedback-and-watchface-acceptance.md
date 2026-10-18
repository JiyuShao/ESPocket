# 2026-10-18 — 底部反馈与四张表盘验收


当前交付为已恢复的普通候选 **`a37684dbd`**，底部状态提示与 Loading 已统一。四张静态表盘、通用 UI probe、八项游戏／工具 App、Native/Runtime 导航、三轮生命周期、系统页面、100 轮亮度、Wi-Fi 扫描／三次启动联网和 Store 在线刷新分别取得下述实际证据；保留所有失败尝试及适用边界。精灵／环形 Launcher／新 Settings 不在该候选中。

## 范围与输入

对应 [04](../issues/04-watchface-acceptance.md) 和 [10](../issues/10-watchface-refinement.md)。用户明确授权编译、部署与真机回归，取代此前仅源码／预览的构建限制。状态提示与 Loading 同为底部无描边胶囊；选择中的状态反馈暂时取代名称和说明，避免文字相叠。其余采用已接受的二次视觉样式。

静态表盘顺序为 TIGER、Blue Arctic、A Clean Outline、BatSlap，Space 不在候选中。并行的精灵表盘 11 尚在实施：只在独立源副本恢复接入前完整源码和对应 fixture，保留本轮反馈调整，原 checkout 的精灵修改不回滚。恢复来源为只读聊天中接入前的完整源码输出，不含截断材料；恢复路径与摘要记录在本地 `build/feedback-device-20261018/freeze.json`。主机副本另有只读 Git index 和本地真实依赖副本，以保持仓库布局与文档检查语义。

## 已发生的失败与纠正

- 首次 ESP-IDF reconfigure 被沙箱对 sysctl／进程信息的限制拒绝；保存失败，提升执行权限后继续，不修改组件管理器。
- 当前 checkout 的本地 sdkconfig 缺少板级外设、SPIRAM 与 System/Network HAL，第二次 reconfigure 失败。保留该目录；改用已部署候选的完整配置，在 `/private/tmp/espocket-feedback-build-v2-20261018` 新建构建。不以关闭既有能力绕过配置检查。
- 主机源副本第一次全仓检查失败：managed components 符号链接跨出副本、缺少 Git index，以及 companion 测试接入残留。改为真实依赖副本、只读原 Git index、匹配四张源码的接入前 fixture；不删减既有验收断言。后续检查结果单独补录。
- v2 完整编译发现 `shell_navigation.cpp` 仍转发两项 companion 专用坐标，接入前事件类型不含对应字段；仅在静态源副本移除这两行，重新建立 v3 构建，不复用失败 v2 的候选身份。
- v3 在 System 编译处发现一行 companion 专用显示通知；全树扫描确认只有这一处剩余外部引用后，在静态副本移除该通知并从新目录 v4 重建。普通显示开关、前台恢复和 Overlay 仲裁保持原逻辑；重新运行最终源副本的完整 host 检查。
- 最初串口身份请求手动改变 DTR，触发旧镜像复位／缓冲启动日志被严格客户端拒绝；去掉该动作并单独收集初始日志后，确认旧 image identity 为 `c98a86687`。这些尝试不作为新候选启动结果。

## 回退与执行边界

USB 设备 ID 为 `c60a29d3b`，端口 `/dev/cu.usbmodem2101`。旧 App 从实际 Flash `0x60000` 读取 14,016,048 bytes，SHA-256 `f5f20460ee3c3facb10a6660a153b9503a64645abb4b992adfef94dbb280082a`，与既有归档一致。本地保留 `rollback-app.bin` 与备份报告。计划只更新 App，保留 NVS、LittleFS、模型、bootloader 和分区表。

回归计划使用真实 Owner 合成输入、设备 RGB565 截图与串口分类器：四张表盘、长按／移动取消／循环选择／点击和 PWR 确认／重启恢复；全局 Quick Settings；Native/Runtime 导航与覆盖恢复；新增 Native App 打开和基本交互；Wi-Fi 扫描；三轮资源生命周期。通用 Loading／弹窗／键盘另用明确标注的临时测试主程序调用真实公开 API，不新增生产 USB 命令，测试后恢复普通候选。持续静音，聊天、声学、防回音／打断与 HID 实际主机输入不在此次执行范围。

## 进度

独立静态源副本的第二轮 `python3 scripts/check.py` 已通过，跨模块 200 项测试中 2 项按环境跳过，各 Owner suite 与 430 份 Markdown 检查通过。共享 checkout 的 Markdown 检查另通过 438 份；两者范围不同，不以静态副本结果宣称并行新功能通过。v4 完整构建通过，最终修正副本在补齐 Node 路径后的全仓检查再次通过：21 组、327 项测试，跨模块 200 项中的 2 项跳过。此前未带 Node 的最终复查环境失败日志单独保留。真机 PASS 只在实际完成后补录。

## 已拒绝的 v4 普通构建候选

- 镜像 identity：`5009867b5`；App SHA-256：`74f4b33d7d79af91a005d4ff299ff0bdaf63bc9cd07a9336ef5727cd67a9dde8`。
- 输入 fingerprint：`5098fb37f2ec08f57aaa0399e39f50dcd045af29651e28b1ca62a6ac2b60b034`。构建目录 `/private/tmp/espocket-feedback-build-v4-20261018`；源码范围为静态四张表盘、已接受反馈样式、此前游戏和系统实现，未纳入并行 companion、六槽环形 Launcher 和新 Settings 接入。
- App 14,309,024 bytes / 分区 14,680,064 bytes，余量 371,040 bytes（约 362 KiB，2.53%）；已通过实际分区门槛，但新增资源前须重新预算。
- ELF map 的 DIRAM 静态使用 246,057 / 341,760 bytes，余量 95,703 bytes；这不是运行时 heap 余量。静态 External RAM 14,448 bytes，动态 PSRAM 在启动采样另记。
- 转换器、资源 manifest、配置、lock 与精确维护补丁随 candidate 归档；普通候选产物未被临时测试链接修改。
- 临时 UI probe identity `0cce5f59b`，App 14,314,032 bytes，SHA-256 `3682595b64aba9cc0a72b7ea2039f41aa66bf7ebd69732f1e9cc789e21692432`；只替换测试主程序并复用同一产品组件，单独标为 test-only。

## 真机首次启动失败与资源清单修正

v4 的临时 probe 在真实设备安装 Shell 时连续两次 `LoadProhibited`，均未进入 Loading 验收。回溯由 `watch_face_resources()` → string allocator → heap allocator，不能记为启动通过。设备随后停留在下载 stub，停止重复启动，Flash 数据未擦除。普通 v4 与该 probe 共享同一生成清单，故 v4 普通候选也不作为可交付结果。

锁定主任务栈为 40,960 bytes。新增回归用例实际编译完整 catalog，原实现触发 `stack frame size (60976) exceeds limit (4096)`；小型转换 fixture 无法覆盖这一规模。生成器原 `vector initializer_list` 在调用栈上先构造全部含 string 的图片项；现改为 reserve 后逐项 push_back，仅保留一项临时对象，保持资源次序／语义及所有像素字节。重新生成只改变 `watch_face_catalog.cpp` 和 manifest，14 项转换检查通过。目标 Xtensa 预算检查、v5 完整构建和重新真机验收继续执行，不通过增大主任务栈绕过。

目标编译器使用完全相同的 production 编译参数另加 `-fstack-usage` 与 4 KiB 单函数预算，原版本按预期失败；修正版本通过。`.su` 含入口总帧为 **54,064 → 112 bytes**（GCC 警告本体为 54,032 bytes）。该检查使用真实 Core/LVGL 头与完整生成 catalog，命令和源 hash 单独归档；主机永久回归同样编译实际 catalog 并设 4 KiB 门槛。

## 修正后的 v5 候选

普通镜像 identity `a37684dbd`，App 14,328,000 bytes，SHA-256 `ecbc06fc8df14245d7afb9b1951aec3a318c7284380497c6a3057b53cd18f9eb`；输入 fingerprint `039dee871d9535b928de8b86a9a7870dfd38323ab60a0ac24eba5493f2e2d28d`。App 分区余量 352,064 bytes（约 344 KiB），未修改分区大小。独立源副本和共享 checkout 的完整 host 检查均通过；前者跨模块 200 项、后者 203 项，均 2 项环境跳过，二者不能替代各自不同固件的真机验收。

修正后的 UI probe identity `97b68b8de`，App 14,332,960 bytes，SHA-256 `fde1861c404c0f20a794bf6516755ac239761e6d24b5e40ae67d1ee52573b244`。普通产物、失败 probe 和修正 probe 分别归档；修正 probe 已完成以下复验，随后恢复普通镜像。

## UI probe 与普通镜像启动

修正 probe `97b68b8de` 真机通过：13 个 Owner 交互步骤、11 张 RGB565 截图；Loading 底部位置、非阻塞底层按钮、Quick Settings 覆盖／恢复、双／三按钮 Dialog 的 Cancel 恰好各回调一次、键盘覆盖恢复与 PWR 取消。三按钮样式在实际圆屏渲染中未裁切；本次说明文字未超过正文高度上限，不把滑动输入当作超长正文滚动实证。最终返回明亮 Watch Face、无前台 App、输入槽空闲。

随后只刷普通 App `a37684dbd`，Flash 写入校验通过。第一轮 USB 硬件复位启动通过，Wi-Fi 成功联网并获取 IP，静态 RX 为 10/10；启动 heap 的内部 free/min/largest 为 18,887 / 13,879 / 8,704 bytes，DMA free/largest 为 11,099 / 8,704 bytes；PSRAM free/min/largest 为 5,504,888 / 5,079,204 / 5,111,808 bytes。该采样不等于整机动态余量门槛全部通过，继续保留内部 RAM 较紧的事实。

表盘首次回归在长按序列中得到 `Synthetic input tick failed: timeout`，保留失败。设备截图确认已进入 selector；下一次未归一起始态，PWR 实际确认 selector 而未息屏，按严格断言再次失败。之后在同一镜像上以实际 PWR 语义归一状态，并让长按期间安静收日志，避免密集 snapshot 请求竞争同一输入 worker；不增大固件的截止时间、不忽略错误分类器。重跑结果单独记录，不能据重跑抹去这两次失败，也不据合成输入推定物理长按延迟。

普通镜像的完整表盘选择用例重跑通过：21 步、12 张实际帧，覆盖四张 selector、循环／反向／边缘横滑、移动取消、QS 覆盖恢复、PWR／点击确认和息屏唤醒。第二轮 USB 硬件复位启动、Wi-Fi 10/10 RX、联网／IP，以及已选 BatSlap 恢复均通过。Settings Sound 的实际截图显示 Mute 为 On，且 Volume 控件有效；没有沿用旧镜像“声音服务不可用”的结论，也没有执行声学播放测试。

Native 回归首轮 BLE Remote 通过，Brick 已进入真实 root 并开始游戏，但合成拖动序列在 snapshot 轮询下超时，保留失败。对同一镜像的手势加入 700ms 安静投递窗口后，BLE 与 Brick 的拖动／QS／退出重跑通过；固件 deadline、日志分类器与 Owner 状态断言未放宽。这支持查询负载影响测试输入的判断，不证明物理触摸响应或实际 FPS。其余 App 结果继续补录。


## 八项游戏／工具 App 静音回归

计算器为 Runtime App，其余七项为 Native App。八项均取得逐 App PASS：BLE Remote、Brick Breaker、Bubble Wrap、Calculator、Gravity Maze、Solar System、Pinball、Water。每项覆盖真实 Root、可安全执行的基本交互、全局 Quick Settings 覆盖／恢复、10 秒静置不重启 IMU 的不变量、实际截图和 PWR Home。BLE 未配对或发送主机输入；Water 另通过自动息屏与同一 App 唤醒恢复。Brick 与 Pinball 实际帧显示「倾斜可用」，Pinball 记分变化证明游戏已推进，不据此推定物理方向、数值 FPS 或不卡顿。

有效证据分布在三个保留的独立尝试中，不把后续 App 失败导致的整轮 FAIL 改写成 PASS：

| 本地证据目录 | 独立通过项 | 该轮后续失败 |
|---|---|---|
| `native-apps-4d7554b8-fde4-4a08-a778-2805a1ee9457` | BLE、Brick、Bubble | Calculator 的测试预期写成 `root`，实际生产 Page ID 为 `calculator`；修正测试预期重跑。 |
| `native-apps-e251006e-de58-460c-89f7-d37a942840ec` | Calculator、Gravity Maze、Solar System | Pinball 快速下拉合成输入超时，未进入 QS。 |
| `native-apps-7fd93138-afc3-4435-9a1a-6b96bab22e70` | Pinball 17 步、Water 18 步 | 无，整轮 PASS。 |

最后两项改用 400ms 移动、600ms 释放与 1.3 秒安静投递窗口，在相同普通镜像上通过，未修改生产输入 deadline 或放宽 Owner 状态断言。另发现 pyserial 短超时会把日志行拆成两段，逐次 read 检查可能漏过被拆开的错误标记；本地 `serial_lines.py` 以换行完整组帧、64KiB 上限收集，后续标准 suite 同样使用此包装。此处没有修改共享仓库的生产测试客户端；不宣称快速输入压力或通用客户端缺口已修复。

## 完整 host 与构建结果

最终静态源副本全仓检查为 21 组、328 项测试通过；其中跨模块 200 项、2 项按环境跳过。共享 checkout 为 21 组、337 项通过，其中跨模块 203 项、2 项跳过。二者代码范围不同，记录分别为 `/private/tmp/feedback-device-host-checks-v5-20261018.log` 与 `/private/tmp/feedback-shared-checkout-host-20261018.log`。普通候选完整构建通过，target catalog 栈帧预算通过。

当前普通配置未开启 `CONFIG_ESPOCKET_M6_RESOURCE_TRACE`。资源生命周期 suite 的功能 PASS 不能替代 heap 泄漏、任务栈水位或资源预算通过；启动内部 RAM 仍较紧，App 分区仅余约 344 KiB。后续资源或并行功能必须使用自己的构建身份重新预算。


## 标准回归首轮与亮度输入失败

标准 suite 使用冻结副本的实际生产测试与四行 Launcher profile，完整组帧包装不修改断言。`standard-073714c5-3d2f-4ba0-8cb9-feebb61961a4` 中 resources 46 步、apps 56 步、surfaces 22 步均 PASS：覆盖三轮 Native/Runtime 生命周期、Root 无 Back、延后 Back 取消／允许／超时／过期回调、同一 Detail 息屏恢复、新 Running Instance 清理、Battery/Brightness Card 边界与 QS→Settings。

该轮 settings-brightness 在第二次「scroll to slider」报 `Synthetic input tick failed: timeout`，第 5 步失败并停止，尚未进入 100 轮滑块；没有记录到 Display 亮度服务超时。未运行的 store-online 不写作 PASS。后续本地 `run-suite-with-quiet-input.py` 只让每个合成动作投递期间安静收日志 1.3 秒，保留同一固件、动作点、生产 suite、Owner 断言和日志分类器。

第一次安静版尝试在初始 snapshot 就失败（无交互步骤）：等待分析期间 Settings 自动息屏，adapter 报 `not_started`，测试协议返回 `snapshot: invalid_state`。保留 `brightness-quiet/20261017T173355Z-32fcb7e7-71b7-4d29-b7d0-eea92dba6532`，不将其归为滑块结果；通过第三轮 USB 硬件复位恢复初态后再验。这个快照可用性缺口不等同于物理唤醒失败。


第三轮普通镜像 USB 复位启动 PASS：RX 10/10，联网并获取 IP；started 内部 free/min/largest 为 18,899 / 13,791 / 7,936 bytes，DMA free/largest 为 11,111 / 7,936 bytes；PSRAM free/min/largest 为 5,503,096 / 5,078,024 / 5,111,808 bytes。三轮启动均无已知资源启动失败；没有开启资源预算 trace。

安静投递版第二次尝试 `brightness-quiet/20261017T173504Z-f017fd6c-eb17-456c-91c9-abdbf2b8fe66` 的两次滚动均 PASS，不再出现输入超时，但首次滑块动作未触及亮度 Owner，严格以 inconclusive 失败。实际截图 `settings-inspect-d67102fe-1cd3-46a3-8d54-680340b0a6f7/screen.png` 显示滑块中心 y=402，冻结 profile 仍为 y=380；仅创建本地坐标 profile，保留生产 suite 的 100 次逐动作 Owner 调用门槛。并增加显式记录的初态恢复：仅在 `snapshot: invalid_state` 时发送 PWR 唤醒，再读取实际快照；其他错误不吞掉。后续通过结果不能覆盖这两个不同失败。


亮度最终尝试 `brightness-quiet/20261017T173648Z-dee5870b-44ee-47fe-b1d9-0342dc4a2f4a` PASS：共 108 步，100 次交替拖动全部逐次触及真实亮度 Owner，累计 399 次调用、每步至少 3 次；无合成输入 tick timeout、无 Display 亮度服务 timeout，实际 Back 和 PWR Home 均通过。该结果只对应本地截图校准 profile 与安静投递，不抹除原 profile 的失败，也不宣称原测试框架已修好。最终快照为明亮 Watch Face、无前台 App、输入槽空闲。


Store 在线回归 `final-tests-fc507f60-d563-4cb4-9f69-d79cd9b28f94/store-online/20261017T174030Z-90565870-399b-4fde-b3d6-01b2525e093b` PASS，9 步：刷新后实际写入远端 index 缓存，未依赖启动旧缓存作为正控制；停止后保持 Home、HTTP 停止后重新打开再退出。未安装／卸载任何 App。


## 四张全尺寸实际渲染

`full-84fc394c-e287-410b-a4f8-76ed11d89ff3` PASS，13 步、5 张完整实际帧，四次长按选择／下一张／PWR 确认后逐张截取 466×466 运行图。人工读取 RGB565 导出的全尺寸拼图确认：TIGER 无心率／火焰／脚印、日期和电量可读；Blue Arctic 无定位标记；A Clean Outline 的时间和日期在圆屏安全区；BatSlap 漫画和时钟按圆屏布局显示。该轮没有 `Watch face update failed`、snapshot deferred 或合成输入 timeout。实际时间从 01:41 到 01:42，日期 10-18、电量 93% 的显示可见；这不等于所有表盘跨日和电量变化路径均已验证。

截图拼图为本地 `build/feedback-device-20261018/four-full-device.png`；选择态另为 `four-face-device.png`。这两者均为设备实际帧，非浏览器预览；最终物理面板颜色与手指触摸仍未验证。


## Wi-Fi 与最终状态恢复

Wi-Fi `wifi-96e1b03e-6386-473c-b39a-0a1c6cd0941a` PASS，7 步，Settings 实际扫描 10 个 AP，扫描列表与 Quick Settings 状态留有实际截图；未改变凭据。三次普通镜像硬件启动均已验证联网及获取 IP。

最终清理首轮 `final-40750e54-22b8-4c6d-956a-f724ba35eec1` FAIL：10 次 QS 亮度点击都触及驱动，但错误地要求驱动日志出现 20。候选配置实际为 Display 逻辑百分比 0–100 映射到硬件区间 20–100；真实服务代码 `min + percentage * (max - min) / 100` 因此将界面 20% 映射为驱动 36。该失败是测试恢复断言口径错误，不是亮度未改变。保留整轮 `final-tests-fc507f60-d563-4cb4-9f69-d79cd9b28f94` 的 FAIL，不重跑其已通过的 Store／四张全尺寸／Wi-Fi。恢复脚本改为从候选 sdkconfig 读取上下界计算期望值，最终另次结果和界面截图单独记录。


最终清理重跑 `final-6e266c42-ca0f-4538-8bd5-a06b03d5908a` PASS。实际 Quick Settings 截图确认界面亮度 **20%**，驱动为候选映射后的 **36**；最终普通镜像 identity `a37684dbd`，Watch Face 为 BatSlap、明亮、无前台 App、`inputBusy:false`、可用导航。最后释放所有合成输入并关闭串口，没有测试主程序残留。设备仍遵守原自动息屏策略，结束后的自然息屏不代表故障。静音 On 的实际确认在 `sound-product-1`；之后未修改声音设置或执行播放。

本地 `device-gallery.html` 和 `device-contact-sheet.png` 收集 40 张实际帧，临时 UI probe 与普通候选分开留档；汇总为 `acceptance-summary.json`。关键实际图片已逐项检查，非浏览器预览替代物。

## 未验证与后续边界

- 本轮未实际注入无可用 catalog／保存失败／资源更新失败以拍摄底部状态标签；其坐标和选择文字互斥由源码及 host 条件覆盖。底部 Loading、通用弹窗与键盘有实际 probe 帧；不混写成所有故障状态已真机验证。
- 错误 catalog 专用镜像、跨日和四张电量变化、最终物理触摸／按钮 GPIO／面板颜色仍由 04 保持开放。三按钮正文实际未溢出高度上限，因此不宣称超长正文滚动已获真机证明。
- 未进行聊天、声学、防回音、打断、实际 HID 配对输入；未测物理倾斜方向或定量 FPS，不能宣称声音卡顿和帧率已解决。
- 原快速合成输入和 Settings 息屏快照仍有以上保留失败。本地测试安静投递、完整组帧、坐标校准与显式唤醒恢复不等于生产输入模块或通用测试客户端已被修复。量化 RAM／泄漏／任务栈预算仍未通过本次 trace 证明。


收尾检查：当前共享 checkout 的 Markdown 检查通过 439 份文档，`git diff --check` 通过。无本轮要求之外的提交或数据擦除。
