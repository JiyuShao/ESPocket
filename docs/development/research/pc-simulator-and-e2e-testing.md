# ESPocket PC 端模拟器与端到端测试调研

调研日期为 2026-11-26。本文基于当前 ESPocket 工作区、工作区可访问的仓库资源，以及 Espressif、LVGL、Wokwi 和 Playwright 的公开一手资料整理。

## 结论

ESPocket 当前没有可以直接启动完整产品固件的 PC 端模拟器。项目已经具备一套可持续使用的无硬件验证基础，包括 Host 组件测试、Host 业务链路、协议模拟、真机 USB Test Adapter、状态快照和 RGB565 截图。它们能够支撑软件逻辑回归和真机合成输入回归，但不能产生完整的 PC 产品画面、桌面端交互或视频证据。

最小可行方案应分成两条互补路径。

- **短期主路径**是保留现有 `scripts/check.py` 和设备测试协议，增加一个 `host-sim` profile。它使用 ESP-Brookesia 的 Linux HAL 或受控替身启动可编译的产品层，提供语义输入、状态等待和确定性帧输出。第一阶段覆盖 Launcher、Shell、App Page、Runtime 生命周期和协议回归。
- **视觉与视频路径**优先采用 ESP-Brookesia Toolkit 的 WASM simulator，把能打包为 `.bpk` 的 GUI App 放入浏览器运行，再用 Playwright 负责输入、状态探针、截图、视频和 trace。它适合 App 级和 GUI 级验证，不能直接替代当前完整 ESP-IDF 产品固件。
- **QEMU 和 Wokwi**应作为补充验证层。QEMU 适合启动、串口、CPU、部分外设和协议 smoke。Wokwi 适合需要云端 ESP 芯片模拟、串口断言和 CI 运行的场景。两者都不能默认承担 ESPocket 实体触摸、面板、音频、功耗、I²C 和实际帧率结论。

对“能否直接用”的判断是，**现有 Host 测试和真机 Test Adapter 可以直接继续使用**，**ESP-Brookesia Linux/WASM HAL、Toolkit simulator、QEMU 和 Wokwi 需要接入层改造或独立 profile**，**完整 ESPocket PC 产品模拟器、统一输入注入协议、确定性 framebuffer 导出和视频证据归档仍需要开发**。

## 当前仓库审计

### 已有能力

| 能力 | 当前证据 | 结论 |
| --- | --- | --- |
| Host 快速检查 | `scripts/check.py:1-11, 67-91` 聚合 Markdown、生命周期 parser、Agent workflow、组件测试、Native App 测试、Runtime App 测试和 `firmware/test/host` | 可直接使用 |
| Host 业务链路 | `docs/development/testing-strategy.md:13-20` 将 Host 业务链路定义为真实生产代码加受控硬件替身，验证启动、暂停、恢复、取消、失败清理和业务结果 | 可直接使用 |
| 协议模拟 | `docs/development/testing-strategy.md:16, 28-34` 明确由 Host transport 验证 Test Driver 和 Test Adapter 的请求、错误、序号、重试、清理和证据生成 | 可直接使用 |
| 真机语义输入 | `scripts/firmware/run_device_tests.py:16-46` 通过 USB Test Adapter 运行导航、Card、Surface、App、Runtime 确认、资源和设置等套件，并保留不可覆盖的 attempt 目录 | 可直接使用 |
| 真机截图 | `scripts/firmware/capture_device_screen.py:15-99` 请求 `screenshot` 和 `screenshot.read`，校验尺寸、capture identity、分块偏移和 SHA-256，再生成 PNG 与 RGB565 原始帧 | 可直接使用 |
| 状态等待 | `docs/development/testing-strategy.md:51-57, 59-60` 要求等待真实状态变化和单调序号，并把清理作为用例结果的一部分 | 可直接复用为 PC driver 契约 |
| 证据边界 | `docs/development/testing-strategy.md:5-20` 与 `docs/design/product/07-developer-mode-testing.md:15-35` 明确区分 Host、合成输入、视觉和物理硬件证据 | 必须保留 |
| 组件测试规模 | 当前 `firmware/test/host` 下有 145 个 `test_*.py` 文件，组件、Native App 和 Runtime App 还各自拥有 `test/` 目录 | 可直接纳入统一 profile |

### 当前产品为什么不能直接变成 PC 模拟器

