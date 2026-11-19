# 内存与存储资源契约

本契约约束 System、Shell、Native/Runtime App、Service 与构建／设备验收工具。新功能必须在同一产品配置下保留既有能力的资源需求。能编译、能显示或能返回 Home，均不能单独证明资源验收通过。模块所有权见[设备能力映射](../design/architecture/06-device-capabilities.md)；当前工作与测量见 [032](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F032-resource-contract%2F%22)。

## 分开核算的资源

| 资源 | 必须记录的量 | 约束 |
|---|---|---|
| 内部 RAM | ELF 静态占用、各场景 free／minimum free／largest block、任务栈预算与 high-water mark | 静态数据、新线程与未打开 App 的常驻对象也消耗系统预算；PSRAM 空闲不能抵消内部 RAM 不足。 |
| DMA／特定 capability 内存 | 真实分配 capability、每块大小、同时存活块数、对应 free／largest block | 按实际 capability 组合测量；DMA 与内部 RAM 池可能重叠，不能相加作为总容量。最大连续块必须满足下一次真实分配。 |
| PSRAM | 可用 heap、free／minimum free／largest block、解码／JS／音频／截图的瞬时峰值 | 板上容量不等于可分配 heap；指令搬运、缓存与临时解码同时计入。不能把必须 cache-safe 的任务栈任意移到 PSRAM。 |
| Flash 分区 | 实际芯片容量、分区 offset／size、镜像 bytes 与剩余 bytes | 分别检查 bootloader、partition table、model、App、LittleFS；扩大一个分区必须核对其他边界与已有设备迁移。 |
| LittleFS／NVS | 对应真实 volume 的 total／used／free，安装／更新峰值与保留空间 | 镜像能放入分区不代表用户设备有安装空间；NVS 与 LittleFS 单独判断。容量未知时不能按无限空间继续。 |

资源报告必须注明 bytes／KiB／MiB；KiB 与 MiB 使用 1024 进制。任务栈 high-water mark 使用所选 ESP-IDF API 的实际单位，不能套用其他 FreeRTOS port 的单位。

## 预算归属与变更

- System 负责产品组合的总体预算、板级 profile 与既有能力复验；实际分配、缓存回收和失败处理继续由真实 Owner 执行。Shell 不建立第二份可用内存或存储事实源。
- 每项常驻或大块分配记录 Owner、资源类型／capability、单块大小、并发数量、分配／释放时机、峰值场景和失败行为。队列、缓存、图片解码、工作线程和后台任务均有明确上限。
- 新增 App、资源、服务、静态对象、线程、并发请求，或调整字体／缓存／显示缓冲／模型／分区，都需要对比同一基线的资源增量。未进入前台的功能也不能跳过启动复验。
- 以真实场景的峰值加保留余量建立 profile；余量必须有镜像 identity、配置、测量和依据。未测得的阈值写为未验证，不能从历史一次启动成功推导出通用安全线。
- 变更预算必须同步修改其 Owner 配置／检查和验收证据。不得只放宽测试阈值、缩减既有协议缓冲或任务栈、关闭既有能力来消除红灯。

## 现有产品约束的入口

下表定位已有约束的事实源；它们不保证未来增加功能后的总体余量。

