# Mario 输出颜色、进入游戏与速度修复

Date: 2026-10-18
Owner: [028/12](../issues/12-super-mario-nes.md)

## 原始信号与反馈循环

用户报告 Mario 偏色、慢到无法游玩，并授权自动修复、部署和测试。此前 `2ce24cd60` 的 12 个名义 5 秒窗口平均每秒 7 个 drawn producer frame、19.63 个模拟帧；`avg_draw` 平均 48.75 ms，含模拟、转换与入队，不能作为纯 LCD 耗时。该基线主要是标题页，后续关卡结果必须单独标注。

上一轮取得实际 347×304、210,976 bytes 的生产帧缓冲，按屏幕 Swap16 契约解码出现绿色天空／紫色地面；同一数据按 Native 解码恢复蓝色／棕色。实际 NES 转换函数 probe 复现 red bytes `00 f8`，屏幕要求 `f8 00`。它是 DMA 前的真实生产帧，并非 OLED 照片。

按优先级检验三个性能假设：小 DMA 条带阻塞共享执行；调色板／缩放索引的 PSRAM 访问；共享服务执行中的音频等待。分别保留原始结果，不以更换场景或汇总 enqueue 时间推导最终屏幕 FPS。

## 第一版候选

源自冻结 v18，只叠加 NES 字节序补丁、HAL 条带批量补丁与 Mario Start 输入／资源；保留其他会话已经整合的产品代码和资源。

- NES 在真实 Output 选择处消费 `byte_order`，载入时一次编码 256 项调色板。真实生产 selection、palette 与 converter 的 host harness 验证 Native、Swap16、明确大小端、Panel／Buffer、原尺寸／缩放及 padding；原始组件产生断言失败，补丁组件通过。
- Generic HAL 保留外部内存的安全暂存与完成／deadline 语义；内部 DMA 缓冲由 2 KiB 改为 8 KiB，347×304 从 152 条带降为 28 条带。内部 GUI 缓冲先判内存归属，跳过板级 bus 查询。真实 draw／submit／ISR 回归覆盖像素、整帧通知、旧 GUI 完成、分配失败与超时后复用。
- 原 Start 仅在加载后 250 ms 内按住，无法保证 ROM 接受输入，实际截图一直停在标题。移除启动即按，底部中央提供 `START / PAUSE` 区域，按下和释放映射 Start，不同时发送 A/B。倾斜、跑跳滑动和系统导航保持原 Owner。

候选 `14a51dfd3`，App 14,564,224 bytes，分区余量 115,840 bytes；App SHA256 `1145b633b05d618bb2ee3c51b2191036533fe8db2482cf6a1d1d174e1c4ecd62`，输入 fingerprint `e2386bdb63eecec8edab0927e1a41a8877989ba99fb830764267858c96d54f2c`。源码为 `/private/tmp/espocket-product-settings-source-v19-20261018`，本地证据为 `build/mario-speed-fix-20261018/`。

完整 host run 执行 358 cases，唯一失败是 production patch-list 预期未包含新增 NES Owner 补丁。更新该预期后，其整个 31-case 文件复跑通过；保留完整失败日志和纠正后的日志，不将初次 run 改写为成功。隔离固件编译、源输入／组件路径／产物 hash 核对通过。

设备已临时静音。App-only 烧录及后续速度、实际关卡帧和系统回归尚在执行；此处不预先判定性能或整机资源通过。

## 第一版设备结果与下一变量

`14a51dfd3` App-only 烧录 hash 校验通过，启动约 26 秒，RX buffers=10，Wi-Fi/IP 正常。DMA 日志确认暂存 8,192 bytes，分配后 DMA free=44,519、largest=25,600。第一、二个名义 5 秒窗口（标题）分别 frames/drawn=106/44、105/42；后续输入后窗口最低 88/29，`avg_draw` 最高 73 ms，纯转换最大 40 ms。稳定阶段 backpressure=0、present_error=0，说明减少条带解决了持续显示背压，但没有解决游戏速度；不能把脚本的功能 PASS 当作性能验收。

直接在游戏运行时等待 HAL hardware breakpoint 的 JTAG 截帧超时，未获得图片。调试停顿后进入 panic handler；保留 GDB/OpenOCD 失败日志，正常复位后恢复启动、RX=10 和网络。该调试诱发失败与普通游戏的稳定窗口分开，不归因于同一产品故障。后续只在 Quick Settings 暂停 NES 后，短暂停机读取最后生产帧，并关闭 GDB 对 char* 参数的无限打印，避免截帧本身耗尽 DMA deadline。

第二个独立性能变量使用 NES 既有专用 scheduler 配置：两个 8 KiB 内部栈、priority=7、两个 core、poll=1 ms。原共享 Service worker 栈在 PSRAM，且承担其他服务阻塞调用。此阶段保持 v19 ROM、转换算法、画面大小和 DMA 算法完全相同；仅当实测与资源／退出回归通过后才接受该配置。调色板／缩放 LUT 的局部性优化仍未混入这一对比。

