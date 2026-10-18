# 2026-10-18 — Mario 统一接管

用户授权接管「推荐适合设备的 NES 游戏」会话。交付是 `nes_mario` Native App 和单点触摸／IMU 输入适配，不附带《超级马里奥兄弟》ROM。以已部署 `77f910e7c` 的冻结源码为基线，只叠加 NES App、System 注册和相应图标生成输入；保留之前通过的表盘、黑白 Launcher、Settings 与精灵录音，不顺带纳入并行 Assistant 工作。执行范围归 [028/12](../issues/12-super-mario-nes.md)。

## 接管修正

原源码直接使用 NES singleton 而没有绑定 Service；真实 runtime 由 NES Service 初始化，因此补充运行期 binding。缺少 ROM 时正常打开说明页，不启动 NES、timer 或 IMU；真实加载失败仍按错误返回并清理。注册独立的 App 图标，沿用原 Native resource staging。

暂停和恢复向 NES Owner 发送零按键，防止 App 内变量清零而模拟器仍保持按键。退出先暂停、保存、停止，保存失败不阻止释放；停止失败保留服务供重试。加载后显式以 Display 注册 ID guard 选择 NES，停止时只恢复仍由本 App 持有的显示源，不覆盖新 Owner。输入只使用有效触摸快照，取消每 tick 的临时 vector；两次新 IMU 样本之间复用仍有效的最近方向，超过 SamplingSession 新鲜度后回退。没有改 Core 或扩大分区、缩减既有缓冲。

生产 App 方法的 host 测试替换 Core、NES、Display、filesystem 边界，运行真实 InputMapper 与 SamplingSession；覆盖无 ROM、Service／timer／加载／启动失败、暂停松键、采样重复／超龄、无效触摸、读取失败、迟到 timer／旧实例、保存失败释放、停止失败重试和较新显示源保护。

## 游戏文件边界