| 范围 | 已有约束与事实源 |
|---|---|
| 显示与网络常驻内存 | System [DisplaySource 装配](../../firmware/components/espocket_system/src/system_display.cpp)使用 8 行双内部缓冲，466px RGB565 下每块 7,456 bytes；[初始化回归](../../firmware/components/espocket_system/test/test_display_initialization_cleanup.py)限制单块不超过 8 KiB，为 BLE 与 codec DMA 同时运行保留余量。仍须实测整机内存与驱动启动。 |
| 语音、网络、TLS 和指令搬运 | [产品构建入口](../../scripts/firmware/build_patched_firmware.py)中的配置及 reconfigure 后校验持有 WiFi RX／TX、音频栈、TLS 分配位置与关闭 PSRAM 指令搬运等组合。具体值和选择依据见 [Firmware README](../../firmware/README.md)。 |
| 图像解码与缓存 | GUI Owner 的 [ImageDecodePolicy](../../firmware/patches/espressif__brookesia_gui_lvgl/0.8.5/008-own-image-decoding-policy.patch)检查 PSRAM free／largest 与临时 workspace；产品缓存默认和范围见 [Firmware README](../../firmware/README.md#runtime-绘制诊断与解码缓存)。压缩索引平面绘制的 compact map 与普通 decoded 图共用同一预算；drop／resize 退休但尚有引用的 map 延迟释放，仍计入实际峰值。清缓存仍失败时须报告真实错误。 |
| Flash 布局与已有数据 | [32 MiB 分区表](../../firmware/partitions_32m.csv)持有各区边界；[构建入口](../../scripts/firmware/build_patched_firmware.py)校验产品配置并禁止挂载失败自动格式化。已有设备替换 LittleFS 前按 [Firmware README](../../firmware/README.md)执行备份与保留迁移。 |
| 下载与安装空间 | [Store 缓存预算](../../firmware/patches/espressif__brookesia_app_store/0.8.2/007-bound-download-package-cache.patch)只回收自有缓存；[Core 安装预算](../../firmware/patches/espressif__brookesia_system_core/0.8.4/023-install-budget-and-app-presentation.patch)计入安装峰值并保留 256 KiB 开销。容量未知或不足时拒绝；原版本与用户数据保留。 |

## 验证与证据

资源验收有三个独立门槛，ticket 分别记录结果：

1. **Host 与构建**：Owner 回归检查有界分配、错误处理与释放；ESP-IDF 完整构建检查静态内存和分区大小，保存 ELF／map／镜像／sdkconfig／lock 及输入身份。Build Candidate 只表示构建通过。
2. **启动与正常路径**：同一候选从启动前采集日志，确认所需 Owner 真正启动；再运行网络、音频、Native／Runtime、自绘、截图和安装等受变更影响的实际路径。记录峰值和最大连续块，不能用一次 Home 成功代替。
3. **生命周期与空间不足**：同一条件至少三轮启动／停止／覆盖／恢复，比较返回相同稳态后的占用；检查失败路径释放。安装／更新还要验证容量不足拒绝、旧版本保留，以及中断恢复。缓存预热可有有界增长，持续增长必须解释或修复。

每份记录绑定设备清单 ID、固件 identity、输入 fingerprint、配置、用户数据／已装包条件、步骤和测量窗口。启动、场景峰值、返回稳态分别采样。截图与诊断本身的分配单独说明；不能把含探针的候选数据写成普通固件实测值。

普通路径观察到分配失败、驱动缓冲不足、堆损坏、栈溢出或文件系统写满，均使本次资源检查失败。后续出现 `ESPocket started`、页面快照正常或降级可用不覆盖该失败。明确的故障注入另建 attempt，按预期错误和恢复条件验收；不能复用为普通路径 PASS。容量不足的**提前拒绝**属于正确准入行为，不等同于分配／写入已经失败。

USB [测试客户端](../../firmware/test/device/support/usb_test_client.py)在请求等待和 quiet window 中共用[资源错误分类器](../../firmware/test/device/support/resource_checks.py)。已保存的日志可离线检查：

```sh
python3 scripts/firmware/check_resource_log.py --log <captured.log> --require-startup
```

退出码 `1` 表示已发现错误，`2` 表示缺少启动完成标记，`0` 仅表示未发现已知错误且满足所要求的标记。报告保存日志摘要、错误类别和行号，不回显可能包含凭据的原始行；`resource_budget_validated=false` 明确表示它没有验证数值余量。运行日志若未从启动前开始，不能补称启动通过。在线 [boot probe](../../scripts/firmware/diagnose_syscore_boot.py)也使用相同判定，仍只验证它实际捕获的启动窗口。

已有 `M6_RESOURCE` 可提供 internal／PSRAM free 与 largest，不能证明 DMA capability、启动前峰值、minimum free 或文件系统余量均已测量；缺项须在隔离诊断中补齐。没有完整采样和数值基线时，资源验收保持未验证。