## 专用线程候选的反证：Kconfig 关闭未生效

候选 `4e3570c5e` 的配置文件确为 worker stack external=n，但实际 `macro_configs.h` 对未定义的 `CONFIG_BROOKESIA_EMULATION_NES_WORKER_STACK_IN_EXT` 回退为 1。ESP Kconfig 对 n 不生成宏，所以第二版实际是“专用 scheduler + 外部栈”，不能作为内部栈性能的有效检验。稳定关卡窗口约 26–27 个模拟帧／秒、9 个 drawn producer frame／秒，仍然不接受。

新增真实生产头文件回归：开启 worker 且 ESP Kconfig n 时应得到 0；原始组件失败，补丁后通过；同时覆盖 ESP y、非 ESP 原默认值与显式覆盖。第二个 NES 维护补丁仅修复这个 ESP 布尔适配，不改变 PC 默认值或新建线程 Owner。产品构建入口同时纠正旧 sdkconfig，避免只改 defaults 后旧缓存仍关闭专用 worker；numeric core=0 必须保留为数值，不能作为 bool n。

第二版暂停后用 OpenOCD 只读取得实际 1-1 关卡的 347×304 帧，SHA256 `62cc46326dbf4c5ebf2226487295764c577168debed13c5749a656ed240b0064`，画面显示蓝色天空、棕色地砖及 Mario，Start 已进入游戏。此图来自真实 producer buffer，不是 OLED 摄影。两秒左右的调试停顿／PSRAM 读取后仍观察到 Cache error，需正常复位恢复；此调试工具路径不再继续试验，不能作为普通运行稳定性通过或生产故障原因。最终验收优先使用未接 JTAG 的稳定运行、已有实际帧、生产像素回归和正常重启。

## 内部栈实测与 CPU 指令局部性候选

候选 `77bb97fa2`，App 14,564,960 bytes，SHA256 `29737434363c1aaa3f8f0b7704a94c97170560502eafbeb023851d3fc79da038`，输入 fingerprint `873e4c77dfbad5c43eb18fd74edbbd2480e87c182a29566b0c0a890cefff51f1`。完整 host 361 cases 通过，App-only 写入、校验、启动、RX=10 与联网通过。启动 internal_free=37,059、DMA free=29,271；NES DMA 暂存后 free=26,499，较外部栈版少约 16 KiB，配置与实际内存变化一致。

证据为 `build/mario-worker-config-fix-20261018/`。实际关卡稳定窗口约 135–144 模拟帧、45–48 producer drawn／约 5 秒，即约 27–29／9–10 每秒；内部栈没有带来足够性能改善，不能接受为流畅度修复。Quick Settings 打开／恢复后，Home 停止期间 snapshot 返回 invalid_state，脚本提前结束；原 FAIL 保留，不将它改写为完整回归通过。后续测试在 Home 之后留出有界停止窗口，并重新验证；若稳定状态仍失败则继续查产品生命周期。

下一变量只将已有 `nes6502_execute` 热点置于 IRAM，保持 ROM、全尺寸画面、显示算法与内部线程栈不变。链接 map 显示该函数约 15 KiB，而 S3 当前指令缓存仅 16 KiB；它与 PPU／APU／内存访问函数共享缓存，存在频繁换入的可检验假设。新增组件可选 Kconfig（默认 n）和独立补丁，产品构建明确开启；真实 CPU 源码的编译回归验证函数 section，并执行相同的加载、加法、零页读写、分支与跳转程序。原始组件忽略该选择时 section 断言失败，补丁后开／关均通过指令行为检查。需独立验证实际设备速度，以及约 16 KiB IRAM 开销后的启动、音频、DMA 和退出资源，尚未判定通过。

内部栈候选再次执行同一关卡／QS／Home 测试，在 Home 后观察 3 秒的版本完整通过，最终表盘状态正确；稳定窗口 27.23–28.46 模拟帧／秒、8.94–9.55 producer drawn／秒，性能仍不接受。证据保留在同目录 `benchmark-15ba1899-224c-4352-8342-3d3b5e2100b7/report.json`。

继续检查调度：真实 `frame_task` 在一帧严重超时后把下一期限设置为 `after_step + period`，额外插入完整 16 ms 等待。使用该生产控制流并仅替换时钟／帧执行依赖的 host probe，在 45 ms、100 ms 帧耗时下复现“超时后仍多等一帧”的断言失败。后续应保留正常和轻微迟到的 cadence，严重超时只钳制到当前时刻，避免无限补跑，也避免额外 idle；此修正尚未进入 CPU IRAM 对比候选。