当前固件入口仍然以真实 ESP-IDF 和板级 HAL 为中心。`firmware/main/idf_component.yml:1-20` 引入 `brookesia_hal_adaptor`、`brookesia_hal_boards`、Display、Device、Wi-Fi、LVGL、System Core、Runtime JS、Audio 和其他 ESP-Brookesia 组件。`firmware/CMakeLists.txt:20-29` 还会对生成后的真实 `brookesia_hal_adaptor` 源文件注入兼容编译选项。`firmware/components/espocket_system/CMakeLists.txt:18-19` 使用 `esp_driver_gpio`、`nvs_flash` 等目标侧依赖，`firmware/components/espocket_imu/CMakeLists.txt:1-6` 使用 `esp_board_manager`、I²C 驱动和硬件计时器，`firmware/components/espocket_test_adapter/CMakeLists.txt:1-11` 使用 USB Serial/JTAG、LVGL 和 ESP LVGL Adapter。

这些依赖表明当前构建可以复用产品层语义，但不能把完整 `firmware/` 工程原样切换成 Linux 或浏览器目标。需要新增 host profile、HAL 选择、目标侧依赖替身、文件系统和 KV 根目录隔离、时钟与任务调度适配，以及显示帧输出边界。

本仓库检索到 QEMU 作为测试策略中的可选启动和协议 smoke，但没有发现 `brookesia_hal_linux`、`brookesia_hal_wasm`、`brookesia simulate`、Wokwi 配置、Xvfb、Playwright 配置或现成视频录制入口。`docs/development/testing-strategy.md:22-45` 仍把 QEMU 限定为可选 smoke，并明确把设备测试和物理验收分开。

### ESPocket-Extentions 仓库

Issue 指定的 `ESPocket-Extentions` 未能在本工作区完成代码审计。工作区仅配置了 `ESPocket-Private` 资源。通过 Multica checkout 请求该仓库时，服务端识别到同名配置但本地 bare clone 未同步，随后远端 HTTPS 在无交互认证环境中返回 `could not read Username`。同名的 `ESPocket-Extensions` 也未被配置。本文没有把该仓库的缺席推断为“没有模拟器实现”，该部分结论保持为未验证。

## 可复用的外部方案

### ESP-Brookesia Linux HAL

ESP-Brookesia 官方提供 `brookesia_hal_linux`，CMake alias 为 `brookesia::hal_linux`。它与真实板级适配处于同一个 HAL 层，向上层注册 system、network、audio、display、storage、power、video 和 Wi-Fi 能力。Linux 后端支持 stub 和 real capability，Display real backend 使用 SDL2，默认可以在没有显示会话或能力不足时回退到 deterministic stub。官方还提供 `host_test`，通过 CMake 和 CTest 构建，默认使用 stub 保持 CI 确定性。

对 ESPocket 的判断是 **可改造复用**。需要新增 host 构建入口和 HAL backend 选择，避免把 `brookesia_hal_adaptor`、板级配置、GPIO、I²C、USB Serial/JTAG 和真实 NVS 直接带入 Linux。产品层能够保持同一套 Owner、Shell、App Page 和 Runtime 语义时，这条路径最适合建立完整产品级 Host 业务链路。

来源 https://docs.espressif.com/projects/esp-brookesia/en/latest/hal/pc_simulation.html

### ESP-Brookesia WASM HAL 与 Toolkit simulator

ESP-Brookesia 官方提供 `brookesia_hal_wasm`，并在 Toolkit 中提供 `brookesia simulate`。Toolkit 文档说明它可以构建、打包、验证、模拟和部署 `.bpk`。`simulate --smoke --duration-ms` 支持 headless smoke，`--resolution` 固定窗口大小，`--no-open` 支持 CI 中只启动本地 HTTP server，`--pid-file` 和 `--stop` 支持进程管理。

对 ESPocket 的判断是 **App 级可以较直接使用，完整固件需要改造**。当前仓库的 Native App 和 Runtime App 需要先定义哪些资源、manifest 和 GUI 能够导出为 `.bpk`。它不能绕过完整 ESP-IDF 产品启动、板级 HAL、实体输入和设备专属服务。

来源 https://docs.espressif.com/projects/esp-brookesia/en/latest/system/toolkit.html

### LVGL PC simulator 与 SDL

