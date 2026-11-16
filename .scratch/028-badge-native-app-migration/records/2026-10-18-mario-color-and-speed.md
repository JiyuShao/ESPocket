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

## 2026-10-19：恢复基线、可监听唤醒与静音路径

v37 镜像 `d3484f204` 的首次写入已完成，但原刷机脚本的最终验证被过早复位中断，保留原 `flash.json` FAIL。后续独立 `verify-flash` 在同一 App 地址对完整 14,575,408 字节验证 digest matched；证据 `build/mario-bounded-wait-fix-20261018/flash-verify-recovery.log`，不覆盖失败原票据。`boot-verified-recovery/report.json` PASS，观察到 Wi-Fi 连接和 IP；Quick Settings 截图明确显示 Mute On、亮度 20%，Home 恢复正常。

v37 自动基准功能路径通过，但性能门槛 FAIL：稳态约 52.1–52.9 模拟帧／秒，17.4–17.6 绘制及 Panel 完成／秒。8 轮真实 Launcher 打开和退出 Mario 全部通过，没有 `Launch rejected`、App start／stop failed；这不能关闭用户报告的偶发 Unable to open app。单次 stimulus 不允许中间 release 后再次 press，多击复现脚本的 bad_request 是测试协议失败，不作为产品失败；随后两次真实触摸的 Weather→Mario 压力未捕获拒绝，部分观察窗口不足，整次压力 FAIL，保留原记录。

发现 ESP Boost 的虚拟 pipe 从 10000 起分配 fd，而实际 Asio fd_set adapter 拒绝超出 FD_SETSIZE 的描述符；原 select reactor 无法监听该唤醒源。Boost 002 使用 IDF 原生 eventfd，继续保留有界 worker wait。实际 ESP 选择头和生产实现的回归覆盖真实 host select、重建／关闭、已有注册、errno 未设置的耗尽、已有小容量注册耗尽、8 个并发首次构造及多次 interrupt/reset。锁定版 IDF 注册失败可能保留其分配，故缓存一次注册结果，避免失败重试重复泄漏；SDK 首次 OOM 的未检查分配仍为上游限制。本次没有手改 IDF 或 managed_components。

v38 镜像 `c89ef54d8` 编译完成但被审查发现 eventfd 耗尽且 errno=0 时错误未抛出；未烧录。v39 镜像 `2b7fd951d` 修正该问题及单次注册失败缓存，也未烧录。v39 冻结源码的 377 个 host cases（3 skipped）通过，但整个检查因旧增量快照缺少引用文档和许可证目录而 Markdown FAIL，保留 exit=1，不将其记录为完整检查通过。下一冻结同步完整参考文档，重新执行全检查。

进一步检查发现 HAL 013 尚不足以覆盖全局静音：v37 的 Mute On 截图真实有效，但每次退出 Quick Settings 后再启动 Mario，Decoder 新建 CodecPlayer 的 PA 仍被初始化为 On。8 轮启动日志均出现 PA On，没有 PA Off。Quick Settings 持有的 AudioPlayback 控制 Owner 已被释放，而 Decoder 的 DataFlow 另路没有绑定它，因此持久化静音未应用到新物理输出。不能把先前的图标 readback 当作静音声音验收。

Audio 002 在 Decoder 的真实 ServiceBase dependencies 中声明 AudioPlayback，复用现有 Manager 的依赖先启动与 RAII 生命周期；控制 Owner 自身依赖 Storage，先恢复全局静音／音量，再允许 Decoder 输出。它只在实际输出活动期保留依赖，不复制控制状态，不永久启动音频。新增主机回归直接编译生产 Decoder 构造、完整 Manager bind/unbind 与 ServiceBinding：旧版在 Decoder 首输出未持有静音 Owner 时 RED，修复后 GREEN；覆盖控制依赖失败、Decoder 启动失败、重试、其他控制调用者共持有引用和多次开退。HAL 013 继续负责同一 Codec reopen 后恢复 PA 目标。v40 候选将先验证持久 Mute=true→PA Off→Decoder→NES 首输出顺序，再执行静音基准；在该门槛前暂停已知会绕过静音的旧候选 NES 测试。

v40 镜像 `6dafb8c43`、App 14,577,184 bytes、SHA256 `e244989f39f89db7878a021369c64159377203ac8ea03cd0aabbb0611b8afbbd`，fingerprint `757cc34399e46d2512e608bd7ee7658b9adb515943d0564231bd79198c7ba8ed`；完整冻结检查 378 cases（3 skipped）、构建、App-only Flash 最终 digest、启动 RX=10／Wi-Fi／IP 通过。证据 `build/mario-muted-output-fix-20261019/`。首次静音试验在退出存档期间收到 `snapshot: invalid_state`，保留 FAIL；随后恢复 Home 及实际 QS Mute On 读回通过，将退出观察窗从 3 秒延长至 8 秒重试。有效试验 `quiet-first-output-f1b65482-5206-4dc4-9031-39f77468f110/report.json` 完整 PASS：持久 Mute=true 在 Decoder/NES 音频启动之前加载，此后功放事件全部 Off；Start、跳跃、加速、QS、恢复、退出通过。这证明设备控制链顺序，不等同于声学测量或物理操控验收。

v40 正式基准 `benchmark-a0bffaa7-b55b-4f32-8c91-3e5535f03446/report.json` 功能路径通过、性能 FAIL：稳态 49.58–52.53 模拟帧／秒、16.59–17.51 绘制及 Panel 回调完成／秒；音频约 30–35 个 NES 帧分块／秒，32 帧队列持续积压与丢弃，恢复后最长 feed 约一秒。不得据此标记 Mario 可玩、声音节奏正常或性能票关闭。当前 USB 截图实现只监听 LVGL refresh，NES 为独立 Display producer，因此 GUI 截图和布局概念图都不能作为游戏实际像素、OLED 色彩或最终圆屏布局验收；未再次读取运行中的 PSRAM producer buffer。