CPU IRAM 对比候选 `107751d07`：App 14,565,648 bytes，SHA256 `f9f5ceda59075afcfe30d244c0e9856aca102648a954e96e5f097c9d4d9c69f6`，输入 fingerprint `8976dd46b1c80833a52e9636120e00eadaa2e65c262a9b8c4f0ed2f3d153dd64`。完整 host 363 cases 通过、隔离编译通过，链接符号 `nes6502_execute=0x40377c88` 确在内部指令 RAM；设备性能与内存检查继续待验。证据目录 `build/mario-cpu-iram-fix-20261018/`。

本机磁盘不足约 500 MiB，为后续隔离链接将本轮历史 v19、v20 的调试 ELF 无损 gzip 压缩，逐个解压流复核原 manifest 的 bytes／SHA256 后才替换原文件；固件 bin 和 manifest 保留。对应 candidate 中 `elf-compression.json` 给出原路径、压缩路径和恢复命令，调试时先还原 `.elf`；不将压缩后的候选假装为原目录可直接完整复核的状态。当前 v21 回退候选及 v22 构建产物保持原形式。

CPU IRAM 候选 App-only 烧录、正常复位启动、RX=10、联网与同一关卡／QS／Home 自动测试通过。启动 DMA free=12,935，游戏 8 KiB 暂存后 free=10,803、largest=6,144；该余量较紧，需要在最终候选继续验证其他 App，不能只验 Mario。稳定关卡约 32.3–33.5 模拟帧／秒、10.8–11.2 producer drawn／秒，优于内部栈 Flash 版，但仍不接受为流畅度修复。Draw step 均值约 38 ms，转换最大约 23–29 ms；后续只修改严重超时后的 deadline，并保留当前分辨率、CPU IRAM、线程优先级等作为控制变量。

新增完成计数仅在真实 Panel `Presented` 回调路径增加，未将 Queued、Dropped 或 Error 当作成功。通过真实 `release_present_buffer` 的 host 回归区分队列、错误、非活动源和实际完成。后续性能门槛同时要求稳定模拟速度及实际 HAL Panel 完成率；此完成率仍非 OLED 光学测量。

## 内存复核否决与产品配置修正

CPU IRAM 版的 BLE／Water／Calculator 页面与导航脚本曾报 PASS，但再次检查原串口发现 6 条 `allocate DMA buffer failed`／`allocate memory for dma descriptor failed`。原资源 classifier 只覆盖 `failed to allocate` 等顺序，漏掉 I2S 的倒序；已用真实日志形成 RED 回归并修复，新的 `memory-admission-recheck.json` 明确判 FAIL。之前页面 PASS 不能作为音频资源通过，也不接受该镜像的完整产品回归。

仅加入 pacing／completion 的冻结 v23 仍使用同一 IRAM＋内部栈策略，因此保留其编译证据，不再烧录已知资源不足配置。内部栈实测对速度收益很小却占约 16 KiB，产品改回两个外部 8 KiB 栈，为 I2S／DMA 释放内部内存；保留已经获得实测收益的 CPU IRAM。另从真实配置确认 NES priority=7，高于共享 Display／Audio priority=5；条带传输每次完成后，较低优先级的渲染执行可能被 CPU producer 抢占。下一产品候选将 NES 调整为 4，并以真实 Panel 完成率检验这一预测。

为避免继续烧录已知音频资源退化的版本，下一候选合并必要的内存回退、优先级配置和已经通过生产控制流回归的 pacing 修正。它不能用于独立归因三项改动各自贡献，只能与保留的原始基线比较最终速度、真实完成率及 BLE→音频→显示资源回归。保持相同 ROM、347×304 画面与输入脚本；未验证条件继续开放。

修正资源／调度配置的 v24 候选 `d2515170a`：App 14,565,792 bytes，SHA256 `05ae3b5716c2f1d2b32ee47f20d42a8f864eb79426741e59562accaac6cb9e66`，输入 fingerprint `60bf3177b27dcf7edd706e478461473f15b2b04ab41290db3f02cbb2d4ea0463`。冻结源码为 `/private/tmp/espocket-product-settings-source-v24-20261018`，完整 host 368 cases（2 skipped）与隔离构建通过；设备烧录及后续验收证据在 `build/mario-reliable-speed-fix-20261018/`，此处尚不判定速度／音频通过。

继续按同样校验流程压缩 v21、v22、v23 调试 ELF，bin／配置／manifest 及原 SHA 保留，恢复说明在各 candidate 的 `elf-compression.json`；最新 v24 保持原始候选形式。单独比较 CPU interpreter 的编译优化级别，O3／O2／Os 目标代码约 15,534／15,535／15,312 bytes，没有足够内部内存收益，因此未采用，仍保持原 O3；不能从代码体积推导运行速度。


## v24 反证与原生像素／缓冲回收候选