LVGL 官方提供 PC simulator 方向，说明可以在 PC 上运行真实 LVGL 应用，并以 SDL 模拟 TFT display 和 touch pad。该方式适合验证 LVGL widget、布局、绘制和输入映射。

对 ESPocket 的判断是 **底层 GUI 复用参考，不能直接承载完整产品**。ESPocket 依赖 ESP-Brookesia GUI、Display Service、Shell、System 和多个 Owner。若只接 LVGL SDL driver，会绕开 ESPocket 的导航、资源、Runtime 和证据边界，因此应作为 Display/GUI backend 的实现参考，而不是独立产品模拟器。

来源 https://lvgl.io/docs/open/9.1/integration/ide/pc-simulator

### ESP-IDF Linux host 与 POSIX FreeRTOS simulator

ESP-IDF 官方支持把应用构建并运行在 Linux host。POSIX/Linux simulator 让 FreeRTOS task 运行在 POSIX thread 上，但官方同时说明组件覆盖不完整、行为可能与芯片目标不同，调度采用 cooperative preemption，tick 粒度和临界区语义也存在差异。官方还把 QEMU 列为另一条路径，并提醒 host 环境和 mock 不能完整代表目标设备。

对 ESPocket 的判断是 **逻辑和调度相关 Host 测试可以复用，完整产品模拟器需要改造**。它适合验证任务生命周期、队列、超时、取消、错误传播和资源清理，不适合直接证明触摸、显示面板、电气时序、低功耗或真实帧率。

来源 https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-guides/host-apps.html

### QEMU

ESP-IDF 稳定文档说明 Espressif 维护带 ESP32 支持的 QEMU fork，可以通过 `idf.py qemu monitor` 启动应用，也可以通过 `idf.py qemu --graphics monitor` 使用 virtual framebuffer。QEMU 支持 CPU、内存和部分外设模拟，并可用于不刷写真实硬件的启动和调试。

对 ESPocket 的判断是 **可直接作为独立 smoke 层评估，无法直接替代产品模拟器**。当前项目已经在测试策略中把 QEMU 限定为启动和协议 smoke。若要覆盖 ESPocket 画面，需要加入 `esp_lcd_qemu_rgb` 兼容显示链路、输入注入和帧导出，仍需验证现有板级 HAL 和组件是否可在 QEMU 目标运行。

来源 https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-guides/tools/qemu.html

### Wokwi

Wokwi 官方文档支持在 GitHub Actions 中运行 ESP32 模拟，并通过 `expect_text`、heap 监控和串口输出来验证固件。官方示例还包含模拟 LCD 截图。Wokwi CLI 能读取 ESP-IDF 构建产物并运行仿真，但需要项目配置和 `WOKWI_CLI_TOKEN`。

对 ESPocket 的判断是 **可改造接入 CI，不能直接使用当前完整工程**。需要建立受支持的 chip、board、display、touch 和 peripheral model，配置 `wokwi.toml` 或等效入口，并将 Test Adapter 或串口命令映射到 Wokwi 的控制方式。云端运行、token 管理和显示模型会增加 CI 依赖，适合在 Host 和 QEMU smoke 稳定后再引入。

来源 https://docs.wokwi.com/wokwi-ci/github-actions

### Playwright 截图和视频

Playwright 官方测试配置支持 `screenshot`、`video` 和 `trace`。截图可以设置为每次测试或只在失败时生成，视频和 trace 可以按重试策略保留。它适合包裹浏览器中的 WASM simulator，并把视觉证据放进统一的测试结果目录。

对 ESPocket 的判断是 **浏览器模拟器的截图和视频层可以直接复用，产品状态探针仍需开发**。Playwright 不知道 ESPocket 的 Surface、App ID、Page ID、`canBack` 或 `backPending`，因此必须由 WASM simulator 暴露稳定的语义 probe，或通过页面内测试桥返回这些状态。

来源 https://playwright.dev/docs/test-use-options

## 分级判断