本机 Downloads、仓库和 v15 设备备份 inventory 均未发现 `.nes` 文件。最初核对[任天堂官方经典游戏页面](https://www.nintendo.com/us/switch/online/nintendo-switch-online/classic-games/)，页面列出 Nintendo Switch Online 的《Super Mario Bros.》服务，没有提供可供本设备使用的独立 `.nes` 下载；这只说明该官方页面的交付形式。

继续按用户明确要求联网查找，下载公开项目 [gym-super-mario-bros](https://github.com/Kautenja/gym-super-mario-bros) 的 `gym_super_mario_bros/_roms/super-mario-bros.nes`，固定 Git blob 为 `878ef21b5976a87c2fc19e780381816cbc769a65`。校验 Git blob 摘要、iNES header、总长 40,976 B、Mapper 0、32 KiB PRG 与 8 KiB CHR，无 trainer；文件 SHA-256 为 `ec299b990e8bfee8ba46e3f61d63b2e1ae5b8a2e431de84e2e4bbd692dc53586`。公开下载不能证明第三方获得了再分发授权；ROM 只保存在忽略的本地构建目录和设备文件系统，不进入版本化源码或公开资源包。来源及格式验证 receipt 位于本地 `roms/provenance.json`。

本轮刷新设备完整 LittleFS 备份为 18,481,152 B，SHA-256 `ddb96df241daaccd4389dd8f52447f100e8137234ad63614da670f1dfe46c4b6`，237 个文件，无 `.nes`。与前次 v15 迁移后的 inventory 比较，设备当前已移除 2048／Flappy Bird 的 45 个文件，新增六条 Core 验证记录，其余字节相同；该变化在本次部署前已存在，迁移以当前设备为准，不从旧备份恢复已卸载 App。

## 验证与部署

首次完整检查与构建在主机磁盘耗尽期间退出 120：host 后段明确记录 `Errno 28`，构建在 linker-script 生成阶段停止；没有部署该失败产物。确认 checkout 普通旧构建无打开文件后，仅删除其 1,845 个 `.o/.obj/.a`，共 1,461,318,800 B；逐文件 path／size／SHA-256 和打开文件检查留在本地 receipt。保留源码、配置、ELF／bin／map、候选和设备备份。不改代码重试，完整 production 构建退出 0。

| 项目 | 结果 |
|---|---|
| 冻结源码 | `/private/tmp/espocket-product-settings-source-v16-20261018` |
| 镜像 identity | `79cfba27d` |
| 输入 fingerprint | `5196934e3e88c99997a75f885bb664895929ccc631bfbeb0e40588ec6e09ff64` |
| App bytes | 14,557,888 |
| 相比 v15 增量 | 15,328 B |
| App 分区剩余 | 122,176 B |
| App SHA-256 | `17e2acd2166d90f599bdadfdc17c34e0bd606816344a14d312c3fdf5d6875289` |

组件选中路径、锁定依赖、production 补丁、配置、字形、冻结输入和归档 artifact 摘要校验通过；上一轮精灵录音交接的 41 个文件逐项保持摘要。前一版候选保留在 `/private/tmp/espocket-product-settings-build-v15-completed-20261018/candidate`。ELF 对比 `.dram0.data`、`.dram0.bss`、IRAM 和 `.ext_ram.bss` 静态增量均为零；Flash text +12,372 B、rodata +2,412 B、exception frame +540 B，不将该结果写成运行游戏的峰值内存验收。

完整检查第一次重试因 checkout 的忽略依赖 `espressif__esp-sr` 缺失而失败，主机测试共 211 项中的一项无法读取 `src/model_path.c`。从冻结源码恢复整个上游依赖，逐项核对补丁 manifest 的 792 个文件摘要后，再次执行 `python3 scripts/check.py`，退出 0：23 组 unittest、354 项、3 项条件跳过，耗时 408.81 秒。没有改测试断言或生产代码绕过环境缺失。文档检查也通过，共 498 个 Markdown 文件。

烧录前重新读取完整 LittleFS，摘要与此前备份相同；设备 hello 仍为 `77f910e7c`。通过真实 Quick Settings 将静音设为 On 并按实际 tile 状态验证。迁移保留 231 个既有文件字节，只新增两个图标文件和 `/roms/super_mario_bros.nes`，作废六条派生 Core 验证记录；挂载复验通过，文件系统余量 13,938,688 B，镜像 SHA-256 `36bdd1e21cbbbabe3fbf29e474a11f072e45e79f49f230398efc1b2f1f22687c`。NVS、模型、bootloader 和分区表不在此次 Flash 写入范围。

设备静音结果继续追加；不能将说明页或非 NES 来源截图写成真实游戏画面、物理倾斜、触摸手感或存档通过。本地原始证据位于 `build/mario-integration-20261018/`。

## 真机暴露的文件 IO 栈缺口

`79cfba27d` 的 App 和迁移后的 LittleFS 均写入并通过 Flash 校验。启动日志确认相同 ELF identity、10 个 Wi-Fi RX 缓冲和实际 IP；启动约 47 秒完成，期间重建六个失效的包验证记录。仍出现一次此前候选已有的启动触摸读错误，不将“无已知资源分配失败”扩写为“无错误日志”。三页 Launcher、独立 Mario 图标、页码变化和翻页回环通过真实设备的合成输入与截图验证。

首次运行 `test-apps.py 79cfba27d` 打开 Mario 后触发 `esp_task_stack_is_sane_cache_disabled()` 断言并重启，测试保留为 FAIL。用相同候选 ELF 解码 Backtrace，确认链路为 `NesMarioApp::on_start` → `std::filesystem::is_regular_file` → LittleFS `stat` → `esp_partition_read` → `esp_flash_read` → cache-disabled 栈断言。此时尚未执行 NES ROM 加载或音频初始化；LittleFS 的读取也要求内部栈，不能只处理写入。无需再制造一次相同硬件断言来区分已由精确 PC 证明的路径。

修复限于 App 私有 `nes_file_io.hpp`：文件检查、NES 加载和存档保存分别在临时 12 KiB 内部栈执行，join 后回收线程和栈；配置或分配失败返回错误，不回退外部栈。正常帧、Core worker 配置和服务的公共接口保持原设计。去掉加载前的重复文件检查，实际加载仍负责处理检查之后文件变化的错误。

Host 回归编译真实 App 方法与实际 file-IO helper，在平台边界替换 ESP pthread 配置、NES、文件系统等；要求每个 `stat`／load／save 离开回调线程，且请求内部、非 PSRAM 栈，并检查配置失败、操作抛错和调用者配置恢复。修复前同一测试在 `rom_exists` 的线程断言失败；修复后两项 Mario 回归通过。该 host 检查约束调用模式，不替代硬件 cache-disabled 栈检查。

修复源码冻结为 `/private/tmp/espocket-product-settings-source-v17-20261018`，只从 v16 叠加 Mario App。失败的 v16 固件和源码独立保留。首次重新配置被主机沙箱禁止读取进程树的 `sysctl()` 限制阻断，保留原日志，在同一隔离副本重试构建，没有为此修改依赖、配置或生产代码。新候选、完整 host 检查和复测结果位于 `build/mario-io-fix-20261018/`，继续追加。

修复构建已完成，镜像 identity `e2df8f34f`，输入 fingerprint `ef107dccabfa69983d1464e42fd141d8c6300e3cddb4cefc0f3c98dcb60c12eb`，App 14,561,280 B，比 v16 增加 3,392 B，分区余量 118,784 B。App SHA-256 `ba7d692cb72c23579a12d07517a38e7d6f3875608e8d18eb554bebb7908b0f39`。ELF 的内部 data/bss、IRAM 和外部静态 bss 增量均为零；12 KiB 是文件操作期间的动态栈请求，另有线程运行时开销，不能当作零峰值内存增量。完整 `python3 scripts/check.py` 退出 0，耗时 510.19 秒。

首次刷入前的 hello 在设备启动期间超时，没有执行 Flash 写入；保存该串口日志后自动复位，旧镜像正常启动、获得 IP，随后 hello 精确核对 `79cfba27d` 及 Watch Face 无前台 App 的状态。新一轮部署只写 factory App，保留现有 LittleFS（含 ROM）和 NVS。

## PSRAM 显示 DMA 缺口

`e2df8f34f` 刷入和启动通过，ROM 实际预读 40,976 B 耗时 177 ms，NES 运行时及音频管线创建成功；cache-disabled 栈断言不再出现。但第一次游戏绘制触发 `DMA TX underflow detected`、CO5300 提交失败，NES 日志的 `present_error=2`，随后 Quick Settings 的 snapshot 返回 `invalid_state`，整轮保持 FAIL。最初两个五秒窗口分别为 126/129 个 emulated frames、58/60 个 drawn frames；不能将“已加载”或 drawn 计数直接称为成功显示。原始报告为 `native-apps-fe1fa23f-ddbf-4a3d-8f4f-4c0e3c0645a3/report.json`。

精确检查 ESP-IDF 6.0.1 的 SPI ISR：该 TX underflow 仅在 `esp_ptr_external_ram(buffer_to_send)` 且 DMA OUT_EMPTY 时报告。LCD SPI IO 对 PSRAM 自动设置 `SPI_TRANS_DMA_USE_PSRAM`，该标志公开注明速度限制；IO 同时已按 bus 上限拆分大传输。因此修复放在真实 Panel HAL，不能只缩小 App 画面或把下溢日志忽略掉。

依据 ADR-0016 增加 HAL 0.8.4 的 `010-stage-external-display-dma.patch`，锁定完整源码、补丁和结果摘要。Generic panel 对外部内存帧按完整行暂存到内部 DMA 缓冲；当前 profile 一块 2,048 B，延迟至首次使用时分配，保留至 panel 销毁、IO 结束后释放。宽屏时至少容纳一个完整行，容量由实际 panel 宽度及 pixel format 限定。内部 LVGL 帧绕过暂存；保留既有 SPI 时钟、GUI 双缓冲和视频区域。首次分配记录该 capability 的真实 free/largest。

每条带复用 Panel 的完成序列与同步信号，只有末条带向外交付整帧完成，先前无关 GUI 的完成不能被过滤。整个帧共享一个期限；超时后保留并禁止改写仍在 DMA 使用的暂存，迟到条带不冒充整帧成功。Host 回归编译真实 draw／sync／submit／ISR 方法，DMA 边界拒绝 PSRAM 并验证所有行像素、单次完成、旧 GUI 完成、分配失败、无效区域、总期限、迟到完成和输入改变后的缓冲保留。原始 HAL 对同一输入失败，修复后两项通过。新候选仍需重新完整检查、构建及设备门槛；该改动增加最多一个行缓冲的常驻内部内存，须随设备验证记录，不能沿用 v17 的零动态增量结论。

## DMA 修复候选与触摸启动阻塞

冻结 v18 源码为 `/private/tmp/espocket-product-settings-source-v18-20261018`，仅在 v17 上叠加 HAL 补丁及对应测试、说明。production 构建退出 0，输入 fingerprint `dad0ef465f00bbf836d680e3f709fe12e9d08cd0b7432fa2f178b4b54ab7631e`，镜像 identity `2ce24cd60`。App 14,562,800 B，比 v17 增加 1,520 B，分区余量 117,264 B；SHA-256 `70dc2032923188b379303fe51c1f814bd2da529a1b585c6b6cc7a2d5d4fcce24`。静态 `.dram0.data` +32 B，内部／外部 bss 与 IRAM 无增量；首次外部帧另有 2,048 B 内部 DMA 动态缓冲，不能据此认定运行峰值预算通过。完整 `python3 scripts/check.py` 退出 0，23 组、356 项 unittest、3 项条件跳过，耗时 540.17 秒。精灵录音交接的 41 个文件摘要继续保持。

烧录前核对设备仍是 `e2df8f34f`、Watch Face 且无前台 App；只写 factory App，Flash 校验通过，LittleFS 和 NVS 保留。新版本两次自动 USB 复位均在约 6.2 秒出现 CST9217 所在 I²C 的 probe timeout，触摸接口未发布，System 以 `No display output with touch support is available` 停止初始化；尚未调用 NES 或首次分配 DMA 暂存。串口确认新 ELF identity。此前设备已有触摸总线故障历史，但本轮不能仅凭此归因或忽略失败。

已请求用户真正断电恢复，保留两份失败日志和待续步骤。新 DMA 修复的设备结果、三次游戏启动／暂停恢复／Home、Water／Calculator、Quick Settings／Wi-Fi 重启均未完成。测试前设置的静音 On 尚待系统恢复后还原原值 Off。原始产物、`candidate-identity.json`、`flash.json`、`host-checks.json`、`boot-failure-touch-1/`、`boot-failure-touch-2/` 和 `pending-device.json` 保存在 `build/mario-display-fix-20261018/`；不生成 PASS 验收 seal，不关闭 ticket。

## 断电后的恢复与游戏复测

用户反馈“无法开机，已断电重启”后，先读串口，不立即重刷。hello 精确核对 `2ce24cd60`；System 已处于 Watch Face、无前台 App。第一次截图返回 `invalid_state`，后续在截图前读取状态，确认当时已自动熄屏；发送一次合成 PWR 唤醒后，状态变为 display On，成功捕获 466×466 的完整精灵球表盘。不能用之前的 display On 快照断言数十秒后的截图调用仍为 On，也不将 USB 截图代替物理屏幕观察。此段原始证据位于 `build/boot-recovery-20261018/`。

随后在相同固件上执行原 `test-apps.py 2ce24cd60`，三次 Mario 启动、Quick Settings 覆盖／恢复、A／B 合成刺激、Home，以及 Water／Calculator 启动／返回全部通过，安静窗口无 QMI8658 反复初始化。十二个约五秒 NES 窗口的 `present_error` 均为 0，整轮无 DMA TX underflow、panic 或已知资源分配失败。每窗口仅 32–40 个 drawn frames，约 6.4–8 fps，仍有跳帧、backpressure 和 present drop；不将功能恢复写成流畅度达标，也不把 emulated frame 数冒充屏幕帧率。游戏截图机制仍只覆盖 LVGL，因此这些结果证明串口绘制链路和生命周期，不证明实际游戏像素、触摸／倾斜手感或关卡玩法。

游戏退出后自动复位一次，完整启动日志通过：相同 ELF identity，26.433 秒出现 `ESPocket started`，Wi-Fi 10 个 RX 缓冲并取得 IP，三阶段 heap 记录齐全，无已知资源失败。启动时仍有一次触摸 `ESP_ERR_INVALID_RESPONSE` 后自行继续，保留该现象；本轮正常启动不能关闭此前间歇性触摸总线问题。约 26 秒的启动等待与正常自动熄屏均可能造成黑屏观感，不能因此倒推用户当时唯一原因。原静音 Off 已由实际 Quick Settings tile 读回并恢复；系统控制复测结果继续追加。

Quick Settings 的静音 On／Off、亮度调节／恢复、Wi-Fi Off／On、Settings 入口和 Home 的输入与 tile 截图均完成。收尾脚本错误地要求开关 Wi-Fi 再次出现 `Init static rx buffer num: 10`，因此原报告为 FAIL；真实代码仅执行 `esp_wifi_stop()`／`esp_wifi_start()`，保留已经初始化的驱动，并不重新分配 RX 缓冲。保留该报告及原始串口，修正本地验收脚本后回放相同 trace：确认实际 Stop／Start 完成、重新连接及取得 IP，既有启动记录 RX=10，且本轮无资源或显示传输错误。该步骤是证据重判，未再次执行一轮 UI 操作；摘要锁定的重判报告为 `system-controls-rechecked/report.json`。最终处于 Watch Face、无前台 App，静音恢复 Off、亮度恢复 20%。

`build/mario-display-fix-20261018/acceptance.json` 只对 ROM 运行、显示传输及上述生命周期／代表性系统回归标记 PASS，明确 `game_performance_accepted=false`、`intermittent_touch_startup_issue_closed=false`，物理输入、游戏像素、声音、完整关卡、存档重载和完整资源预算继续未验。此次断电后的接管未再修改或重刷生产固件；`pending-device.json` 的原阻塞状态已被新启动和验收记录取代，历史两次启动失败不删除。

## 用户报告卡顿与偏色后的代码核查

用户实际观察到 Mario 卡顿、颜色不对。Display dataflow 的 Generic HAL panel 输出明确声明 `VisualByteOrder::Swap16`；NES 0.8.2 的 `setup_display_locked()` 只读 pixel format、尺寸和 slot，整个实现没有读取 `byte_order`。`nofrendo_buildpalette(..., 16)` 生成数值 RGB565，`convert_frame_to()` 直接写 `uint16_t`，在 ESP32-S3 上形成 Native 小端字节。正常 LVGL SPI 路径则在 bridge 中调用 `lv_draw_sw_rgb565_swap()`，所以系统界面正确不能证明 NES 直出正确。

本地主机 probe 抽取并编译当前候选的真实 `convert_frame_to()`，只替换 palette／输入缓冲等状态，以 RGB565 红色 `0xF800` 检验已声明的 Swap16 契约。运行 `python3 build/mario-color-performance-20261018/probe-color.py`，转换器实际输出 `00 f8`，要求 `f8 00`，子进程退出 1，稳定复现契约不匹配。该证据定位颜色路径中的真实 bug，但仍不能代替修复后的实际游戏颜色观察。正确修复应在 NES 消费输出契约处，Native buffer output 继续保持 Native，不能给所有显示源统一盲目换字节。

性能复核：实际渲染区域为 Fit 后的 347×304，像素量是 256×224 原始可见区域的 1.840 倍。2,048 B staging 每次仅容纳两行，因此每游戏帧需要 152 次同步条带提交；这是为修复 PSRAM DMA 下溢采用的小内存稳定路径，尚未做性能调优。十二个五秒日志窗口 `avg_draw` 为 47–51 ms，模拟与转换最大值亦明显偏高，并有跳帧和显示 backpressure。`avg_draw` 统计整个带画面的 emulator step，不是 LCD 独占耗时；`max_present` 只计异步入队，不能用它认定传输便宜。`drawn` 是 producer 绘制 step 计数，约 6.4–8 fps，不是独立测量的物理屏幕完成帧率。

因此现有证据支持颜色格式未适配，以及模拟／缩放转换／条带传输／跳帧调度存在成本；尚不能分配系统和 App 的 CPU 百分比，也不能声称硬件性能上限。后续实现应先覆盖 Native／Swap16 两类输出的真实 NES 回归，再分别计量转换和实际 DMA 完成耗时，优化条带批量与运行时数据访问；本次原因核查未改生产源码或再次烧录。原始诊断产物位于 `build/mario-color-performance-20261018/`。

## 直接抓取设备 NES 帧

用户要求自行截图后，使用设备内建 USB JTAG 抓取现有 `2ce24cd60` 的实际 NES 帧，未改生产源码或烧录固件。首次 OpenOCD `v0.12.0-esp32-20260304` 的默认 GDB 连接因检测 memory protection 而自动复位并调用 Flash map probe，触发 Cache error；该次没有有效帧，保留 `capture-gdb-reset-failed.log`、`capture-device-jtag-reset-failed.log`，不将调试器引起的失败混入无调试运行的性能或稳定性结论。设备随后正常重启，约 25.58 秒进入 System，RX=10、取得 IP。

改用 OpenOCD `v0.12.0-esp32-20260424` 和 GDB `17.1_20260402`，显式设置 `gdb memory_map disable`、`gdb flash_program disable`、`gdb breakpoint_override hard`，将 cpu0 的 `gdb-attach` 事件限定为 `halt`；GDB 同时关闭 remote memory-map packet。这样不触发自动复位或 Flash stub。以相同 ELF 在 `draw_staged_bitmap_locked` 的 entry 指令之后设置一次硬件断点，读取当前完整图像，随后删除断点并 detach。该连接的 detach 没有自动恢复 CPU，不能将 detach 成功当作设备恢复执行；后续显式 JTAG `halt; resume` 确认两个 CPU 均为 running，并把抓帧脚本改为在 detach 前显式 `monitor resume`。

实际参数为 `(59,81)–(406,385)`、347×304、data=`0x3d1a2ad4`，抓取 210,976 B；原始数据 SHA-256 `00fe9d4e527b39e23d15ec98e962fd0f6c36541519d5266695152f482e6535df`。`game-current-panel.png` 按已声明的屏幕 Swap16 契约将传输字解释为大端，得到绿色天空、紫色地面／标题；`game-expected-order.png` 将同一缓冲解释为 NES 原本输出的 Native RGB565，恢复蓝色天空与棕色地面／标题。`game-color-comparison.png` 并排显示前者与后者，`frame-capture.json` 记录来源与摘要。这是实际运行帧的截取及屏幕格式解码，未拍摄物理面板，也未在设备部署字节顺序修复；不能称为修复后的真机颜色验收。

抓帧期间静音 On。显式恢复前停顿约 138 秒，恢复后的 NES 异步显示请求超时；第一次退出／恢复静音脚本先后出现 hello timeout 和 snapshot invalid_state，均保留失败记录。该调试停顿及恢复后的错误不参与正常运行的性能／稳定性判断。结束 JTAG 后自动复位同一固件，重新验证启动，再还原原静音 Off；最终恢复结果继续追加。本轮只补齐实际游戏像素证据，功能与性能未验项保持原状态。

最终恢复完成：`jtag-final-recovery/report.json` 为 PASS，串口仍为 `2ce24cd60`，26.565 秒进入 System，Wi-Fi RX=10 并取得 IP。`quick-settings-16f40e5c-5bcf-4d12-a2e8-8411856b82da/report.json` 确认静音 Off 的真实 tile，结束于 Watch Face、无前台 App。`frame-capture.json` 已关联这两份收尾证据，JTAG 服务已停止。