v24 `d2515170a` 实测稳定关卡只有约 13–14 模拟帧／秒、4.4–4.7 producer 与 Panel 完成／秒；priority=4 让 NES 被后台服务挤占，否决该配置，恢复 priority=7。外部栈恢复约 16 KiB 游戏期 DMA 余量，但 BLE 打开后进入 Quick Settings 仍复现一组 I2S DMA 分配错误，改进后的 resource classifier 将 `native-apps-d9221dc7-bdd0-4fa0-8acc-ae3dc72c7008` 明确判 FAIL。不能将此前功能运行或新增内存视为资源已通过。

冻结 v25 已完成 prepare，但未构建或烧录。其产品选择为 NES 既有 Native 模式，256×224 居中于原 348×304 安全区域，比此前 347×304 的输出减少约 46% 像素，去掉放大映射；这是明确的画面尺寸取舍。新增真实 App load 参数断言先 RED、后 GREEN，输出回归已经覆盖 Native 的字节序与 stride。因同一 HAL 仍在帧完成后保留 8 KiB DMA 暂存，未直接接受该候选。

下一候选 v26 在上述输入上叠加 HAL 012：帧完成或确定无在途传输的失败路径释放暂存；真实超时仍保留内存，避免迟到 DMA 使用已释放缓冲。提交失败清除虚假的在途序号，后续调用能重试；首次分配日志不随帧重复。真实 HAL host harness 在旧补丁上由“完成帧仍占内存”断言 RED，新补丁后像素、旧 GUI 完成、总 deadline、超时保留、提交失败后重试、分配失败均 GREEN。原 managed component 未修改。

v26 来源 `/private/tmp/espocket-product-settings-source-v26-20261018`，输入 fingerprint `89a715dd2c1eefc2f17bffc2d685d51157bc0e5cea0b574e771ce7f8f513e6ac`。证据目录 `build/mario-native-memory-fix-20261018/`。速度和资源需在烧录后继续判定；不能对 Native、优先级和内存策略的组合结果分别归因。


v26 完整 host 368 cases（2 skipped）通过。首次最终链接因本机磁盘不足失败，保留原日志；无损压缩 v24 调试 ELF 并按原 manifest 校验 bytes／SHA 后重试成功。v24 bin／配置与恢复说明保留。v26 镜像 `fe1c52c8f`，App 14,565,936 bytes，SHA256 `d5a991b93a46e4463f3df2563afeb8d0d69b9e17221a6d574438b0155b813850`，分区余量 114,128 bytes。冻结输入、组件选择和之前接管的 41 个语音资源文件核对通过；开始 App-only 烧录，设备结果尚未判定。


v26 烧录摘要、约 26 秒启动及联网通过，仍记录初次触摸读取错误后恢复；不据此关闭物理触摸验收。关卡窗口约 45–47 模拟帧／秒、15 producer drawn／秒，Panel 完成约 10–13／秒，backpressure 和队列 drop 仍明显；性能门槛 FAIL。BLE→Quick Settings 再次复现 I2S DMA 分配错误，设备资源回归 FAIL，不能将缓冲回收单独当作完整音频修复。

进一步区分三个假设：Display 的共享 scheduler 被其他服务／较高优先级 producer 挤占；IRAM 与 GUI 常驻双缓冲使 BLE＋codec 同时运行时内部 RAM 不足；转换与模拟本身仍可能限制帧率。冻结 v27 先合并解决前两项：Display 的可选专用两个 worker（PSRAM 栈，priority=8，core=0/1），默认上游行为不变；System 显式 GUI 条带从 16 行降为 8 行，每块 7,456 bytes，比原双缓冲节约 14,912 bytes。NES 使用自身显示源，不经 GUI draw buffers，此处不减少 NES 像素。触摸与持续 render loop 需要两个 worker；真实构造函数回归验证共享／独立执行及 external=n 的布尔语义。真实产品启动 harness 的 8 KiB／buffer 预算断言在 16 行版本 RED、8 行版本 GREEN，同时保留逐项失败清理。

v27 输入 fingerprint `a30d647fdb0724bd84935f9dbf02c718981da7b4e4b3d4f72ee2f65be0ac9c62`，源码 `/private/tmp/espocket-product-settings-source-v27-20261018`，证据 `build/mario-display-isolation-fix-20261018/`。首次完整 host run 因本机磁盘耗尽退出 120，不判通过；中止的 ELF gzip 不完整产物删除，原 ELF 保留。将本任务历史 v19–26 的 map 文件逐个无损 gzip 并解压流核对摘要，保留恢复 receipt；v26 ELF 同样核对后压缩，再删除重复的 build cache ELF，恢复约 1.1 GiB 可用空间。完整 host 和构建重新执行，设备资源／性能尚待新结果。


v27 完整 host 重跑 370 cases（2 skipped）通过；隔离构建与输入／产物核对通过。镜像 `f1820e87c`，App 14,566,976 bytes，SHA256 `3048d90ac115efebdb104e21f06ff0034884e1ea4e96383a8f9800bbe0d57c07`，分区余量 113,088 bytes；原 41 个语音交接文件保留并核对。开始 App-only 烧录，性能和设备内存结果仍开放。