| 目标 | 直接使用 | 改造复用 | 从零开发或补齐 |
| --- | --- | --- | --- |
| 软件状态、Owner 生命周期、错误清理 | `scripts/check.py`、145 个 Host 测试、组件测试 | 增加 `host-sim` profile 的选择和报告归档 | 统一 Host 状态 probe 适配器 |
| Test Driver 协议行为 | `firmware/test/host` 协议模拟和现有 USB 契约 | 为 host simulator 增加 in-process transport | PC 端输入到产品状态的桥接实现 |
| 完整 ESPocket Linux 运行 | 无现成入口 | ESP-Brookesia Linux HAL、stub/SDL backend、ESP-IDF Linux target | host profile、依赖切换、产品启动适配、帧导出 |
| GUI App 浏览器预览 | ESP-Brookesia Toolkit 的 `brookesia simulate` | 把可打包 App 接入 `.bpk` 和 WASM HAL | ESPocket 产品状态 probe 与自动化桥 |
| LVGL 布局与触摸坐标 | LVGL PC simulator 思路 | SDL display/touch backend | 与 ESPocket Shell 和 Owner 语义的整合 |
| ESP32 CPU、启动和部分外设 | QEMU 命令和 virtual framebuffer | QEMU 目标配置、显示组件和控制入口 | ESPocket 板级 HAL、输入和证据适配 |
| 云端硬件和串口 smoke | Wokwi CI action | Wokwi board、display、touch 和 token 配置 | 当前产品模型与 Test Adapter 映射 |
| 截图、视频、trace | Playwright 录制能力 | WASM simulator 页面和 probe 接口 | 证据命名、状态关联和归档策略 |
| 真机物理验收 | 现有设备测试、截图和受管设备流程 | 将 PC 结果作为前置筛选 | 触摸芯片、PWR GPIO、面板、音频、I²C、Wi-Fi、功耗和真实帧率仍需真机 |

## 推荐的最小可行架构

```text
ESPocket source
    |
    +-- host profile
    |     +-- ESP-Brookesia Linux HAL
    |     +-- deterministic stub backends
    |     +-- in-process Test Driver transport
    |     +-- semantic snapshot + framebuffer export
    |
    +-- app profile
    |     +-- .bpk packaging
    |     +-- brookesia simulate / WASM
    |     +-- Playwright input + probe + screenshot + video + trace
    |
    +-- smoke profile
    |     +-- QEMU for startup / serial / selected peripherals
    |     +-- Wokwi CI for cloud hardware scenarios when model exists
    |
    +-- device profile
          +-- existing USB Test Adapter
          +-- real device screenshot and immutable attempt report
```

### 构建

新增明确的 `host-sim` 配置，不改变默认设备构建。第一阶段只选择可以在 Linux host 编译的产品边界，使用同一份业务源代码和资源输入，替换真实板级适配和目标专属驱动。构建产物应同时记录源码 commit、ESP-Brookesia 版本、ESP-IDF 版本、profile、backend 和资源 identity。

### 启动

Host simulator 应提供一次性启动命令和可探测的 ready 状态。启动过程写出版本、能力集合、分辨率、backend 和初始 snapshot。默认使用 stub backend，SDL2 窗口只作为本地交互调试选项。CI 使用无窗口模式，避免依赖开发机显示会话。

### 输入注入

沿用当前 Test Adapter 的产品语义边界，只开放合成触摸、语义 PWR、snapshot、截图和 release。Host transport 直接调用同一个 Owner interface 或经过受控 IPC，不复制 Shell、Navigator 或 App Page 规则。每条输入序列显式结束 touch，失败和超时都执行 release。

### 状态等待

snapshot 必须提供单调序号、Home Space Surface、显示状态、前台 App ID、Page ID、`canBack`、`backPending` 和 `inputBusy`。Driver 等待状态和序号变化，不用固定 sleep 或日志文案作为唯一断言。报告把 `host-synthetic-input`、`visual`、`qemu-smoke`、`wokwi-simulated-hardware` 和 `physical-input` 分开保存。

### 截图

Linux 路径优先从确定性 framebuffer 或 SDL surface 导出 PNG，并同时保存原始像素、宽高、像素格式、frame identity 和 SHA-256。WASM 路径使用 Playwright 截取固定 resolution 的 canvas 或页面区域，同时保存 browser trace。截图只证明模拟器输出的渲染像素，不证明实体面板亮度、触摸电气和实际光学效果。

### 视频

视频只作为浏览器 WASM 路径的诊断和交互证据，使用 Playwright 的 video 和 trace 配置，并绑定测试 attempt、源码 commit、包 identity 和状态快照。Linux SDL 路径在第一阶段只保存关键帧和失败现场，避免先引入平台相关的桌面录屏依赖。若后续确实需要完整桌面视频，再单独评估 FFmpeg 或 CI 虚拟显示方案。

