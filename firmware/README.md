# ESPocket Firmware

语义能力接口说明见 [Owner semantic interfaces](components/espocket_semantics/README.md)。

本目录包含 ESPocket 的 ESP-IDF firmware。构建以当前 checkout、`dependencies.lock` 和项目指定的 ESP-IDF 基线为输入。

新增功能、资源、线程或缓存时遵循[内存与存储资源契约](../docs/development/resource-budget-contract.md)。内部 RAM／DMA、PSRAM、Flash 与文件系统分别核算；构建成功、系统启动和整机资源验收分别记录。设备日志出现资源错误时，即使随后显示 Home，也不能将该次资源检查记为通过。

## 前置环境

- ESP-IDF 6.0.1
- Target：`esp32s3`
- Board selector：`esp32_s3_touch_amoled_1_75c`
- Node.js：只在构建 Runtime App package 时需要

## 首次构建或重新生成配置

```bash
export IDF_PATH="$HOME/.espressif/v6.0.1/esp-idf"
source "$IDF_PATH/export.sh"

idf.py -C firmware set-target esp32s3
idf.py -C firmware reconfigure

BOARD_PATH="$PWD/firmware/managed_components/espressif__brookesia_hal_boards/boards/waveshare/esp32_s3_touch_amoled_1_75c"
idf.py -C firmware gen-bmgr-config -b "$BOARD_PATH"
idf.py -C firmware build
```

Board Manager 生成的 defaults 必须与同一 checkout 一起使用。切换依赖、Target 或 Board 配置后，应重新执行配置生成步骤。

## 增量构建

核心独立构建不装配 Watch Face 扩展。产品构建入口与 CMake 均拒绝误传的扩展环境变量／CMake 参数（`ESPOCKET_EXTENSION_PROFILE`、`ESPOCKET_EXTENSION_ROOT`、`ESPOCKET_EXTENSION_LOCK`）。零扩展不等于可发布；发行前仍需核验[第三方来源与许可](../THIRD_PARTY_NOTICES.md)。

私有组合请使用 `scripts/firmware/build_private_watch_face.py`，显式传入 `--extension-root`、`--lock`、`--workspace`、`--sdkconfig` 和 `--managed-components`。扩展根目录须在核心和产物目录之外，锁固定核心／扩展 Git revision 及扩展 manifest 的 SHA-256。入口校验逐文件清单、API 和预算，随后才在全新 staging 副本中编译。私有候选标记为 `redistributable: false`，不得送入公共构建、发行或 CI 上传。