v27 App-only 烧录摘要通过，启动 RX=10、联网通过；内部空闲约 33,895 bytes、DMA free=26,107，比 v26 约增加 12.8 KiB，扣除新增线程开销后与 GUI 双缓冲节约吻合。BLE→Quick Settings 已跨过原 I2S 分配失败位置。后续 Mario 测试被交错串口误判打断：`NES perf` 的 `audio=enabled` 后半行被 USB 测试响应拆开，实际并未出现 muted／disabled。保留原 FAIL，并用该原始日志重放恢复 4 个完整 enabled 窗口，修正本轮测量脚本，未修改固件来隐藏错误。完整应用回归继续开放。

同脚本关卡在 BLE 使用后约 32–40 模拟帧／秒、11–13 Panel 完成／秒；正常复位后仍约 30–37／10–12。两轮背压、队列丢帧与 present_error 均为 0，但没有获得可玩速度，因此不接受 v27 为性能修复。BLE 历史不能解释主要退化。v28 只改变核心分配：两个 NES worker 固定 core1，两个 Display worker 固定 core0；原优先级、IRAM、Native 像素、DMA 与 GUI 内存预算均保留。以相同 ROM 与关卡脚本检验核心争用假设。


v28 完整 host 370 cases（2 skipped）通过，独立构建、冻结输入、组件路径与语音交接资源核对通过。源码 `/private/tmp/espocket-product-settings-source-v28-20261018`，fingerprint `e540606fb9db36af060c43e76b395ca45e965fd16c51561c23664dfa2a4cacb0`；镜像 `9f62761ca`，App 14,566,960 bytes，SHA256 `13cffe042142b0f4b3960cc4b7c27a5bd42bb099c7ea6b266882a4efe86703bc`。证据为 `build/mario-core-affinity-fix-20261018/`。v27 map／ELF 已按原摘要无损压缩，重复 cache ELF 校验一致后移除以保留链接空间。v28 开始 App-only 烧录，结果待后续设备判定。


## v28 看门狗与可靠性修正

v28 在同一关卡复现 CPU1 Idle 看门狗，设备日志 `build/mario-core-affinity-fix-20261018/benchmark-8a12f704-1db3-4072-b844-6ff367242c75/serial.log`。前两窗口约 40、35 模拟帧／秒，随后中断；不能接受该核心配置。回溯指向实际 NES frame task，任务名为 System2。不能只从 Kconfig 或构造函数推出实际执行配置；下一候选增加一次 frame worker 实际配置日志，并恢复 NES core1/0，Display 暂保留 core0/0。正常复位已恢复 Home。

复核发现上游 ThreadConfig::apply 未初始化 ESP pthread 的 inherit_cfg。真实 apply 方法与 ESP 默认结构的主机 probe 使用编译器确定性 pattern 填充，旧代码 RED、新 004 默认初始化 GREEN；明确设置的名称、核心、优先级、栈大小和内存类型均保留。此缺陷可能影响后代配置，但未把它单独认定为本次看门狗原因。另核对真实编译器宏：Boost Thread 已选择 ESP32 的实时等待时钟，排除其 monotonic 配置假设；宏证据保存在本轮 build 目录。

HAL 012 的失败后重试覆盖此前只包含再次 staged 提交；新增“staged 提交失败→GUI 直接提交→再次 staged”真实函数序列复现 GUI 完成被吞的 RED。修正为只有已提交且未完成的 DMA 才保留对应 suppression sequence，新测试 GREEN，同时保留超时在途缓冲、迟到回调、像素、总期限和分配失败回归。

NES 006 扩展已有 opt-in CPU IRAM 到 mem_getbyte／putbyte／getword，不启用绕过 handler 的 FASTMEM。真实方法的编译 section 与内存访问测试旧版 RED、新版 GREEN，覆盖 RAM、镜像、handler 优先、未映射与跨页读。设备性能仍需实际比较，不能从 placement 推导达标。

v29 冻结源码 `/private/tmp/espocket-product-settings-source-v29-20261018`，fingerprint `0dbacb0017d1bb3b5694f55c8d336fa78a16c1e609a2f2582d963116d0985bf5`，证据目录 `build/mario-runtime-reliability-fix-20261018/`。v28 ELF／map 无损压缩并解压流验证原摘要，保留恢复 receipt 和 bin。构建与设备结果待后续记录。

v29 主机检查 374 cases（2 skipped）、完整隔离构建、冻结输入／组件路径／语音资源核对通过。镜像 `aeb2de283`，App 14,567,456 bytes，SHA256 `fb27e43cf6e5455284876a9a97fd72396e2fe18d381dcac5a5c298611a258cf8`，分区余量 112,608 bytes。map 已确认 mem_getbyte／putbyte／getword 进入 0x4037 开头的内部指令地址。App-only 烧录进行中，速度、设备资源与稳定性不提前判定。