在 v40 已确认 native eventfd 实际链接后，v41 只比较 idle `run_one_for` 改为 `run_one`，保留每次执行一个 handler 后的一毫秒公平窗口。四项主机回归已通过：真实 Asio idle 阻塞和 post／timer／cancel／stop、worker 公平、ESP 选择头与生产 eventfd 实现的真实 select 唤醒；独立候选正在构建。它不包含本轮并行 System Assistant 和最新 Mario GUI 布局，不代表最终联合固件。若设备启动／网络／交互或性能有回归，将撤回该单变量，不以 host 通过替代设备证据。

v41 镜像 `1864f97c2`、App 14,575,584 bytes、SHA256 `78f179d0a166c28d980b16828d37cba386921d80f697b2161710ba0b76111201`，fingerprint `af995be36fa31d53a44b0ae1a2bc083cdfc638a0b947b6df7d2b4b7dac97e61f`；完整冻结检查 378 cases（3 skipped）、隔离构建、App-only Flash 最终 digest、启动 RX=10／Wi-Fi／IP 与 QS Mute On 真实读回通过。`build/mario-blocking-wake-20261019/benchmark-4d2e2d5d-4ec4-48fa-8bca-64ffc049ed4a/report.json` 功能通过、性能仍 FAIL：52.61–53.53 模拟帧／秒，17.40–17.78 绘制／秒，17.41–17.78 Panel 完成／秒；Native 256×224、自动 frame_skip=2，avg_draw 23–24 ms，max_emulate 21–26 ms、max_convert 13–17 ms。音频提升至约 45–47 个源帧块／秒，但 depth=31–32 和累计 drop 仍增长，不能认定节奏／听感已修。

v41 新增退出时延观测，不把前述延长观察窗视为产品修复。正常退出首个 Home 快照约 616–734 ms，两次稳定 Home 约 948–1055 ms；一轮重开／退出成功后，快速 footer 导航因实际页尚未完成变更而误进 Calculator，原整轮 FAIL 和无拒绝日志保留。修正为实际页脚像素核对后，`exit-reopen-71b8e45d-17eb-4fe7-a79d-c6de76e4eb1b/report.json` 的启动取消→Home→验证 Launcher 页→重开共三轮 PASS：取消请求到首 Home 43–80 ms，两次稳定 373–426 ms；正常重开后退出首 Home 595–731 ms，两次稳定 921–1076 ms。未看到 Launch rejected 或 App start／stop failed；页脚核对自身有耗时，不能声称覆盖零等待双击或关闭用户偶发 Unable to open app。

根据真实 PCM 链路，NES 每个约 532-byte 源帧块在 `write_borrowed` 后等待 Decoder 完成真实 HAL feed 再释放。v42 只对已在队列中的最多四帧合包，不等待凑满，不改采样率、硬件时钟、自动跳帧或画面大小。独立 feed buffer 保留到 release；原 `audio_chunks` 继续表示源帧数，另记录实际 `audio_bytes` 与 `audio_writes`，队列满丢弃也按源帧计数；同时不再将 Written 误记为失败。实际 Runtime feed 函数主机回归已 RED/GREEN，覆盖 partial、四帧上限、环形跨尾、PCM 字节顺序、迟到 release、借用期间继续入队及失败清理；第一次替身未区分第几次 write 的等待失败保留，修正替身后通过。v42 构建／全检查与设备性能仍待完成。


## 2026-10-19：回调真实退役与联合候选准备

本节后续候选路径中的 `20261020` 沿用历史标识，不能用作实际测试日期；当前操作时间以日志 UTC／Asia/Shanghai 为准。

v42 镜像 `812ac43cf`、App 14,575,840 bytes、SHA256 `1d34f9c822aa0a5b7df1c1134ef83af9d5baa75bdaba93509987cdbf08cdf252`、fingerprint `51c086120739c01f99265e097931b9834e599eb739f530df362470200c894174` 已构建且冻结检查通过（237 个跨模块测试，另含各组件测试；不能仅把该末尾数当完整总数），未烧录。复核发现 007 独立缓冲仍受原 stop 清理竞态影响：TaskScheduler cancel/wait 的 handle 已完成不代表真实 callback 已退出，旧 stop 可释放 Decoder/HAL 尚在借用的 PCM。此前“失败清理”回归不覆盖该并发路径，不能据此宣称生命周期安全。

008 在实际 flush/stop 周围串行等待真实 PCM release。009 进一步以私有 epoch claim 覆盖完整 scheduled frame/audio callback，包括 deadline/perf 更新；每实例控制事务在 stop/load/pause 时退役并等待活跃 callback，禁止旧 callback 在新运行中推进模拟或发布 Error。同步 callback 内的公开生命周期请求明确拒绝，由外部 Owner 重新调度；不修改 Scheduler 的全局取消语义。Runtime 全帧锁保护原始 vidbuf／palette/maps 到转换完成，Display 借用超时后只诊断并继续等真实 release，绝不因超时释放硬件仍借用的帧。HAL 永不返还时 stop 仍待完成，这不是已退出。

`build/mario-audio-batch-20261019/nes-lifecycle-host-final.log` 共 19 tests PASS；包括真实 Runtime PCM ASan、完整生产 frame task／调度 lambda／控制事务的 ASan 竞态、原版 buffer conversion 与晚到 Panel release 两条 heap-use-after-free RED、patched GREEN，以及输出字节序／CPU／调度原有回归。独立 reviewer 以模块形式执行新增 callback/video 3 tests PASS。设备仍为 v41；联合 AI／音频 reservation／Card／最新布局候选尚待编译与设备验收，当前性能 FAIL 维持，未关闭颜色、声音或可玩性问题。