静态 Watch Face 生成器在确实缩小时使用 LVGL 原生 RLE 索引图，保留像素、调色板和 stride；动画帧继续使用原始索引图。产品构建启用 `LV_USE_RLE`、保持 `LV_BIN_DECODER_RAM_LOAD=0`，通过受维护的 LVGL 9.5.0 补丁在解压后的紧凑索引图上逐行绘制，避免全局展开 ARGB。缩放／旋转时由绘制端请求该图的完整解码，避免用单行图错误执行变换。Host 回归需要 CMake 和 C/C++ 编译器，编译真实 LVGL decoder／RLE／allocator，覆盖内存与文件图、部分行、缩放／旋转／父容器缩放与裁剪的实际渲染像素、异常输入、分配失败和重复释放；候选 Flash 余量与实际设备验证由 [031/12](https://github.com/JiyuShao/ESPocket-Private/issues/172)持有。

```bash
idf.py -C firmware build
```

## 已接受源码补丁的产品构建

Runtime JS 0.8.3 的栈配置补丁依据 [ADR-0015](../docs/adr/0015-runtime-async-stack-patch-exception.md)维护；Core 0.8.4 的键盘 Owner 与退出清理补丁依据 [ADR-0016](../docs/adr/0016-maintained-upstream-fixes.md)维护。上面的直接 idf.py 命令用于物化上游依赖与生成板级配置，直接构建不会应用这些补丁。产品镜像使用独立入口：

```bash
python3 scripts/firmware/build_patched_firmware.py \
  --workspace /tmp/espocket-patched-build \
  --sdkconfig firmware/sdkconfig
```

先加载 ESP-IDF 环境。workspace 必须不存在且位于源码 checkout 外；每次独立构建保留各自证据。入口复制工程和已物化依赖，准确应用 hash 锁定补丁，使用 Component Manager override_path 选择副本，再执行完整构建并核对选中的组件路径。原始 managed_components、sdkconfig 和 dependencies.lock 不写入。工程副本把全部 Registry 版本约束为原始 lock 的精确版本，构建后核对版本和 component hash，阻止切换 override 时顺带升级传递依赖。当前产品预算为 16 KiB，上游默认仍为 8 KiB。

成功构建后自动生成 `<workspace>/candidate/`：保存 flasher_args 引用的全部镜像（含 bootloader、分区表、模型、App 与 LittleFS）、ELF、配置、lock、补丁字节和输入证明。`manifest.json` 记录各产物大小/hash、实际配置及输入 fingerprint；`deployed` 与 `physical_validation` 均为 false。LittleFS 是全新文件系统候选，替换已有设备数据前须另走备份与迁移流程。

stage 时保存实际副本的产品源码、补丁 inventory 和原始配置/lock；reconfigure 与 build 后复核不可变输入及选中的 patched 路径。构建验证不再依赖构建期间可能变化的 checkout。`--prepare-only` 只写 prepared 输入记录，失败不生成成功 candidate；不覆盖已有 workspace 或 candidate，保留日志与失败证据。

产物位于 `<workspace>/firmware/build/`，配置位于 `<workspace>/firmware/sdkconfig`，输入身份位于 `<workspace>/patch-inputs.json`。生成的 lock 只属于此次构建；registry lock 与补丁 manifest 共同限定产品输入。`--prepare-only` 只准备副本，不构建也不证明设备修复。默认 `--patch-set production` 使用已接受的 Runtime/Core/HAL/Settings/Display/Board Manager 补丁，启用 Player/Recorder/Processor/Audio Service 和 AFE；Media Dump/Video 关闭。`--patch-set hal-candidate` 显式试做 HTTP/Audio HAL 候选（普通配置不打开 Audio Processor）；历史 `--patch-set audio-candidate` 仍固定 playback-only 的新增依赖、开启 Player/Processor/Audio Service，并强制 Recorder/AFE/Media Dump/Video 关闭。构建在 reconfigure 后复核音频选项与精确版本/hash；产品还复核生成的麦克风配置，漂移时停止。实验依赖不改生产 lock，候选不等于设备门槛通过。升级源码/hash 不匹配时停止，不能绕过校验。

正式产品的 ES7210 Recorder 使用 MIC1/MIC2、16 kHz、双通道 16 bit、`MM` 布局和 30 dB 增益，逐通道覆盖为空；生成板级配置将上游三通道 mask `0x7` 改为双麦克风 `0x3`，避免将扬声器参考通道误纳入双通道采集。小智通过官方音频服务编码为 mono Opus 并上传，采用半双工：监听时采集，说话时暂停采集。硬件证据与语音验收分别由 [麦克风验证](https://github.com/JiyuShao/ESPocket-Private/issues/60)和 [完整语音对话](https://github.com/JiyuShao/ESPocket-Private/issues/61)持有。

回复的 Opus 包通过官方 DataFlow 复制到 Audio Decoder 自有的 32 KiB 有界队列，调用者归还输入后继续异步消费；保留 20 ms 入队超时与关闭／满队列错误。不再逐包借用调用者缓冲并将 200 ms 消费延迟当作故障重置播放流，Home 继续通过实际 Audio Owner 关闭并清理队列。

启用 AFE 增加内部静态数据；沿用旧内存配置时，真机 Wi-Fi 只能分配 7/10 个 RX 缓冲并启动失败。语音产品选用官方小智动态任务栈／PSRAM 配置，保留 8 KiB 栈大小；Wi-Fi 静态 TX 缓冲为 8 个，TX BA window 仍为 6，静态 RX 仍为 10。这样将音频任务栈的 8 KiB 移至 PSRAM，并减少约 12.8 KiB 常驻 TX 缓冲，保留内部 RAM 给 DMA 和网络；不是通过缩小线程栈解决分配失败。

语音产品的 mbedTLS 使用官方外部 SPIRAM 分配策略。真实 Recorder／Opus 启动后，旧内部专用策略在 `mbedtls_ssl_setup` 返回 `-0x008D`（内存不足），无法建立小智 MQTT TLS 连接；16 KiB 入站／4 KiB 出站缓冲及密码、证书校验配置保持完整，动态 TLS 内存由 PSRAM 承担。模型分区为空或残留旧镜像头时，受维护的 ESP-SR 补丁拒绝无效模型数量并安全返回；无 WakeNet／命令检测请求的 AFE 继续工作，不能将这一配置称为本地唤醒词支持。

产品构建将指令与只读数据留在 Flash，关闭 `SPIRAM_XIP_FROM_PSRAM`、`SPIRAM_FETCH_INSTRUCTIONS` 与 `SPIRAM_RODATA`。此板默认的指令搬运会占用约 5 MiB PSRAM，压缩 Runtime GUI、JS 编译与包解压空间。独立构建入口会纠正旧 sdkconfig 并复核配置；Flash 操作仍由 cache-safe Storage worker 执行，线程栈预算保持既有配置。对应原包和设备结果见 [Runtime / Store 回归票](https://github.com/JiyuShao/ESPocket-Private/issues/57)。

产品入口使用性能优化编译、32 MiB Flash 和 `partitions_32m.csv`：App 位于 `0x60000`，预算 14 MiB；LittleFS 位于 `0xe60000`，预算 17.625 MiB。新增 NES 与 Agent 依赖的版本/hash 由 `store-app-dependencies.json` 固定，真实服务自动注册；AI 在线功能仍需要对应服务的激活或凭据。加载的 sdkconfig 必须来自完整的板级配置，不能使用关闭 Display/Network/System HAL 的旧缓存配置。产品 DisplaySource 显式使用 8 行双内部缓冲，每块 7,456 bytes，单块上限 8 KiB；相较 16 行组合再释放 14,912 bytes，为 BLE 运行后重建 codec DMA 保留余量。24 行旧组合曾发生 Wi-Fi 仅分配 8/10 个 RX buffer，16 行＋NES CPU IRAM 的组合曾出现 BLE→Quick Settings 时 I2S DMA 分配失败；当前组合的启动、无线、音频与实际余量需绑定候选验收，不能仅凭缓冲参数推定安全。上游／构建候选的默认 40 行值仍保留，实际产品配置以此处的 Owner 装配为准。

产品独立构建同时将准确匹配的生成 SPI display `max_transfer_sz` 配为 29,824 bytes。未声明支持 ESPocket 的 Runtime 使用圆内 329px 安全 viewport 和 480dp 逻辑画布；聊天与计算器由 `runtime_apps/ai_chatbot`、`runtime_apps/calculator` 的本地 Runtime App 自带圆屏资源，源码随内置包 staging；平台不按官方 App ID 替换布局。其他 Store 包保持通用安全 viewport，原始 BPK 不改写。产品主题补齐官方 App 的共享控件样式，启用 Montserrat 10/12/14/16；中文字体按字号使用 96/48/16 字形缓存。这些内存预算与 512 KiB 图片缓存独立。Launcher 使用每组六个固定环形槽位，中央点击循环切组、左右 Release 切组，避免连续整屏软件重绘；实现和离线验证见 [034](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F034-radial-launcher%2F%22)，实际 FPS 与整机资源余量不由布局变化推定。测量结果与启动性能限制由 [存储与圆屏验收记录](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F005-m5-application-ecosystem%2F%22)和 [小智／Launcher 工作票](https://github.com/JiyuShao/ESPocket-Private/issues/59)持有。

Generic panel 的外部内存生产者由 HAL 按行暂存到内部 DMA 缓冲，避免 PSRAM 直连 DMA 下溢；当前 466px RGB565 profile 延迟分配一块 8 KiB，保留至 panel 销毁，首次分配日志记录实际 DMA free／largest。内部 LVGL 缓冲不复制。条带共享整帧期限，仅末条带交付完成；超时仍由 DMA 持有的缓冲不改写。实现和真机门槛见 [028/12](https://github.com/JiyuShao/ESPocket-Private/issues/156)。

已有设备从旧分区迁移前，先完整备份旧 Flash 并保留启动、NVS、App、LittleFS 回滚区域。用具有 littlefs-python 的 Python 执行 `scripts/firmware/migrate_littlefs.py --backup <old-littlefs.bin> --output <new-image.bin> --size 0x11a0000`，核对逐文件摘要后，将迁移镜像写入新 LittleFS 地址；同次部署匹配的 bootloader、partition table 和 App，保留 NVS/model。迁移工具只生成镜像，不烧录；它作废 Core 持久验证记录，使首次启动重新完整验证安装包。部署迁移设备时，不能使用构建生成的全新 `littlefs_data.bin` 覆盖已有文件。挂载失败自动格式化已关闭。

Store 成功提交安装后回收自有下载副本，Core 的安装原包和用户 data/files 保留。下载包缓存目标为 512 KiB，优先清理已安装版本和旧版本，再按修改时间回收；单次最多处理 64 个候选，正在下载、待确认或排队安装的包保留。扫描清理自有中断 `.bpk.part`，手动导入包不参与回收。下载与 Core 安装分别读取实际可用容量，预算包括候选原包、解包、更新保留文件和分配开销；容量未知或不足时提前失败，失败安装保留旧版本。图像缓存与磁盘包缓存的预算独立。

## Badge Native App

[泡泡纸](native_apps/bubble_wrap/README.md)、[打砖块](native_apps/brick_breaker/README.md)、[弹球](native_apps/pinball/README.md)、[水池](native_apps/water/README.md)和[太阳系](native_apps/solar_system/README.md) 是独立可见 Native App，玩法、绘制、资源及工作线程保存在各自 App 包内，复用 Core 暂停/恢复、自绘与受控输入。蓝牙遥控使用既有 BLE Owner 内的标准 HOGP profile；产品隔离构建显式启用 NimBLE Peripheral、安全配对、NVS bond 和外部 host 动态内存，打开 BLE App 或 Bluetooth 设置页才初始化蓝牙，不改变 Wi-Fi 开关。产品配置将 Wi-Fi 常用及 RX 函数留在 Flash，释放与数据 RAM 共享的 IRAM 给 BLE 控制器的内部 DMA 分配；NimBLE host 仍用 PSRAM，连接数、协议缓冲与栈预算保持原值。此取舍可能降低 Wi-Fi 吞吐，实际并发与语音效果须绑定候选验收。IMU 使用锁定 QMI8658 驱动和 Board Manager 共享总线。接口见 [设备输入 API](../docs/development/device-input-api.md)。来源字节独立保存在 [Badge 锁定来源](native_apps/badge/README.md)；具体完成情况、IMU 依赖及设备门槛由 [028](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F028-badge-native-app-migration%2F%22) 持有。

[超级马里奥](native_apps/nes_mario/README.md) 复用官方 NES Service，面向 466×466 圆屏使用中心安全区域；QMI8658 倾斜控制左右，触摸上下半区分别控制 A/B。它读取设备上的合法 ROM，ROM 与存档不进入仓库，离线实现与真机门槛由 [028/12](https://github.com/JiyuShao/ESPocket-Private/issues/156) 持有。

## 本地 Runtime App 包

内置源码清单位于 `runtime_apps/builtin_apps.cmake`，同一清单驱动 LittleFS staging 和 Core 的不可变成员摘要。聊天和计算器使用 `espocket.app.ai_chatbot`、`espocket.app.calculator`，与官方 Store 包身份不同；GUI、Controller、导航声明与种子资源都属于各自 App。AppData／AppFiles／AppCache 不作为不可变代码，既有设备迁移需要保留用户配置及其他 App。

在 Hello 目录执行 `npm ci` 后，从根目录运行 `python3 scripts/firmware/prepare_local_runtime_apps.py` 生成两份本地 BPK；输出位于各 App 的 `dist/`。既有设备使用完整 Flash 备份和 `scripts/firmware/stage_local_runtime_apps.py --backup <backup.bin> --output <new-littlefs.bin>` 生成保留原文件的迁移镜像；工具核对设备分区、逐文件摘要，并将旧版 data/files 复制到新身份，旧安装保持到设备验证后再通过 Core 卸载。工具不烧录、不创建动态安装 receipt。 已有本地内置 App 的产品镜像更新使用 `--filesystem-only --update-builtins` 和当前 LittleFS 备份；它拒绝动态安装身份，保留 data/files/cache 与其他文件，移除旧代码及旧验证记录，启动后由 Core 根据新固件的精确内置成员重新验证。详情见 [聊天 App](runtime_apps/ai_chatbot/README.md)、[计算器 App](runtime_apps/calculator/README.md)和 [020 迁移任务](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F020-local-runtime-apps%2F%22)。

## 测试

只约束一个组件、Native App 或 Runtime App 的测试放在该 Owner 的 `test/`；跨模块主机测试放在 `firmware/test/host/`，真实设备测试放在 `firmware/test/device/`。测试可以执行组件行为，也可以分析源码或资源，只要它对稳定约束做出可重复的断言。

无需硬件的统一检查入口：

```bash
python3 scripts/check.py
```

它只检查工作区，不自动格式化、修复或写入构建产物。C++ 行为测试在临时目录编译，需要支持 C++23 的 host 编译器（默认 `clang++`，可用 `CXX` 指定）；Settings 兼容检查和 Runtime JSON 边界测试需要先按锁定版本物化 managed components；真实 Runtime 样例动作测试使用 Node.js 22。默认不运行 Chrome；显式加 `--diagrams` 才运行架构图检查。完整 ESP-IDF build、烧录与真机验收独立执行。

例如，Shell 文档的结构测试运行方式为：

```bash
python3 -m unittest discover -s firmware/components/shell_circular/test -p 'test_*.py'
```

官方 Settings 导航适配绑定锁定版本。依赖升级前运行：

```bash
python3 -m unittest discover -s firmware/components/espocket_system/test -p 'test_*.py'
```

该测试检查锁定组件、页面资源与 Back 路由，并在主机执行 Adapter 委托和错误行为（需要支持 C++23 的 host 编译器（默认 `clang++`，可用 `CXX` 指定））。固件 CMake 配置也会自动运行资源兼容检查，不匹配会阻止构建。升级时同次审查 manifest／lock、Adapter 映射和兼容测试，再按上文重新生成配置、完整构建并完成必要真机验收。生成的 `managed_components/` 改动不提交。

## 测试目录与职责

先按行为的 Owner 定位测试，再按执行环境选择入口。组件自身的单元、契约和 Adapter 兼容测试共用该组件的 `test/`；不按测试语言或文件数量新建目录。App 资源、动作和 JS 生命周期测试放在各自 App 的 `test/`。跨模块集成、仓库布局与测试执行器的离线测试放在 `firmware/test/host/`。

```text
firmware/
├── components/<owner>/test/
├── native_apps/<app>/test/
├── runtime_apps/<app>/test/
└── test/
    ├── host/
    └── device/
        ├── e2e/       # navigation.py、cards.py：真实设备用户路径
        ├── support/   # USB 客户端、状态断言、attempt 与失败清理
        └── profiles/  # 设备布局的坐标、手势与校准信息
```

`scripts/check.py` 显式发现各 Owner 的 `test/` 和 `firmware/test/host/`，不发现 `device/`，不打开串口、不刷写、不改变开发者模式。设备测试通过 `scripts/firmware/run_device_tests.py` 显式运行；`--suite navigation`（默认）、`--suite cards`、`--suite surfaces` 与 `--suite apps` 选择用例；surfaces 补查普通配置的 Card 边界、系统页面 PWR Home、Quick Settings → Settings 与 App 普通横滑；apps 在普通配置验证 Native/Runtime 导航、待决 Back 与未回收息屏恢复。`--suite runtime-confirm` 为异步确认反馈最小回归；`--suite reclaim-native` / `reclaim-runtime` 分别要求只开启对应模型回收配置，验证目标回收与另一模型未回收恢复。`--suite resources` 在关闭回收、开启资源诊断的镜像执行三轮有限 App 路径与表盘 heap/stack checkpoint；报告中的语义路径通过不自动判定内存稳定，需核对串口采样。当前资源与回收使用同一设备目录，不增加另一套 USB 协议。

USB 客户端只负责线缆协议、响应匹配和快照校验；执行器负责行为断言、步骤、attempt 及始终执行的清理；E2E 用例调用执行器，不自行实现串口协议或另一份导航状态。CLI 负责参数、连接和产物目录。

人工画面、真实触摸和实体键验收步骤放在相应 ticket；有日期的判定和 identity 放在同一 Effort 的 records。原始报告与日志保留在 `--output` 指定的本地目录或 CI artifacts，不提交源码。当前默认临时目录保持 `/private/tmp/espocket-interaction`。

旧 `scripts/firmware/interaction_driver.py` 只转发到新 CLI；旧 profile 路径通过符号链接指向唯一的 `device/profiles/circular-466.json`。已有命令参数与报告字段保持不变，新文档使用新入口与配置位置。

## USB 合成输入回归

单主机上的部署、监控、测试、截图与人工阶段由受管 Device Operator 按需执行。先核对设备清单 ID、候选／数据预检与恢复条件，再以 `python3 scripts/agents/device.py --help` 列出的命令执行；直接打开串口的脚本会拒绝缺少当前设备授权的调用。下文的测试 CLI 参数仍有效，作为受管命令的 payload 使用；离线 `--self-test` 与日志验证仍可独立运行。

启用设备开发者模式并刷入具有 touch/PWR/snapshot/release capability 的固件后，使用 [run_device_tests.py](../scripts/firmware/run_device_tests.py) 执行单次自动路径。它不自动刷写、重启或开启模式；需要 `pyserial`，可使用 ESP-IDF Python 环境。必须显式指定设备清单 ID 和期望镜像 identity。CLI、466px profile 与报告格式见 [交互测试协议](../docs/development/interaction-test-protocol.md)。输出仅证明 `synthetic-input`，不能满足 GPIO、触摸硬件或视觉条件。

## Card 样例测试镜像

`CONFIG_ESPOCKET_M8_CARD_SAMPLE_TEST` 默认关闭。测试配置开启后，设备必须已持久开启 Developer Mode，且恢复后的 Card 配置为空；框架才使用临时左右序列：左侧 Native summary/detail，右侧 Runtime summary/detail。有既有配置或恢复失败时不替换。临时配置只在 RAM 中，不由卸载或声明更新写回 NVS；System 重启先释放临时配置再恢复存储。显式调用 `configure_cards` 成功后才转为用户持久配置。它是验收 fixture，不是 Card 编辑器。

从 Watch Face 向右滑进入 Native summary，再向右滑进入 Native detail；向左滑进入 Runtime summary，再向左滑进入 Runtime detail。每张 Card 的 Open App/Open Detail 打开对应完整 App；Detail Back 回 Root、Root 无 Back，PWR Home 回 Watch Face。向内横滑逐张返回，首张回 Watch Face；息屏后再显示应重新请求数据。每条物理路径集中一次，合成输入与视觉/GPIO 证据分别记录，仍不能替代尚待回应的 013 smoke。

## 独立 App 回收测试

`CONFIG_ESPOCKET_M8_RECLAIM_NATIVE_TEST` 与 `CONFIG_ESPOCKET_M8_RECLAIM_RUNTIME_TEST` 默认关闭，可分别在测试配置中开启。自动息屏后，只停止所选执行模型的可见 resume target；另一模型保持原 Page。两个开关均开时覆盖两类，旧 `CONFIG_ESPOCKET_M6_RECLAIM_ON_TIMEOUT_TEST` 仍覆盖两类。它们复用真实 Core stop、Navigator 失效及键盘/临时 GUI 清理，不增加 USB 命令或内存淘汰策略。日志 `APP_RECLAIM_TEST` 包含 model、manifest 与 App ID；旧 M6 开关保留原事件。唤醒应到 Watch Face，用户重新打开从 Root 开始。此处为源码入口，物理和视觉验证由 008/03 持有。

## GUI 资源

Circular Shell 与 Hello Native 以 `resources/gui.json` 为完整 App/Shell 的 GUI 文档源码；Hello Native 的独立 Card 文档另存 `resources/card.json`。CMake 在构建目录生成 `shell_gui.json`／`hello_gui.json`／`hello_card.json` 副本，再用 `EMBED_TXTFILES` 嵌入；不同文件名避免 ESP-IDF 按 basename 生成的符号重名。生成副本不编辑、不提交，资源变化会触发重新配置与嵌入。

每个 Owner 的 `test/test_document_actions.py` 比较 GUI 事件声明、`on_start` 订阅与 `on_action` handler 集合，并保留事件唯一 Owner 检查。共享检查器只解析这些约定的结构，不解析整个 C++ 语言；改动 action 注册或处理形式时同步更新检查器和负例。

## 文件职责

| Path | Role |
|---|---|
| `dependencies.lock` | 受版本控制的组件解析结果 |
| `sdkconfig` | 本机构建生成，不纳入版本控制 |
| `managed_components/` | 依赖解析生成，不纳入版本控制 |
| `components/gen_bmgr_codes/` | Board Manager 生成，不纳入版本控制 |
| `build/` | 构建输出，不纳入版本控制 |

任务专属的构建、烧录和真机步骤由 [.scratch](https://github.com/JiyuShao/ESPocket-Private/issues) 中的对应 ticket 定义，证据保存在同一 Effort 的 records。

## 源码与生成目录

- `components/` 保存 ESPocket System、Circular Shell、导航和测试 Adapter 等系统 component。
- `native_apps/<app>/` 保存自有 Native App，顶层 CMake 通过 `EXTRA_COMPONENT_DIRS` 发现；每个 App 自有 CMakeLists，System 显式安装。
- `runtime_apps/<app>/` 保存 Runtime App 源码及工具配置；两种 Reference App 为 `native_apps/hello/` 与 `runtime_apps/hello/`，manifest ID 不随目录变化。
- LittleFS 镜像输入位于当前 build tree 的 `littlefs-root/`（默认 `firmware/build/littlefs-root/`）。System 的 `project_include.cmake` 通过 Brookesia 公开路径配置接口在资源 staging 前指定该路径；设备挂载仍为 `/littlefs`，App 根仍为 `/littlefs/apps`。
- `managed_components/`、`components/gen_bmgr_codes/`、本地 `sdkconfig` 与 `sdkconfig.old` 保持工具约定位置并忽略。Runtime App 的 `build/`、`dist/`、`node_modules/` 也忽略；禁止提交这些生成物或重新建立旧的 `firmware/littlefs/` 输入目录。
- Component 的公开头文件依赖列入 `REQUIRES`，实现依赖列入 `PRIV_REQUIRES`。System 配置位于自有 `Kconfig`，固件版本由顶层 `PROJECT_VER` 注入 SystemInfo；App manifest 版本仍由 App 自有。
- [`compat/`](compat/README.md) 保存自有兼容实现与编译适配；每个文件记录影响版本、上游问题和删除条件。当前 attributes 告警豁免只作用于 `brookesia_hal_custom`；另一处 IDF/Picolibc 属性拼写兼容只应用到上游一个 display 翻译单元，不放宽告警。

- [`patches/`](patches/README.md) 保存已接受的上游源码 diff 与版本/应用顺序元数据，构建副本不提交；产品构建入口准确应用 Runtime 栈配置与 Core 键盘隔离补丁，设备验收状态见对应工作票。compat 与 patches 分开，核查与故障材料归[对应 Effort](https://github.com/JiyuShao/ESPocket-Private/issues) 的 records。

## CI 与独立环境准备

[Host-check workflow](../.github/workflows/host-check.yml) 与本地使用同一 `scripts/check.py`，CI 显式增加图检查；[Firmware-build workflow](../.github/workflows/firmware-build.yml) 独立执行 ESP-IDF 配置、Board Manager 生成和完整构建，不烧录设备。

没有物化依赖的 host-only checkout 可先安装与 ESP-IDF 6.0.1 相同的 Component Manager，再准备锁定的 registry、supplemental 和 production 补丁输入源码：

```bash
python3 -m pip install idf-component-manager==3.0.3
python3 scripts/firmware/prepare_host_dependencies.py
python3 scripts/check.py
```

准备命令使用官方 Component Manager 合并 `dependencies.lock` 的 registry 组件、supplemental 锁定输入、production 补丁及历史回归 fixture 的上游输入，校验版本、hash 和补丁 manifest 的源码 inventory；不改写版本锁，也不替代固件依赖解析。旧上游 Settings 只按现有 patch manifest 的精确身份提供历史回归与文档 fixture，不加入产品依赖。已有组件校验失败时拒绝继续，不覆盖本地改动。使用 `CHECKSUMS.json` 且旧目录 hash 校验不适用的组件，另取全新官方 registry reference，核对 reference hash、双方文件校验及 inventory 一致性。`--destination <新目录>` 将锁定输入独立物化，目标已存在时拒绝；默认目录继续严格检查已有输入。

默认准备命令还物化 `firmware/build/host-crypto/` 中的 Host 专用密码输入；显式 `--destination` 仍只准备 registry staging，不改变其目录或校验语义。版本化 [Host crypto lock](../scripts/firmware/host-crypto-dependencies.lock.json) 固定 ESP-IDF 6.0.1 的 mbedTLS 源码 revision `582ff482038db6e4010dbf6f943d97b05ad06ea5`（mbedTLS 4.0.0／TF-PSA-Crypto 1.0.0）的逐文件 SHA-256，以及 Hello 原始 npm lock 对应的官方 `@brookesia/packager` 0.1.7 和全部已安装的非可选运行文件。它们只用于 Host 回归，不新增产品依赖或改变 SDK／固件锁。准备器优先读取 `IDF_PATH` 或常规 `~/.espressif/v6.0.1/esp-idf` 的源码，并按固定 inventory 复制；无本地 SDK 时下载该精确 revision 的官方源码归档，同样逐文件核对。指定的本地输入不匹配时失败，不回退其他来源或修改 SDK。

此回归另需本机 C++23 编译器与 C 编译器、CMake、zlib 开发头／库、Node.js 20+、npm 和 `nm`；macOS 使用 `otool`，Linux 命令分支使用 `ldd` 检查动态链接；当前实际运行证据为 macOS ARM，其他平台须独立执行后才能报告通过。macOS 可安装 `cmake node` 并使用 Xcode Command Line Tools 的 zlib；Linux 在已有 Clang／libc++ 环境中另安装 `cmake zlib1g-dev nodejs npm binutils`。准备器使用原始 package.json／package-lock 的独立副本执行 `npm ci --omit=optional --ignore-scripts --no-audit --no-fund`，允许联网并复用 npm 默认内容下载缓存，不修改用户全局配置。Host 签名路径不使用工具链的图像转换模块，因此省略其按 OS／CPU 选择的可选原生依赖；原 lock、官方 packager 及完整性校验保持原值，其余实际安装文件仍全部固定哈希。正式检查不下载、不安装、不跳过缺失输入。首次准备后可单独运行：

```bash
python3 -B -m unittest -v firmware.test.host.test_core_package_release_crypto
python3 scripts/check.py
```

缓存的源码、npm 文件、版本化 lock 或 Hello npm 输入发生漂移时，检查明确失败并给出准备命令；先检查本地变更，再仅删除失效的 `firmware/build/host-crypto/` 并重新准备。不得复用其他 checkout 或未声明临时目录的输入。测试在唯一临时目录中串行构建真实密码库和三个完整 Core translation units，通过官方打包器产生临时 RSA-PSS 身份，验证正式签名包在开发者模式关闭时准入、发布者 identity 精确等于公钥 SHA-256，以及错误公钥、签名／成员篡改、未签名和开发者模式下不回退的七项条件；结束或失败均清理临时私钥。逐文件 inventory、选定宏、真实链接符号与闭包及每个命令输出摘要随回归输出，原始失败保留在该次检查日志中。

Host 密码库使用锁定源码的 standalone 默认配置，只增加原始 builtin private header 的路径别名和不定义 ESP DS 硬件宏的主机 `sdkconfig.h`；不修改密码算法或 Core verifier。回归明确核对真实生产 PSA RSA-PSS 分支及能力宏。此证据不等于 ESP-IDF 生成配置、硬件加速／熵源／FreeRTOS 的二进制等价，也不证明安装、发现、启动、持久凭据或真机验收。

固件 CI 先调用 `configure_ci_board`，在四个 IDF 配置／Board Manager 命令前固定精确依赖，逐次核对 registry 身份；成功后恢复原 manifest／lock 的精确字节，失败保留诊断并阻止 staging。HAL 配置可能原地修改 `media_lib_sal`，随后使用 `--destination` 准备独立 pristine 输入，并以 `build_patched_firmware.py --managed-components` 送入隔离 staging，保留完整 hash 校验。独立 `prepare_patched_board_constraints.py` CLI 仍支持只生成固定约束，其身份、冲突与幂等性测试保留。

普通 `python3` 若未安装 Component Manager，需将 `IDF_PYTHON_ENV_PATH` 指向已有 SDK Python 环境；Host 依赖完整性测试会转交该环境实际运行，不跳过官方校验。

统一检查仍只读，不隐式下载依赖。Host CI 安装匹配的 Clang 18、libclang-rt 18、libc++ 18 和 libc++abi 18，以 `clang`／`clang++` wrapper 同时覆盖 C／C++ 调用；实际预检 C++23 `std::expected`、栈帧警告与混合 C／C++ ASan／UBSan 链接和运行。CI 继续执行六项 board bootstrap 契约和 21 项受保护 PR API 检查；本地默认使用 clang++。

Runtime 异步确认故障最小设备回归使用 `--suite runtime-confirm`，与其他套件共用设备身份、镜像核对和失败报告规则。此套件通过不代表完整 App 契约验收；上游阻塞与诊断见[Runtime 异步 GUI 栈溢出](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F008-m8-app-contract%2F%22)。

Audio 候选当前使用 466px 板的 40 行双缓冲配置，并将官方 simple-player 输出转换为锁定 DAC 的 16 kHz、双声道、16 bit，构建校验拒绝输出格式漂移；默认 production 构建也使用已验收的 playback-only 配置，Recorder/AFE 关闭。启动内存测量与验收见 [Audio 记录](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F004-m4-device-capabilities%2F%22)。

系统级 App 样式由 [Product GUI themes](components/espocket_system/resources/README.md) 在启动时注册；布局缺失与圆屏裁切状态见 [004/05](https://github.com/JiyuShao/ESPocket-Private/issues/41)。

### Audio playback hearing fixture

[Audio probe preparer](../scripts/firmware/prepare_audio_playback_probe.py) 仅接受 checkout 外的既有 audio-candidate，校验 Recorder/AFE 关闭且 Adapter/CMake 未加探针，再装配 [临时 Native fixture](test/device/fixtures/audio_playback_probe.hpp)。显式运行 `python3 scripts/firmware/prepare_audio_playback_probe.py --project <workspace>/firmware` 后构建并记录新的 image identity；普通构建不包含该 fixture。

进入官方 Settings Sound 后，fixture 使用每次装配生成并记录的唯一测试路径，通过官方 Storage Service 检查路径不存在，再写入自己的测试 WAV，调用官方 AudioPlayback Play（400 Hz 间歇短音、30 次循环，配置 35 秒播放超时；实际总时长受播放器处理影响）；音量与 Mute 继续由真实 Settings/Audio Owner 调整，probe 不改它们，也不提供 Assistant/USB 播放入口。Back 或 PWR Home 调用官方 Stop 后通过 Storage Service 删除已确认由本次创建的文件；同名未知文件阻止测试，不覆盖或删除。检查与写入依赖当前串行的单一 fixture，不承诺通用并发文件创建原子性。实际听感需一次人工确认，自动 Owner state 与日志不能替代。验收后恢复已保存、不含 probe 的镜像。

Probe 的 Flash IO 必须交给 Storage Service 内部 RAM 工作线程；Native App 回调可能使用外部 RAM 栈，不能直接 open/write/remove Flash 文件。真实 fixture 的主机回归验证 Storage/Audio 所有权、拒绝已有数据及失败清理；实际 cache-safe 与播放仍以设备结果为准。

### Settings 亮度压力回归

概率性 Display IO 缺陷使用专门的自动套件，不增加人工 smoke 次数：

```sh
python3 scripts/firmware/run_device_tests.py --suite settings-brightness \
  --port /dev/cu.usbmodem101 --device-id A0:F2:62:E3:0B:68 \
  --expected-image <exact-image-identity> --output /private/tmp/espocket-brightness-stress
```

使用有 pyserial 的 IDF Python。466px profile 当前自动拖动 100 次（旧基线第 60 次失败），每次必须命中真实亮度 Owner，任何 timeout 即失败；末尾验证 Back 与 Home。此套件不操作主题、不验证物理触摸或像素。候选 `display-candidate` 继承 audio-candidate 并在独立副本中加上 Display 输出 IO 补丁；默认 production 组合现包含已验收 Display 补丁；原最小组合可显式选 baseline。

### Audio teardown 自动回归

`--suite audio-playback` 仅用于显式加入上述 Audio probe 的独立测试镜像；普通固件不会自动播放短音。用真实 Owner Playing 与 Home 删除其自有 WAV 验证两次播放/退出/再打开，并拒绝 I2S 重复 disable；它不代替听感验收。测试完成后恢复不含 probe 的默认生产镜像。


### Runtime 键盘隔离夹具

`firmware/test/device/fixtures/keyboard_isolation/` 包含两个隐藏 Runtime 观察者、一个真实键盘 Owner 与临时 Native 协调器。观察者订阅 KeyboardClosed/Display.BacklightBrightnessChanged 并运行定时器，正常与故意抛错的 on_stop 均不主动清理；真实 Core 必须完成资源撤销。Owner 只校验固定的合成输入，不打印事件正文。Native 协调器通过真实 Core 生命周期 API 启动和停止观察者；Runtime 无权启动其他 App 的规则保持。

先备份设备当前 LittleFS 与普通固件。使用具有 littlefs-python 的构建环境执行 `scripts/firmware/prepare_keyboard_isolation_fixture.py --backup <backup.bin> --output <new-test-image.bin> --project <isolated-workspace>/firmware`，再构建此独立测试工程。输出路径必须新建且在 checkout 外；原文件 inventory 与测试变更 hash 写入同名 JSON。部署测试固件和对应文件系统后，用 IDF Python 执行 `scripts/firmware/run_keyboard_isolation_probe.py --port <port> --device-id <inventory-id> --expected-image <exact-identity> --output <new-report-directory>`。它复用 USB 客户端与 Owner 状态断言，不增加测试协议或生产权限。

测试后恢复普通固件和备份的文件系统；不删除未知目录或文件，不修改 NVS，不解除 failed-stop keyboard latch。此夹具不宣称签名包安装、上架、真实触摸或正常固件的物理键验收。


### Store 请求容量候选

production 已包含 Store 0.8.2 的图标容量延后重试；`--patch-set store-candidate` 保留为同一基线的显式入口。HTTP 使用 2 workers / 1 request：下载占用一个 worker 时，另一个仍能发布周期进度；单请求限制继续避免 TLS 分配重叠。TLS 验证、包兼容性与信任判断保持启用。设备刷新及退出门槛由 [005/06](https://github.com/JiyuShao/ESPocket-Private/issues/52) 持有；下载进度复验由 [005/11](https://github.com/JiyuShao/ESPocket-Private/issues/57) 持有。候选通过 host 回归不代表安装链路可用。

### 内置字体字形门槛

产品默认字体保留已配置的 Montserrat 英文与符号，以产品拥有的只读字体副本连接同字号 CJK fallback；英文界面的动态中文对话也能使用已嵌入的 GB2312 字库。`zh_CN` 资源保留独立注册，共享同一组有界 TinyTTF 缓存，不复制字库或修改 LVGL 内置字体。Host 检查执行实际 Runtime 默认字体解析及字库轮廓解码；英文界面语言不代表动态内容只含英文。

`python3 scripts/firmware/check_glyphs.py` 检查维护 JSON 的 literal label 是否由实际选定内置字体覆盖；有效固件配置可通过 `--sdkconfig` 指定。它已接入 host tests 与独立补丁构建的 reconfigure 后检查。范围与图标开发规则见 [资源说明](components/espocket_system/resources/README.md#内置字体与图标检查)。

### Store 在线回归与签名测试输入

`run_device_tests.py --suite store-online` 在普通候选固件上打开 Store、点击 Refresh，要求本次远程 index 真正写入缓存，再验证 Home 和重进。缓存启动不能独自满足这个门槛；此 suite 不安装或下载包，不证明信任、回滚与发布。

安装链路的独立签名测试输入见 [Store release fixture](test/fixtures/store_release/README.md)。官方 SDK 生成两个兼容版本，输出到仓库外的新目录；临时测试 identity 不进入正式信任策略。

### Runtime 绘制诊断与解码缓存

`CONFIG_ESPOCKET_RUNTIME_RENDER_PROFILE` 默认关闭；开启后，每约两秒聚合 Runtime PNG decoder open（实际 cache miss／无缓存解码）、成功次数与耗时、LVGL render 耗时及 adapter 最近一秒完整末次 flush 完成 FPS。统计从 `on_app_started` 开始，不能覆盖此前 `on_start` 的全部启动解码。GUI 线程经单元素有界队列交给独立诊断线程输出，慢串口可能覆盖待输出窗口；截断日志和窗口边界不作为有效样本。Core 的 `CONFIG_BROOKESIA_SYSTEM_CORE_ENABLE_PROFILE_LOG` 另记录 periodic timer 的调度唤醒、Owner 排队、回调和实际 dispatch 周期。

`CONFIG_ESPOCKET_RUNTIME_IMAGE_CACHE_BYTES` 设置共享 LVGL decoded image cache 的字节预算，默认 512 KiB，最多 2 MiB；它不是预分配，也不包含正在绘制的缓冲、decoder 临时工作区和缓存管理开销。decoder allocator 保持上游配置。超预算图像绕过缓存；PNG 解码前若 PSRAM 最大连续块不足以承载 RGBA 缓冲，或总空闲不足以额外保留 64 KiB 临时工作区，则先清掉缓存。`pressure_evictions` 计数清缓存请求，不能保证基础堆自身仍能分配成功。资源替换／释放使用 GUI backend 的 `lv_image_cache_drop`。该 fallback 与诊断开关独立，且共享缓存也影响 Native 图像。预算不能按 App PNG 文件解码总量直接决定；必须比较同机原包的成功解码、完整绘制、timer 和 PSRAM free/largest，出现缺图时 FPS 增加不算性能收益。截图使用逐行无损 RLE／raw 存储，避免要求连续整帧缓冲；捕获期间清空并暂停 decoded image cache，结束后恢复实际预算。早期 1 MiB 试验的连续整帧分配失败仍保留为历史结果；512 KiB 已通过原包性能、70 秒前台压力、五图截图和完整 Apps 联合回归；更大预算仍须独立验收。下载后须立即 `release`，并在性能窗口外截图。当前试验与镜像结果由 [005/10](https://github.com/JiyuShao/ESPocket-Private/issues/56) 持有。

### 当前语音交互策略

产品装配使用真实 HAL Owner 的 `WifiDevice::set_low_latency(true)`，须在接口初始化前调用；它在启动 WiFi 前关闭 modem sleep，降低 UDP 音频丢包与突发延迟，代价是联网耗电增加。HAL 默认 false，其他产品保留上游省电策略。Audio 的 `decoder.capture_suppression_ms = 250` 在真实非静音 PCM 输出期间抑制送入 AFE 的麦克风帧，并保持 ADC 读取；它是半双工防回音，不提供 AEC 或播音时打断。实测与未覆盖边界见 [020 语音恢复记录](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F020-local-runtime-apps%2F%22)。


### 离线软件 AEC 候选

`CONFIG_ESPOCKET_SOFTWARE_AEC_CANDIDATE` 默认关闭。显式开启后，Audio HAL 从增益处理后的真实左 DAC PCM 建立有界参考，把录音第二通道替换为参考，以 MR 布局启动 ESP-SR AEC；第一麦克风通道保持。候选只支持 16 kHz／双声道／16 bit，拒绝与播放 capture suppression 同时启用。`CONFIG_ESPOCKET_SOFTWARE_AEC_REFERENCE_DELAY_MS` 为 0–250 ms，默认 0 是未校准值。引用时间来自 DAC 写入和 ADC 读取的估计，并非硬件同步回采。必须真机确认通道、时序、AEC 初始化与内部 RAM 余量。

在已有的 checkout 外隔离构建副本中准备候选：

```sh
python3 scripts/firmware/prepare_software_aec_candidate.py \
  --workspace /private/tmp/espocket-local-runtime-20261007-v4 \
  --report /private/tmp/new-aec-inputs.json --delay-ms 0
```

工具核对完整 HAL 补丁清单并复制 System／Chat 源码，记录输入 hash，只准备构建；不访问设备、不刷写。随后在该副本用 IDF 6.0.1 完整构建。若使用本地依赖 override，另保存每个组件目录 inventory、依赖 lock 与主组件 YAML，保留锁定版本与已批准补丁，不用版本替换绕过解析失败。离线构建不能证明声学效果。候选沿用 WakeNet／AgentManager 唤醒词打断路径；普通说话的全双工打断不在此次验收范围。

聊天从 0.1.2 起对固定 GUI bindings 只提交变化值，失败后重试、实例重建时清空缓存。包位于本地 Chat 的 dist 目录；更新必须重新构建固件中的精确 immutable allowlist，并从最新设备 LittleFS 备份使用 `stage_local_runtime_apps.py --update-builtins` 保留数据。真机步骤与回退要求由 [020/05](https://github.com/JiyuShao/ESPocket-Private/issues/131) 持有。


### 全局 Quick Settings

正常亮屏页面可从顶部边缘下拉打开系统 Quick Settings，松手提交；上滑收起后保留原页面。466px profile 的顶部区域为 37px，触发距离 93px。Watch Face 保留整页下拉；App 内容区域滚动继续由 App 处理。面板是独立 SystemTop flow，不进入 App Page 栈，不结束对话或重新启动 App；Keyboard／Dialog 临时隐藏，原请求身份与期限不改变，收起仅恢复有效请求。

非 GUI source 临时切至 LVGL，返回同时核对 Running Instance token 与 Display 注册 ID；Display Owner 的原子身份 guard 拒绝新来源或同名重注册的恢复。息屏不接受触摸；唤醒保留仍有效的覆盖，PWR Home 清除覆盖并保持原导航规则。系统启动失败页不提供这个入口。实现与尚未完成的物理验收由 [021](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F021-global-quick-settings%2F%22) 持有。

### Owner 整改候选

Chat 0.1.3 的普通界面与动态导航绑定使用产品语义颜色，并声明 `package.keep_screen_on: true`。该声明经原 Core 包信任路径验证，仅对当前前台 Running 生效；System 不再按 Chat identity 特判。更新 BPK 必须重建精确 immutable allowlist，并从最新设备备份保留更新，不能只刷 App 镜像。

GUI LVGL 的 ImageDecodePolicy 持有 decoder/cache 内部实现；System 通过公共 header 配置缓存预算和 64 KiB workspace，并读取聚合统计。接口在真实 GUI thread guard 下使用；完整 decoder 集合通过检查才安装，重复配置拒绝，释放不覆盖较新的 callback。原 System decoder 回归已移至 GUI Owner 接口的 host tests。

压缩索引图的平面绘制以实际 `palette + stride × height` 的 compact map 计入同一缓存，仍逐行生成 ARGB；完整变换、`use_indexed`、预乘及第三方 decoder 不套用该估算。同一来源的参数不兼容时退休旧 entry 后重开；已打开者各自持有行状态，缓存命中不复用旧 descriptor。`drop` 或立即 `resize` 从查询集合移除 entry，仍被打开者引用的 map 延迟到最后一次 close 才释放。这段短暂存活不属于新增常驻缓存，仍计入场景峰值。预算不含该临时开销，不能把 512 KiB 当作整条绘制链路的总内存上限。 Host 验证范围见 [cache Owner 测试边界](test/host/support/image_cache/README.md)。


产品启动改为 Core 请求与分阶段推进：每次 System Owner tick 在 PWR 后处理一个阶段，GUI 准备以 future 非阻塞等待，成功／失败通过原 hooks 处理。同步阶段内的长 callback 与 GUI parse 仍需独立耗时治理；当前不宣称 250ms 已满足。候选未部署，视觉、性能与启动响应由 [023](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F023-owner-seam-remediation%2F%22) 验收。

Shell Overlay 的呈现仲裁、清理重试与结果交付集中在 CircularShell 私有 `shell_overlay.cpp` implementation；Keyboard 与 Dialog 保留各自绘制。Core 保留请求身份和最终结果裁决，Dialog 自动关闭的呈现计时仍由 Shell 持有。[024](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F024-shell-overlay-presentation%2F%22) 跟踪真实 interface 回归与真机条件；[host adapter 说明](components/shell_circular/test/support/overlay/README.md)记录替换范围与验证限制。

启动响应治理候选使用 Chat 0.1.5 的异步 Agent discovery、网络探测、Agent 配置与 AppData 配置／Coze 私钥读取。锁定 Core 的 `CONFIG_BROOKESIA_SYSTEM_CORE_ENABLE_PROFILE_LOG` 可记录 `App start phase` 的 `owner_ms`，以及原有 GUI prepare 分步骤耗时；诊断开关仅在隔离候选中开启，不以日志代替真实 PWR／顶部下拉测量。剩余同步阶段与 250ms 验收由 [023/04](https://github.com/JiyuShao/ESPocket-Private/issues/138) 持有。

### 离线可靠性测试入口

独立构建可显式传入 `--reliability-fixture <mode>`，在冻结输入前注入生命周期协调或选定故障；普通构建不注入。模式、操作边界和仍需物理证据的限制见 [Reliability fixture](test/device/fixtures/reliability/README.md)。测试候选不得当作普通固件部署，不改设备 NVS 来制造主题故障，也不使用 fresh LittleFS 覆盖用户数据。


### 真实 Core / QuickJS / GUI Host 生命周期

`python3 -B -m unittest -v firmware.test.host.test_real_owner_lifecycle` 使用完整真实 Core、Runtime、QuickJS-ng 0.14.0、GUIInterface、ServiceManager、Storage/HAL 与 Boost.JSON 编译单元，串行 `-j1` 构建独立 native 测试。先按上面的统一 Host 入口运行 `python3 scripts/firmware/prepare_host_dependencies.py`；组件清单和 CHECKSUMS 的固定摘要位于 `test/host/fixtures/real_owner_lifecycle/inputs.lock.json`，crypto 复用现有 Host crypto 锁。检查阶段只读已准备输入，缺失或改变时明确失败，不下载、不跳过。需要 CMake、主机 C/C++23 编译器及系统 zlib。

[生命周期夹具](test/host/fixtures/real_owner_lifecycle/README.md)通过测试专用 bootstrap 装配真实 Core Owner，并调用公开生命周期入口；Core 自己调用 JS entry 与 hooks。检查 Running Instance／activity epoch、正常与抛错停止、`preload_dom` 保留与卸载策略、真实 Promise 和排队旧 GUI action。硬件边界使用上游已交付的 `IBackend` MockBackend；文件 provider 只允许访问本次临时目录。它不证明包安装／签名准入、正式 `System::init` 装配、LVGL 像素、ESP/RTOS、250ms 或物理输入。每次运行打印独立证据目录并保留原始命令、退出、日志及 hash，失败不会覆盖前次 attempt。

## Settings Native App

`firmware/native_apps/settings` owns the product Settings source, resource package, tests and upstream license. Its stable App ID remains `brookesia.general.settings`; `espocket_system` supplies the existing product bridge. Production CMake and resource staging select this Native App, while managed Settings is retained only as a locked upstream regression input.