v29 App-only 烧录和 Flash 读回摘要核对通过，但首次启动及一次正常复位均在触摸 I²C probe 超时后退出，未出现 System started。两次日志保存在 `boot/` 与 `boot-retry/`；这属于此前同设备已出现过的间歇性启动故障，本次不能断言与调度修改无关，也不能将烧录成功当作启动验收。已请求用户真正断电，待恢复后继续同一候选关卡测速和联合回归；原静音 On／亮度 20% 尚待恢复成功后还原静音 Off。此处无性能 PASS、无玩法完成结论。


v29 用户真正断电后恢复 Home，USB hello 确认 aeb2de283；恢复证据 `cold-power-recovery/report.json`，未捕获完整冷启动日志，不能补记 RX=10 已观察。无人关卡基准 `benchmark-d932b1b8-397d-4bca-9519-c85568bb1a74/report.json` 功能路径通过、性能失败：稳定约 30–34 模拟帧／秒、10–11 producer 与 Panel 完成／秒，无 present_error。首帧实际为 SvcNES1/core0/priority7/外部栈。继续 v30 单变量对比 NES 两个 worker 均在 core1，保留 v29 pthread 默认初始化与全部其他配置；v28 同 affinity 看门狗风险仍需实际复验，不归因为未证实原因。


v30 完整主机回归 374 cases（2 skipped）通过，隔离构建、输入／组件路径／41 项语音交接文件核对通过。镜像 `c16683171`，App 14,567,440 bytes，SHA256 `3df15ba038772ef545f2f5c3dc9e02c3e8b9ca5851db38db77e2fb5aa443ddbd`；fingerprint `dd06521750e120e57b00710302fdda73023568acb415be04d166416160790c8a`，源码 `/private/tmp/espocket-product-settings-source-v30-20261018`。本次仅 NES 第二 worker 的核心从 0 改为 1，证据目录 `build/mario-core-comparison-20261018/`；设备结果待测。


v30 App-only Flash 摘要通过，启动成功、RX=10、联网成功；初始 touch read error 仍出现但完成启动，不将其视为彻底修复。首个基准点进 Calculator，作为导航脚本 FAIL 保留；随后截图核对实际三组入口并以页脚像素确认目标组，未修改固件隐藏问题。有效基准 `benchmark-a142dbc3-0c4a-493d-88b2-2626dc904a24/` 功能通过，稳定 50.78–52.66 模拟帧／秒、16.99–17.69 producer／秒、16.95–17.49 Panel 完成／秒；无看门狗／present_error，但初期及恢复有队列丢帧（累计 12），性能门槛未通过。首帧为 SvcNES0/core1/priority7/外部栈；音频 enabled 但积压和丢弃明显，不将 pipeline 启动当作声音流畅。下一对比仅优化 Native 转换写入，不改变画面像素、跳帧门槛或音频配置。


v30 联合回归 `native-apps-7835b273-5f4e-486d-9a7b-61b6bc7c58e2/` 在第一轮 Mario 恢复后两秒观察到 3 次 QMI8658 重新初始化，明确 FAIL；有效基准日志同样有 30 次初始化，不能把无 WDT 当作输入稳定。真实 SamplingSession 在任意 io／invalid_sample 立即 stop，并等待一秒重试，这会放大瞬时错误；新增寄存器替身驱动的真实 BoardSource＋SamplingSession 序列，单次 I/O 故障后应保留 lease、下一新鲜样本 generation 不变，旧实现 RED（refs/device 断言），调整为持续一秒无进展才重建后 GREEN；持续失败、代际恢复、stop、原其他清理用例仍通过。没有将具体硬件错误原因未经观测归为 I²C 超时；设备回归仍待验证。v31 仅像素写入候选先保留构建，不单独烧录，下一候选合入此已复现可靠性修复后统一验证。


v31 仅 Native 成对写入的隔离构建通过，未烧录。镜像 `2553c3c52`、App SHA256 `f4107974cd3ea7fc82bc803ba6dc202300eeadc501784b3f7dd3fd6f38ef0f09`。v32 在同一来源上合入真实 SamplingSession 瞬时读取恢复修复，像素、核心、优先级和 20 ms 事务界限保留；输入 fingerprint `6b32e2f4b2ebf5debeb161d645b3de8ad24fa9469a6cb7be6d08420b5fd627f9`，源码 `/private/tmp/espocket-product-settings-source-v32-20261018`，证据 `build/mario-input-recovery-20261018/`。完整隔离构建和输入／41 项语音交接文件核对通过，镜像 `e1151b492`，App 14,567,520 bytes，SHA256 `1d146bbf2ace14936e496632d55d230e939bbb602d0a8e5083db8597837843f7`。主机检查和设备结果随后记录。