首个完整 root 冻结 stage（v43）暴露构建工具对相同 version/hash 的重复 supplemental dependency 也拒绝，已改为仅允许完全相同身份幂等合并，冲突仍拒绝。v44 首次配置失败保留：root ignored sdkconfig 关闭 HAL system/display/WiFi 等必要能力；改用已验证 v42 candidate 配置的明确输入，不修改 root 配置。v45 reconfigure 成功，但严格 Registry gate 拒绝 root lock 原本未包含的 `esp_codec_dev`。已将既有 v42 使用的精确 `1.5.11`／`df70f10af8d7b922add7b9d07372c9c97ab356e58d72b7a892050227c2d44348` 加入受维护 supplemental lock，未允许自动升级或绕过核验。以上失败均在烧录前发生，设备仍保留 v41。长流文件系统只读备份发生串口失流，尚未产生可用当前备份前不写资源分区，也不以旧备份覆盖用户数据。

v46 新冻结通过配置及精确 registry gate；真实 Xtensa 编译因 `CardStoreState::Request` 未显式初始化 `result` 触发 `-Werror=missing-field-initializers`，未烧录。最小修复保持原 Running／空错误默认值，真实 Card storage host 回归通过。v47 fingerprint `6eb6617423bdab1980d62157ec9f90c8536321a3c96d4c69b39c14bfa4fce8fa` 包含该修复；继续编译后暴露三个此前受组件依赖阻挡的 AI TU：`assistant_acceptance.cpp` 的 misleading indentation、`assistant_runtime.cpp` 和 `system_assistant_capabilities.cpp` 的省略 aggregate 成员初始化。完整 `ninja -k0` 汇总仍为这三个目标、41 条严格警告错误，证据 `build/assistant-mario-unified-v47-20261020/compile-failures.json`；保留原冻结输入，不关闭 Werror，亦未烧录。host 全检查通过不替代真实目标编译。

当前资源分区备份已完成：官方 stub 显式 32 MiB、单窗口、每次 4 KiB、每次 stock MD5 验证，共 4,512 次读取、18,481,152 bytes，SHA256 `686b3f1e58a980e51dc3ba692231394d7fd021590e4b1f2cdc289b78a47b309d`。另核对跨 16 MiB 地址不别名并成功挂载 LittleFS，完整 inventory 为 241 个文件，才标记可部署。此前 ROM 原生读取虽然传输 MD5 一致，却发生 24-bit 地址回绕、LittleFS 损坏，原备份与独立 sidecar 均标 FAIL／不可部署；不得误用。v47 同源 staging 工具更新 Chat 0.1.7 的 32 成员与 Calculator 的 10 成员，保存无关文件、ROM、存档及私有数据，仅失效两 App 的旧验证记录；新资源镜像 SHA256 `58534572719d96c50ebeaea85e1ccb8accddfc50b6fe08aee731f8b539662f6f`，尚未写入设备。设备仍为 v41，联合 AI、BLE、Mario 与最终普通候选验收继续待执行。


v48 fingerprint `73a205eb6032d66c2ba4f0716b60313e2f6b8cd18661905e3202e456f1e1d6c7` 已包含最小 AI 初始化修复及完整法律材料；三个失败 TU 保持原 Xtensa Werror 定向编译通过，全 ninja 完成链接，但 App 大小检查 FAIL：二进制 `0xe30d60`（14,880,096 bytes），factory 上限 `0xe00000`（14,680,064 bytes），超出 200,032 bytes。保留原 ELF／map／bin 与 build.log，未创建可部署 PASS 候选、未烧录。设备仍为 v41，不更改分区或覆盖用户数据。该阶段全仓检查 400 cases／3 skipped 通过，不替代尺寸门禁。

实际 linked map 显示 Orbit 四张 NASA 纹理占 1,048,576 bytes；对锁定原 RGB565 字节无损 zlib 压缩为 412,545 bytes，理论减少 636,031 bytes。选择 App 私有无损压缩，不改全局 O2／O3、画面尺寸、贴图或配音内容。生成器直接读取并核对既有锁定上游原件，删除 App 内重复 raw 副本；记录四图源、原始像素及压缩摘要。Renderer 本来就有选中贴图的 256 KiB PSRAM 数组，初始化时直接解压至该数组；ROM tinfl 状态临时分配于 PSRAM 堆，避免超过 6 KiB worker 栈，成功或失败均释放。仅接受完整有效 zlib 流、精确消费输入及输出 262,144 bytes；损坏或 OOM 沿原初始化失败路径清理，不显示半成品。

Orbit 独立 review 无阻断发现；`build/assistant-mario-unified-v48-20261020/orbit-host-final.log` 共 10 tests PASS（19.676s），包含既有锁定原图逐像素渲染对照、真实 Worker 第四处分配失败清理、新增 ASan／UBSan 的生产 ESP 分支调用参数／状态／长度／损坏／OOM／释放回归，以及四图确定性生成与锁定源漂移拒绝。host 的 ROM 低层边界明确以 zlib 替身提供，不证明 ESP32-S3 ROM 实现；下一候选四图实际打开和首帧仍须设备验收，实际节省也以真实 link 后尺寸为准。当前记录时间 UTC 2026-10-18 18:xx（本地 2026-10-19 02:xx）。

## 2026-10-19：联合 v49 尺寸通过与真实静音阻断