### CI

CI 阶段按成本和证据强度递进。

1. `host` 执行 Markdown、组件、Host 业务链路和协议模拟。
2. `host-sim` 执行 Linux HAL stub、语义输入、状态等待和确定性帧 golden test。
3. `wasm-e2e` 打包 `.bpk`，运行 `brookesia simulate --smoke` 或固定端口服务，再用 Playwright 做 GUI 测试、截图和视频。
4. `qemu-smoke` 只执行明确列出的启动、串口和选定外设场景。
5. `wokwi` 仅对已建模的芯片和外设运行，token 使用 CI secret，结果标记为 simulated hardware。
6. `device` 继续使用受管设备和现有 USB Test Adapter。
7. `release` 汇总所有层级，并保留物理验收待办，不把模拟结果升级为硬件通过。

## 物理硬件无法被 PC 模拟完全替代的部分

- 电容触摸控制器的噪声、采样、坐标校准、手指面积和边缘行为。
- PWR GPIO、复位、背光、电源时序和电池状态。
- 面板实际亮度、色彩、响应时间、撕裂、反射、可视角度和触摸与显示的机械配合。
- 音频 codec、扬声器、麦克风、回声路径、增益、失真和声学环境。
- I²C、SPI、IMU、摄像头、USB、Wi-Fi、BLE 的总线时序、射频环境和掉线行为。
- PSRAM、Flash、DMA、cache、任务抢占、热量、功耗、低电压和长时间运行特征。
- 实际帧率、VSync、面板刷新链路和资源加载峰值。

这些边界与项目已有分层测试策略一致。Host、合成输入和视觉证据必须继续带限制字段，只有物理硬件验收才能承担实体触摸、GPIO、显示、音频、I²C、Wi-Fi、功耗和实际帧率结论。

## 实施优先级

### P0

1. 建立 `host-sim` 构建 profile，先让一个最小 System、Shell、Launcher 和单个 App 在 Linux stub backend 中启动。
2. 复用现有 snapshot 字段和 release 语义，增加 in-process transport 与 host report。
3. 输出确定性 framebuffer 和 PNG golden test，记录像素格式与 SHA-256。
4. 把 host-sim 作为 `scripts/check.py` 的显式可选入口，默认仍不连接设备、不刷写、不清 NVS。

### P1

1. 选出可打包为 `.bpk` 的 GUI App，接入 `brookesia simulate --smoke`。
2. 增加 WASM semantic probe，并用 Playwright 实现输入、状态等待、失败截图、视频和 trace。
3. 对 Launcher、App Root、Detail、Back、PWR Home 和息屏恢复建立跨 Linux/WASM 的最小场景矩阵。

### P2

1. 为 QEMU 选定一组启动和协议 smoke，验证 virtual framebuffer 是否能承载需要的显示路径。
2. 对确实需要芯片和外设语义的场景评估 Wokwi 配置与成本，先从串口和 heap 检查开始。
3. 将所有模拟器报告接入不可变 evidence index，与现有 device attempt 报告使用相同的 commit、profile、identity、限制和清理字段。

### 不建议作为首步的工作

直接把整个 ESPocket 固件迁移到 SDL、Qt 或 QEMU 上会同时引入 HAL、驱动、构建、输入、资源和证据边界变化，难以区分产品逻辑回归与模拟器缺陷。先建立 Linux stub 的窄产品切片，再扩展 WASM 视觉路径和 QEMU/Wokwi smoke，能够保留现有真机验收边界并降低一次性改造范围。

## 验证记录

本次仓库检查使用了以下只读命令和检索。

```text
rg --files
rg -n -i '(simulator|emulator|host.?run|desktop|SDL|Qt|virtual display|Xvfb|screenshot|screen.?shot|record|capture|QEMU|Wokwi|LVGL|ESP-Brookesia|headless|input injection|test harness)' firmware docs scripts .github
python3 - <<'PY'
from pathlib import Path
print(len(list(Path('firmware/test/host').glob('test_*.py'))))
PY
```

未执行完整 `python3 scripts/check.py`，因为本次交付是调研文档，且当前工作区没有为新模拟器增加代码入口。文档修改后应执行项目要求的 Markdown 检查。