本机磁盘不足导致两次 v31 ELF gzip 不完整，原始 ELF 一直保留；核对不完整压缩后仅移除失败副本。先无损压缩 map，再以 gzip level6 保留 ELF，解压流核对 SHA／大小后才释放原件；v17–18 ELF 与 v19–30 历史 gzip 也按原 manifest 无损核对后压缩／重压缩，receipt 保存于本轮证据及各历史候选。没有删除无关文件、原固件或设备数据。


v32 374 cases（2 skipped）、App-only Flash、启动 RX=10／联网通过；基准 `benchmark-322f9e30-6d55-4b8a-bc4c-08f0b0ffa70e/` 失败，约 40–45 模拟帧／秒、15 绘制／秒，随后 CPU1 Idle 看门狗。唯一初始 QMI 初始化后没有再重建，短暂错误恢复效果先获得此窗口证据，但不能据此通过整轮。反汇编确认 ESP-IDF `-fno-builtin-memcpy` 将候选 007 的每个四字节复制保留为函数调用，每帧 28,672 次；新增相同编译选项下实际转换函数的 memcpy 计数 RED。007 未获得收益，撤回默认 manifest 和当前源码，原字节保存在 v31/v32 冻结候选，保留对齐／行距／无逐像素库调用的扩展回归。

看门狗捕获 CPU1 当前任务 `audio_feeder_ta`，addr2line 指向 esp_gmf_rate_cvt_process→esp_gmf_element_process_running→esp_gmf_thread_fun。运行日志显示硬件 I²S TX/RX=16000、目标 rate=16000，而 NES 生成 22050 Hz mono，音频队列一直约 32 帧且不断丢弃；不能把一次栈快照当作全部耗时比例。下一候选让 NES 原生生成 16000 Hz，匹配既有产品 Audio 时钟，保留原音频硬件配置、CPU 频率、看门狗、线程、像素与标量展开转换；设备需重测。


v32 看门狗后退出请求得到 snapshot invalid_state；一次正常复位恢复 Home，`watchdog-recovery/report.json` 启动与 RX=10／联网通过，未再次要求物理断电。v33 冻结源码 `/private/tmp/espocket-product-settings-source-v33-20261018`，fingerprint `275829c45cdbc4f8f23ab1a7f4f3b6274688aa65985eceb3c6849f2a19cd2859`；恢复标量转换，生产 NES sample rate=16000，保留瞬时 IMU 恢复。374 cases（2 skipped）、完整隔离构建、输入与 41 项语音交接文件核对通过。镜像 `654579ff8`，App 14,567,504 bytes，SHA256 `17c322c2f755a26dd6aaf7578d13a49950860eac002066bed4e4e71002837539`，证据 `build/mario-audio-rate-fix-20261018/`。设备结果待实测。


v33 App-only 烧录摘要与启动 RX=10／联网通过；性能基准仍 FAIL：稳定 49.95–51.31 模拟帧／秒、16.78–17.17 producer／Panel 完成／秒。无 present_error／WDT，但 16000 Hz 对齐并未消除主要瓶颈，音频队列仍有积压和丢弃。不能称为可玩。三轮 Mario 启停／QS 恢复与 BLE 切换已观察通过，Mario quiet window 的 QMI 重建数均为 0；其后本机磁盘写入失败，中断的联合回归不记整轮 PASS。历史 ELF／map 无损压缩、流式解压核对摘要和大小后释放原件，保留候选与 receipt。下一候选 v34 仅临时启用 FreeRTOS 任务 CPU runtime 采样，区分 NES、音频、Display、System 与 idle 占用；测量后删除探针与配置，不将带探针的 FPS 作为最终验收。


v33 补测联合回归 `native-apps-3fee5df4-5e44-480a-9173-8f2931ed9033` 的 BLE→Mario→Water→Calculator 全部 PASS，与此前三轮 Mario 记录共同补齐原磁盘中断范围；未将已失败的帧率门槛改为 PASS。系统控制 `system-controls-62349345-797b-4d25-8bb9-1bbe60c770b2` 的静音／亮度恢复／Wi-Fi Stop→Start 重连／Settings→Home PASS，资源错误与显示传输错误均为 0。已回到 Home 并重新静音，以继续无人性能测量。

v34 临时 CPU 采样构建首次在配置复核阶段停止：S3 选择 ESP_TIMER 后不生成 CPU_CLK choice 项，不能要求输出一个不存在的 `# ... is not set`。移除该不存在项的校验，保存失败输入、原校验器与重建 receipt，重新 stage 隔离候选；没有跳过配置复核。完整 host 检查仍为 374 cases（2 skipped）PASS。


v34 临时采样镜像完整隔离构建、输入／组件路径／41 项语音交接文件核对通过。源码 `/private/tmp/espocket-product-settings-source-v34-20261018`，fingerprint `0fbf323db7d36bf3817475fd30c258382e3c4a9116429fba3c0bc5a1a36ee9fe`；镜像 `75bb80e8b`，App 14,571,568 bytes，SHA256 `7c366191c4e404d7576a7c9e38990fae50ab02f4b8aeb577a058fe907da9f3b6`，余量 108,496 bytes。App-only 烧录与写入摘要校验 PASS；v33 原候选及 v34 ELF 均保留原摘要可恢复压缩副本。设备测量证据目录 `build/mario-cpu-profile-20261018/`，不把临时采样镜像作为最终交付。