v49 fingerprint `6ab88c31d14c396247f17bb8b1c2f0cceaa16ef41afd67be6b19ad368d1288e0`、镜像 `278c8b62e`、App 14,244,256 bytes、SHA256 `7f7a745aa56654e8d73b0a5a16497e59dfbdd05ba162462e552fb52eab1146d7`，factory 余 435,808 bytes。Orbit 无损压缩实际减少 635,840 bytes；全部真实 Xtensa TU、配置／registry／资源／输入核对、archive 和 identify 通过。root 对应全仓检查 402 cases／3 既有 skipped 通过。App 与保留 241 个原文件的同源 LittleFS 已由官方 stub 显式 32 MiB 写入，各分区最终摘要均通过；未改写 NVS、models、bootloader 或分区表。fresh boot 观察到 RX=10、Wi-Fi 连接及 IP、正确镜像身份和启动标记；启动初期一次触摸 `ESP_ERR_INVALID_RESPONSE` 仍记入报告，不据合成输入认定物理触摸正常。

真实静音联合验收 `build/assistant-mario-unified-v49-20261020/all-apps-adf88966-7d2a-4d6c-8532-d8feb181caaa/report.json` FAIL，未进入 App 回归或 Mario 测速。初始截图明确为 Mute On／20%。固定 Owner suite step 0–10 通过，step 11 在结果提示关闭与 confirmation 重试冷却间隙误报 `confirmation_unavailable`；恢复 step 27 后 step 28 同类失败。原 FAIL 与后续只读恢复日志完整保留，不能把失败后的 Home 当 Owner 已排空或亮度 20% 的证明。另全程 PA 日志出现 On：AudioPlayback 每次 RAII 绑定的新 codec 在持久化 Mute=true 加载前先构造 PA On、open 又恢复 On，约 180–717 ms 后才 Off，均在 Service ready／任何 PCM 之前。未观察到播放 PCM 不证明不存在物理瞬变或爆音。

最小真实 codec constructor／setup host 回归先 RED（0.780s），直接捕获持久化装载前的 PA enable；HAL 014 将初始 PA 改为关闭。Audio 004 在真实 AudioPlayback on_start 的自动加载条件之外再次显式应用最终持久化或默认控制；Storage 不可用、缺 key、key／namespace 提前返回、自动加载关闭仍保持正常未静音播放，最终应用失败则关闭并释放两个 HAL handles。真实 Service startup／load／apply／stop 回归先 RED（1.099s）后 GREEN；连同既有 codec reopen 与 Decoder 依赖生命周期共 4 tests PASS（3.523s），独立 review 与新完整候选／设备复验待完成。未通过静音全套、16 App 回归、Orbit 四图实际 ROM 或 Mario 固定 50／18／18 性能门槛前，禁止最终普通候选部署及合并 main。Chat 可能自动启动全局麦克风／云 Session，保留 Launcher 索引但整个静音回归明确跳过，不能声称 17 App 全部静音通过。


## 2026-10-19：v50 静音顺序通过，输入阻塞仍失败

v50 fingerprint `1c8bd26aa0bd14ba631343c17c3996d81ef4fda383778f65278b6fcaa144cdb4`、镜像 `3482ee806`、App 14,244,640 bytes、SHA256 `d1bec5a67dedb30d68e83451c37e06f6b4d8fd4f2e9037cddbb19d4f7c653345`，factory 余 435,424 bytes。包含 HAL 014／Audio 004 与 confirmation 重试冷却修复；真实 Xtensa 编译、所有配置／registry／输入／尺寸／archive 核对通过。完整 root 检查 404 cases／3 既有 skipped 通过。136 个生成资源成员逐字节摘要与 v49 相同，故仅烧录 App；官方 esptool 最终 MD5 通过，未重写 LittleFS／NVS／models／bootloader／partition。fresh MCU reset 后 RX=10、Wi-Fi／IP 与镜像身份通过；启动初期仍有一次触摸 `ESP_ERR_INVALID_RESPONSE`，并非物理断电或实体触摸验收。

`build/assistant-mario-unified-v50-20261020/all-apps-3d01be55-0168-44f3-bf27-53bdc9748959/report.json` 整轮 FAIL。固定 Owner suite step 0–23 通过；request 17 的 Cards confirmation 附近，102837 ms 的 Test synthetic tick 和 104665 ms 的 System synthetic tick 分别 timeout，USB snapshot 返回 invalid_state，客户端立即保留失败。后续只读 `after-fixture-failure-tail.log` 观察到 step 24 cards.set 最终通过，108704 ms 打开 request 18，112295 ms 再次 tick timeout，之后 step 25 display.sleep 通过。未看到完整 terminal，不能把 Home／熄屏当 Owner 已排空；未并发写设置强行恢复。16 App、Orbit 四图实际 ROM 及 Mario 性能尚未开始，不能准备最终 fixture-off 候选。

从初始 Quick Settings 静音确认后至失败尾窗，本轮捕获 10 次 PA 事件全部为 Off，零 On，证明该真实路径先保持关闭再应用持久化 Mute 的顺序改善；未测 codec 内部 GPIO 瞬变或声学，不能认定电气绝无爆音。亮度日志 36／40 分别对应用户 20%／25% 经现有 MIN20/MAX100 映射后的 HAL 值；初始截图为用户 20%，不能把 HAL 原始 36 误认作 UI 百分比泄露。

下一轮只增加有限 fixture-only GUI 等待／持锁／touch 阶段探针，并独立修复 Core start 与 USB worker tick 对 TouchInputSequence 的真实并发访问；不提高输入 deadline、不跳过 Cards，也不以原 suite 最终推进替代整轮成功。诊断探针须在最终候选前移除，静音全套与既定 Mario 50／18／18 门槛继续保留。


## 2026-10-19：v51 输入竞争修复及 GUI 长等待诊断