## 空闲调度与静音恢复复核

v34 的任务运行计数完整窗口总计约两核 200%，System 三 worker 合计约一核 77–78%，Display 两 worker 约 36–38%，NES 两 worker 约 62%；这是任务 CPU 归属，不能单独当作无效工作比例。证据 `build/mario-cpu-profile-20261018/benchmark-d1408068-42eb-48e3-890d-cd3e6315293b/cpu-report.json`。

v35 镜像 `a98c528cc`，App 14,572,304 bytes，fingerprint `9b07068dd1d9f9b48ee439f072fd21972f95d20dacfe772c9de83b37567211ab`。主机检查 374 cases（3 skipped）、隔离构建、App-only Flash 摘要及启动通过。临时 dispatcher 探针记录 System 每 5 秒约 950–1450 次无回调返回、Display 每 5 秒约 1300–2400 次无回调返回；耗时主要归于 run_one_for，不能把包含真实 callback 的全部 run_cpu 都称作空转。探针增加运行时开销，游戏约 29–34 模拟帧／秒并出现 Idle 看门狗，基准明确失败；不得交付诊断版本。同期记录 AXP2101 重建失败，尚未归因或关闭。

生产改动删除两份临时 probe、关闭运行时统计；Lib Utils 005 改为空闲 run_one 等待，保留 work guard、单回调调度及忙时让出窗口，stop 仍先停止 io_context 再 join。真实 Asio＋生产 dispatch block 的 host 回归对旧实现 RED、新实现 GREEN，覆盖空闲不周期返回、post 唤醒、timer、cancel 和 stop 唤醒。证据 `build/mario-dispatch-profile-20261018/idle-{red,green}.log`，最终设备收益待 v36 实测。

用户报告静音后仍能听到声音。底层 ES8311 enable 会驱动 PA GPIO，而 HAL 缓存的 is_pa_on_ 不随外部驱动变化；codec open 仅恢复音量，下一次同值 set_pa_on_off 可被跳过。真实 HAL open／close／控制方法回归在“目标关闭、codec open 主动开启 PA”下 RED。HAL 013 每次 open 强制恢复 retained PA target，恢复失败关闭 codec；覆盖重复打开、未静音、GPIO 失败重试及无 PA 控制设备，GREEN。证据 `build/mario-dispatch-profile-20261018/mute-{red,green}.log`。尚待烧录后的静音听感验证，不能只凭 Quick Settings 图标判定静音。

用户新增“偶发 Unable to open app”与圆屏画面/控件布局需求；需要单独捕获 Launcher 的拒绝原因，并在性能余量确认后设计保留完整 HUD 的画面和触控分区，当前未认定解决。最终候选合入表盘角色配音交接，保留耿鬼语种未核实元数据，不使用另一会话的旧固件覆盖性能修复。

v36 完整主机检查 376 cases（3 skipped）、隔离完整构建与 281 项最终角色配音交接文件核对通过。镜像 `634ea182b`，App 14,573,840 bytes，SHA256 `0d7595e46f0927b5026bd1dba9c36727f19491b5bf077f327ebc03705d617de6`，fingerprint `f7333c8f2907e83592957b7298f91ba79d355479285ed92578c092c4539a367b`。临时 CPU probe 已从生产 patch 清单及源码移除，运行时统计关闭；App-only Flash 摘要通过，资源／ROM／存档分区未改写。设备验收仍待执行。实际 Asio 回归额外强制使用 select reactor（禁用 host kqueue/epoll）通过。

v36 设备启动到达 System started（约 19.5 秒），但原启动验收整体 FAIL：Wi-Fi 无 RX 初始化、连接和 IP，USB snapshot 连续返回 invalid_state，因而不能执行交互或测速。不能把更快的启动 marker 视为收益。无限 run_one 在 host 的单 worker select reactor 测试通过，但未覆盖设备实际 scheduler 组合；不将具体根因未经探针认定为 Asio 的哪一个等待或时钟缺陷。已撤回该生产补丁，保留失败候选和快照日志。下一候选恢复原有有界 run_one_for，只调整现有产品配置：System Core 2→10 ms、Display 1→5 ms，NES 保留 1 ms；降低后台空闲唤醒，同时保留超时后重新推进的机制。对应 host 测试改为验证有界空闲唤醒频率、任务／timer／取消／stop；设备状态、网络、App 打开和帧率必须重新验收。当前静音 On 是用户最近明确指出的状态，后续测试与收尾保持 On，撤销此前恢复 Off 的旧测试收尾假设。