v51-On fingerprint `4e6dd771095d63ec2fe025b11d55f674e6820af71cb0b2d7fba61463322a71c7`、镜像 `2dc451b71`、App 14,253,392 bytes、SHA256 `26297f83d26550d7ff1622153ca4a06aa4086f497547904c4593bf1bbb977598`，factory 余 426,672 bytes。包含 Core admission／USB worker 对 TouchInputSequence 的真实并发修复及有限 fixture-only GUI／input 探针；原 admission deadline 未改变。完整 Xtensa、配置／registry／输入／尺寸／archive 门禁通过；136 生成资源成员仍与 v50 逐字节一致，仅 App 写入且官方最终 MD5 通过。fresh MCU reset 后镜像、RX=10、Wi-Fi／IP 通过，启动仍记录一次触摸读取错误。全仓检查首次失败仅为两个旧 host harness 缺少新 epoch 字段；最小同步替身后两项定向 PASS、独立 diff review 确认未改断言，生产冻结输入与 bin 未改变。原完整检查 FAIL 与测试差异 receipt 保留；第二次完整检查 406 cases／3 既有 skipped 通过，完整日志 SHA256 `8074fad22f1ff0cf856bcad3443db217e6ff67ee3d99994fdf53a308fef0c627`，不改变本轮设备 FAIL。

真实固定静音验收 `build/assistant-mario-unified-v51-on-20261020/all-apps-55b54ddd-5527-4cf0-b004-c21cf3f0f5f4/report.json` 仍 FAIL，16 App／Orbit／Mario 尚未开始。step 0–23 通过；94123 ms 明确选择 Tiger，96485 ms request 17 打开，98307／100143 ms 两次 Test synthetic tick timeout。103997 ms 的 step 24 cards.set 最终通过不覆盖原失败。15 秒 failure tail 完全被动采集，明确 terminal 未观察到时不发 Home、release 或设置写操作，避免与正在恢复的 Owner 并发。单独后续只读日志继续保留，不计作新验收。

有效慢边界：111633 ms 的 set_display_on 等待 LVGL 锁 1,590,338 μs、持锁 117 μs；113442 ms 的 message_dialog_acceptance_target 等待 1,767,963 μs、持锁 128 μs。这证明确认路径存在秒级 GUI 锁等待，不能只以 tick 竞争修复宣称根因消除。早期一个 prepare 耗时 361,507 μs；两个 timeout 之前未观察到对应慢 sink／prepare 日志，不能未经证据归因到它们。后续以同一实际静音 suite 验证渲染修复，不放宽时限、不跳 Cards、不降低 Mario 50／18／18 门槛。最终候选前移除全部临时探针。


## 2026-10-19：v52 缓存对照改善与剩余 timeout

v52-On fingerprint `16a1e10348941410730e94764dafb7d03cd3be6711827e3da188fbb0640862c2`、镜像 `9c0bf8c52`、App 14,253,664 bytes、SHA256 `a5f31c197567c1218e0501ce819ded104366dc4e1741490c2dfc5c7249f47f4d`，factory 余 426,400 bytes。正式 compact image cache／真实 decoder 生命周期补丁与 21 路径 READY 清单核对通过，独立 stage 审查验证 2,506 root／source 输入、19,686 mtime 同字节双边身份、111 patch hash、完整 production upstream inventory、80 实际 managed 组件及 265 法律文件；资源、依赖和许可证身份与 v51 无变化。完整 Xtensa、构建门禁、136 资源逐字节对照及归档通过；全仓检查 407 cases／3 既有 skipped 通过，日志 SHA256 `223535cad0400a5861925ef65d80c563b9c754a931fef320060aa353981653fe`。仅 App 烧录、stock 最终 MD5、fresh MCU reset 的镜像／RX=10／Wi-Fi／IP 通过；启动仍有一次触摸读取错误。

原相同静音 suite `build/assistant-mario-unified-v52-on-20261020/all-apps-26bff575-59c3-4918-b181-7d68b2fe1e42/report.json` 仍 FAIL，未提高 deadline。95286 ms 选择 Tiger 后，request 17 的 acceptance_target 锁等待为 411,643／134,761 μs；Card step 24 于 98214 ms 通过，display sleep／wake 及亮度／音量恢复也推进，较 v51 的 1.6–1.77 秒等待有实际改善。request 23 于 109239 ms 打开，110253 ms 仍出现一次 Test synthetic tick timeout；111333 ms 表盘恢复成功，114409 ms 有限 suite 的 terminal PASS 位于被动失败尾窗内，不能覆盖原超时或将整轮改为通过。捕获 14 次 PA 事件均 Off、零 On，resource／launch classifier 均为空，不替代整轮成功。

未开始同 boot 独立 16 App／Orbit／Mario 诊断：只读协议缺少 Assistant End／history worker 的排空事实。finite terminal 只是同步 dispatch end，真正 pause／Agent Stop／history save 在 worker 后续执行；现有 Shell snapshot 不包含其队列或执行状态。Card 的 Succeeded 可证明该持久化工作完成、Watch Face 的 Succeeded 可证明本次选中状态，均不能代替 Assistant worker 排空。日志在 terminal 后 114695 ms 仍有 AgentManager GetGeneralState wait timeout；未以 Home、等待时长或无后续日志猜测完成，不发送并发清理写。GUI 剩余 timeout 与 End／history 可观测性继续独立修复，最终 ordinary 候选和 main 仍禁止。

## 2026-10-19：v52 独立静音诊断与 Settings 暂停投影

原联合 suite 的 FAIL 保留，未把被动尾窗 terminal PASS 当完整成功。经调度方明确授权，重新 MCU reset 后开展独立 App／游戏诊断，主动跳过 Chat 和 Assistant，不能替代同 boot 的 Owner suite→真实 End／history 排空→所有 App 统一验收。

第一轮独立 App 诊断 `build/assistant-mario-unified-v52-on-20261020/fresh-boot-app-diagnostic-a4e773cb-7b16-48c4-8603-b8d1c48b2cf0/report.json`：Native Hello、Runtime Hello 打开／QS／恢复／Home 通过；Settings 打开及连续 root 快照通过，但 133802 ms 下拉 QS 后，134321 ms 报 `Settings Page adapter unavailable: not_started`，快照持续 `invalid_state`。追加 10 秒被动尾窗和两次只读采样仍失败，hello 身份有效，不能视为短暂页面切换。6 次 PA 事件全部 Off，未观察资源或 launch 拒绝。

实际 Core 在 pause 期间保留 Running Instance／AppContext／GUI 文档；Settings App 原 `on_pause` 只停刷新 timer，adapter 却将 `context_` 置空，错误撤销了可读投影。最小修复已独立 review 后正式落到 Settings adapter 头／实现与真实生产 host harness：pause 继续从 live Screen Flow 读取事实，未知／缺失 flow 仍报错；独立 `paused_` 只撤销执行权限，暂停期间禁止 open_page／request_back／edge，resume 成功才恢复，失败保持撤销，stop／uninstall／失败 start 清除旧 context。没有复制页面栈、硬编码 Root 或修改 Core。真实旧源码在暂停投影断言 RED；候选和正式主树均 ASan／UBSan GREEN，正式主树 3 tests／1 既有 skip，1.278s。`build/settings-paused-projection-20261019/landed-receipt.json` 保存准确主树三路径 SHA 和 root-host.log SHA `d470927700229fba043d2bb0cdfc00553b6b710bad3c915e8bb8b033429bae83`；原 tmp READY／RED 证据未改。设备 v52 不含此修复，真机仍待下一候选。

第二轮独立诊断 `build/assistant-mario-unified-v52-on-20261020/fresh-boot-games-diagnostic-4a17bf24-9007-4f4d-b671-6b8adbb0c3ae/report.json` 优先运行 Mario、Orbit；Settings 明确跳过已知原 FAIL，Chat 为静音跳过。Mario 打开／实际 Start 按钮／合成 Jump 和 Run／QS／恢复／Home／重开／再 Start／QS／恢复／Home 功能通过；稳态 emulated/s 为 49.35、52.12、54.40、49.60，producer draw/s 与实际 HAL completion/s 均为 16.38、17.37、18.20、16.40，未达到原固定 50／18／18 门槛，性能仍 FAIL。没有降低门槛或改帧跳策略。截图不含独立 NES pixels，不能据此宣称游戏颜色、最终布局、实际手感或声学已验。

本轮稳态 whole draw step 平均 22–26 ms、所有 frame step 平均 11–13 ms，max emulate 26–34 ms、max convert 14–16 ms、max present 4–9 ms。稳态 backpressure 为 0、present_error 为 0，累计 present_drop 保持 5，producer 与实际完成增量一致；证据不支持把持续慢速简单归咎于 Panel 队列丢帧。`avg_draw` 已包含模拟／转色／提交，三个 max 不能相加，也没有各阶段平均或 CPU 分配数据，不能给出精确系统／App 耗时占比。fixture-only 阶段均值和 outside-step wall 探针仅在 tmp 准备、交独立 review，尚未落源；wall gap 包含有意 pacing／抢占，不能叫作系统 CPU 开销。

Orbit Moon／Earth／Sun／Jupiter 四次真实 ROM 解压首帧均实际截图、逐张查看为完整正确球体纹理，内部非黑像素分别 32400／32350／32400／32400，四次 Edge Back、QS／恢复／Home 通过。这补齐实际 ESP32-S3 ROM 解压的先前待验边界。随后 Native Hello、Runtime Hello 通过，Store 在首次打开后的快照 `invalid_state` 导致原 attempt FAIL，后续 App 尚未运行。本轮 12 次 PA 事件全 Off，resource／launch classifier 均为空；finally 成功静音 On／用户亮度 20%／Home，final 快照无 foreground App。此独立诊断的局部通过不能覆盖原联合 FAIL、Settings 原 FAIL 或 Mario 性能 FAIL。

Store 与 Settings 不是同一已确认缺陷：338396 ms 打开 Store；339079 ms cached-index Owner callback 开始；340672–341201 ms 连续加载九份 metadata cache，第一个 snapshot 返回 `invalid_state`；随后快照均为真实 `store.root`，清理成功。源码中 Store 的 `on_start` 已快速返回，Owner completion 的 cached-index parse 却逐项同步读取 metadata；System 的 USB snapshot reader 固定 2 秒等待 Owner，协议将所有 reader 错误折叠为 `invalid_state`。时间与同步阻塞符合 Owner timeout 假设，但当前日志未保留具体 reader 错误，不能冒充已测得精确根因。证据交独立 reviewer，未缓存 Root、吞掉 invalid_state、延长 deadline 或调整生产启动契约。

同一 v52 boot、上一失败 attempt 已恢复 Home 且未打开 Chat／Assistant 后，单独执行剩余 10 App 的明确限定诊断：`build/assistant-mario-unified-v52-on-20261020/remaining-apps-diagnostic-6f46cf3b-58e6-4b75-bec6-7b90d0400d11/report.json` 为 `PASS_SCOPED`。BLE Remote、Brick Breaker、Bubble Wrap、Calculator、Gravity Maze、Music（未主动播放）、NES 菜单、Pinball、Water、Weather 均打开／QS／恢复／Home 与 GUI 截图通过。Weather 为已允许的 developer package，投影明确 `navigationAvailable=false`，没有伪造其页面 ID。38 次 PA 事件全部 Off、资源与 launch classifier 为空；cleanup 截图已查看为 Mute On／20%，最终 seq 1110 为 watch_face、无 foreground App、inputBusy=false。脚本保留原 Launcher 索引、原 deadline、原失败链接；10 App 的局部成功不改变 Settings／Store／Mario 性能和原统一 suite 的 FAIL。设备串口已释放，无需重复 v52 本轮通过项。

阶段探针后经独立 Agent review 正式落为 NES patch 010、manifest 和 maintained host test。独立真实 001–009 prepare 再 apply 010 的三源身份精确一致；聚合／window reset 和 fixture Off host 回归均 ASan／UBSan 通过，正式主树 2 tests，1.127s；独立对实际三源预处理确认 undefined／Off 时新增类型、字段、采样和日志全部消失。`build/nes-phase-probe-20261019/landed-receipt.json` 记录三路径摘要；未改 scheduler、frame skip、任何 deadline／性能门槛、音频模式或布局。仅 fixture On 按既有 5 秒 perf 窗口增加一条有界均值日志，有观测开销；不能把 On／Off 帧率差直接当优化收益。完整 Xtensa TU 和真机阶段数据仍待下一统一候选。

## 2026-10-19：v53 真机收尾与 Settings 定向复测

v53-On 候选镜像身份为 `5f953cff3`，App SHA256 `71fb8935d16a8ca70cda30861ac7a04a1b2c8af637cfba0865fc7d9d0c401e7f`，大小 14,257,728 bytes，factory 余 422,336 bytes。完整检查最终 416 tests／3 既有 skipped 通过；独立 identity、依赖／许可证、136 个资源成员和 App-only flash 均通过。仅写 factory 分区，设备文件系统、NVS、models、ROM 和存档未覆盖。fresh MCU boot 观察到镜像身份、RX=10、Wi-Fi 和 IP；一次初始触摸读取错误仍保留在启动证据中。

统一静音验收 `build/assistant-mario-unified-v53-on-20261020/all-apps-ca27ea2b-819c-4833-913d-6e59c07f2258/report.json` 保留为 `FAIL`，不能被后续局部报告替代。首轮 Owner step 0–14 通过；step 15 的 `time.zone.set` 写入后读回 `SNTP:GetTimezone` 超时，step 30 的 `audio.mute.set` 写入后读回 `AudioPlayback:GetVolume` 超时，随后真实 `LOCAL_END_DRAINED` 已观察。两次写操作均已有成功回执，失败发生在读回，不能将缺少的 step 31 当作通过。失败轮的 Owner 栈最低余量为 256 bytes。PA 事件全为 Off，资源与 launch classifier 为空。

失败轮排空后单独清理报告 `failed-attempt-cleanup/report.json` 为 `PASS_CLEANUP_ONLY`：实际投影确认 Mute On、亮度 20%，最终 watch face、foreground 为空、inputBusy=false。此清理不改变原统一 FAIL。

独立 Mario／Store／Settings 诊断 `fresh-boot-mario-store-settings-c60dc978-67d1-4d25-8861-4ce1d3286320/report.json` 同样不替代统一验收。Mario 打开、Start、合成 Jump／Run、QS 恢复、Home、重开和再次恢复均通过，但固定门槛仍 FAIL：emulated/s `50.7867, 50.6784, 51.5176, 49.1607`，producer draws/s 与实际 HAL completion/s `16.9289, 16.7598, 17.1725, 16.3869`。Store 首次打开和 root 快照通过，QS／resume 操作通过，但 resume 后 snapshot reader 返回 `invalid_state`；九份 metadata 已在 App stop 前完成读取，不能把该报告直接归因于后台 metadata。该报告最终清理为 Mute On／20%／Home，PA 全为 Off。

旧 Settings 定向报告 `same-boot-settings-only-a23f4804-6179-453b-b0b9-2e1c19964a83/report.json` 使用 y=312，实际进入 `settings.sound`，保留为准确 FAIL。主调度随后要求把测试 profile 的 Display 行坐标修正为 y=357；修正后的脚本 hash 为 `f4bc1af0b6b53fe7c4296431c226eacaf353ac875a06ed1ac68a125440fc15f4`，仅属测试脚本，未修改生产代码。fresh MCU reset 后执行的 post-fix 报告 `same-boot-settings-only-9a801fc4-2ac3-4317-9f48-24e51b329923/report.json` 为 `PASS_SCOPED_SETTINGS_ONLY`：Settings root 打开／恢复通过，Display 深页投影为 `settings.display` 且 `canBack=true`，深页下拉 Quick Settings 后恢复同一深页，通过 Edge Back 返回 root；最终 Mute On／20%／Home，seq 134，foreground 为空、inputBusy=false。旧 y=312 FAIL、统一 FAIL、Store／Mario FAIL 均继续保留。

post-fix Settings 结果只证明当前测试坐标下的合成输入流程和暂停投影，不证明物理触摸、视觉最终效果或整机所有 App 已通过。NES outside-step phase 仍是 wall-clock 证据：新 Mario 稳态 frame-step mean 13.38–14.27 ms，outside-step mean 6.01–6.14 ms，emulate mean 9.89–10.62 ms，convert mean 7.30–7.93 ms/draw，present mean 1.78–2.12 ms/draw；audio flush wall mean 9.67–12.08 ms，active flush 14.97–16.77 ms。outside-step 包含 2 ms periodic pacing、TaskScheduler 每次 dispatch 的 1 ms fairness sleep、调度抢占及音频／系统竞争，不能称为系统 CPU 占比，也不能把异步音频 wall time 与视频阶段相加。

## 2026-10-19：Mario 性能 seam 离线审计

基于 v53 真机 phase 日志和冻结候选源码，当前没有一个已经被离线证据证明安全、且不改变调度／跳帧／音频／性能门槛的生产优化，因此不创建新的性能补丁。

可观测数据把问题边界缩小到两处。`nes_emulate` 在 [nofrendo/nes/nes.c] 中逐 262 条 scanline 执行 CPU、PPU 和 APU；Mario iNES 头为 NTSC 默认（40,976 bytes、mapper 0、PRG 32 KiB、CHR 8 KiB），生产配置为 240 MHz、CPU interpreter 已放 IRAM。新鲜启动的稳态窗口中 `emulate_mean_ms` 为 9.89–10.62，说明模拟本体接近 10 ms，当前没有 host 或日志证据支持安全地删减模拟工作。

Native 256×224 输出走 `Runtime::convert_frame_to` 的直接 palette lookup 路径，每帧约 57,344 个 RGB565 像素；phase 的 `convert_mean_ms_per_draw` 为 7.30–7.93，`present_mean_ms_per_draw` 为 1.78–2.12。这里存在可测的候选 seam：在保持字节序、stride、padding 和 source buffer 生命周期契约的前提下，对 native RGB565 写入做目标 Xtensa 的批量 store／编译器输出对照。但现有 host 只验证字节序与越界保护，没有目标 CPU 基准或 IRAM／cache 证据，不能把这种改写直接当作收益；应先增加 host 输出等价测试，再做独立 Xtensa benchmark 和真机 phase A/B。

`outside_step_mean_us` 为 6.01–6.14 ms，不能归为系统 CPU。`start_frame_task_locked` 使用 2 ms periodic interval，TaskScheduler 每次 worker dispatch 后还 sleep 1 ms；音频任务每 4 ms 调度，`flush_audio_queue` 在 `write_borrowed` 后同步等待 HAL release。v53 配置让两个 NES worker 都是 core 1、priority 7、poll interval 1 ms；这解释了“同一核心上的竞争”是可验证假设，却属于调度／音频执行环境，暂不改动。phase 的 active audio flush wall mean 为 14.97–16.77 ms，不能与视频阶段相加为 CPU 占比。

因此当前最小、可证的下一步是 fixture-only 分段探针：分别记录 periodic callback 到 `nes_emulate` 起点、`nes_emulate` 结束到 conversion、conversion、present submit、audio HAL wait 和下一次 timer enqueue 的时间，并保持生产路径与既有门槛完全不变。只有该探针确认 conversion 是主要可控项，才评估 native RGB565 批量写入；若 gap 主要来自 core 1 竞争，则另开受控配置 A/B，不能在没有 Wi-Fi／显示回归证据时调整 worker core。Mario 当前 50/18/18 门槛继续 FAIL，不能通过放宽门槛或增加 skip 掩盖。

## 2026-10-19：Assistant getter fixture-only phase probe

在源码树外准备了 fixture-only service phase probe：`/private/tmp/espocket-service-phase-v54/`。它通过 ASan、UBSan 与 `-Werror`；trace record 为 20 bytes，使用有界 1024-entry pool，不做每请求分配，显式统计 drops 与 allocator failure。O2/no-inline 观察到 begin／request／finish 边界各 48 bytes，host fixture call 为 96 bytes。

探针保持生产 schema 差异：inline `SetTimezone` 为 Submit → WaitBegin → Start → StateLock → RegistryDone → Handler → WaitEnd；scheduler-backed `GetTimezone` 为 Submit → WaitBegin → Queued → WaitEnd → Start → StateLock → RegistryDone → Handler，并保留 500 ms timeout 后迟到 callback。Run/token fencing 会在 close 后拒绝新 admission、在下一次 BEGIN 后丢弃旧 token，并等待 active callbacks drained 后才开始下一 run。证据 SHA256 为 `d94bd702f4bfb0a9ad218fc11118915677cf056cb16271069a32ec5f73c783d8`，README SHA256 为 `8a098bd4234f5d0d462053cabb3e29a13ed1df8d0988a8803af26b5463d6fd39`，最新 header SHA256 为 `d34e9b758a1691ed39e6241fa89e1a4461edd0d4d380f01e1a1b7f4cc938f307`。

`actual/` 中的 ServiceBase hooks 仍是 draft，因为本机 host 构建缺少 `libboost_system`；它们未进入主树、未刷机，也不能被当作生产诊断。下一步需要真实 ServiceBase 构建与 reviewer pass，保持现有 500 ms timeout 和调度契约不变。

随后在临时副本中用 header-only `Boost::system` interface 仅验证编译边界；官方未改 CMake 仍因缺失 `libboost_system` 失败。将诊断宏传给真实 ServiceBase 后，draft hook 首先暴露了 `acceptance::` 缺少 `espocket::` 限定名；临时修正命名后能编译，但 phase host 的 `active_requests` 在停止后仍为 2，说明 draft 尚未在 worker completion 与同步返回路径调用 `finish_request`，无法满足 drain／下一代 admission 契约。该结果确认 hooks 不能落地，patch SHA 仍为 `22f0f322a183018c4ead2cc07ee9538e5a0289e48acb0202ad797a1c0878b291`；当前 README SHA 为 `cb2ff8ea15afcc3547f93df8a8a13d9f85b8265b9ac866fb1f36004d8793784e`，fixture evidence SHA 保持 `d94bd702f4bfb0a9ad218fc11118915677cf056cb16271069a32ec5f73c783d8`。未修改生产源码、未刷机。

`finish_request` 生命周期 review 已单独保存于 `/private/tmp/espocket-service-phase-v54/finish_request_review.md`（SHA256 `efc559b6a63ae3613d51ebcf66bde7d14026b196f4cbfd37f3c44930b84b0798`）。结论是：scheduler worker 必须在 handler 返回后释放 active；timeout caller 不能提前释放；inline fast path、submit／allocation／slot 失败等不会产生 callback 的路径必须同步释放；同一 token 需要 CAS 饱和递减避免双 finish。验证顺序应覆盖 inline 成功、scheduled getter 超时后迟到 callback、close+BEGIN 在 callback 前拒绝、drain 后才允许下一代，以及各类早退。该 review 仍未改变生产 ServiceBase，也未将观测 patch 直接应用。
