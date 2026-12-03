# The-Badge PC 模拟器核查

核查日期为 2026-12-02。本文核对 `curisama/The-Badge` 的公开源码，并将其模拟器模式与 ESPocket 当前的 Host 业务链路、ESP-Brookesia 依赖和分层测试策略进行比较。

## 结论

The-Badge 已经实现了一个可以在 Linux、macOS 和 Windows 上构建的 PC 模拟器。它复用大部分 UI 与应用代码，通过 `port.h` 把硬件能力集中到一个窄的适配边界，再分别提供实体设备实现和 PC 实现。

它证明的路线是共享产品代码、Host 适配层、原生模拟器和浏览器控制界面的组合。它没有把完整 ESP-IDF 固件原样改造成 Linux target，也没有因此失去产品级 GUI 开发和回归验证价值。

对 ESPocket 的直接结论是，前面“没有可以在 PC 上启动完整产品的模拟器”的表述过于绝对。准确说法是，ESPocket 当前仓库还没有已经打通的完整 PC 产品模拟器，但 The-Badge 证明了这条实现路线可行。ESPocket 应优先采用 The-Badge 的结构思想，结合现有 Host 业务链路和 ESP-Brookesia 的 HAL/Service seam，逐步补齐 GUI、截图和浏览器控制。

## The-Badge 已经具备的能力

| 能力 | 公开源码证据 | 判断 |
| --- | --- | --- |
| PC 原生构建 | `sim/build.py` 使用主机 C 编译器编译共享 UI 源码 | 已实现 |
| 实体设备与 PC 共享代码 | `main/port.h` 声明硬件边界，`port_esp.c` 与 `sim/port_sim.c` 分别实现 | 已实现 |
| PC 侧显示输出 | 模拟器启动后输出 PNG，并通过管道向服务端提供 RGB565 帧 | 已实现 |
| GUI 操作 | `sim/server.py` 提供 Canvas、WebSocket、触摸事件、Home、Wake、Boot 和帧接口 | 已实现 |
| 受控硬件替身 | PC 实现提供文件 KV、虚拟时钟、虚拟电池、虚拟 IMU 和声音记录 | 已实现 |
| CI 构建 | GitHub Actions 同时构建固件和模拟器 | 已实现 |
| 回归检查 | `tools/regress.sh` 检查历史缺陷对应的源码语义 | 已实现 |

相关源码见 [The-Badge README](https://github.com/curisama/The-Badge/blob/main/README.md)、[port.h](https://github.com/curisama/The-Badge/blob/main/main/port.h)、[sim/port_sim.c](https://github.com/curisama/The-Badge/blob/main/sim/port_sim.c)、[sim/build.py](https://github.com/curisama/The-Badge/blob/main/sim/build.py)、[sim/server.py](https://github.com/curisama/The-Badge/blob/main/sim/server.py) 和 [GitHub Actions workflow](https://github.com/curisama/The-Badge/blob/main/.github/workflows/build.yml)。

## 它是不是端到端测试

它具备端到端运行链路的一部分。

```text
浏览器 Canvas 或 HTTP/WebSocket 输入
    -> sim/server.py
    -> badge_sim 子进程
    -> 共享 UI 与应用代码
    -> PC 硬件替身和 LVGL
    -> PNG 或 RGB565 帧
```

这条链路可以验证一次输入经过模拟器进入共享产品代码后产生的画面和行为，因此属于模拟器范围内的端到端链路。

仓库当前没有证据表明它已经使用 Playwright 或 Selenium 对浏览器页面做完整用户旅程自动化。`tools/regress.sh` 主要是源码语义回归检查，CI 主要证明固件和模拟器可以构建并运行回归命令。更准确的称呼是模拟器驱动的回归测试，浏览器级 GUI E2E 仍然可以继续补上。

## 它与完整 ESP-IDF Linux target 的区别

The-Badge 的模拟器属于 Host 产品组合模式。

```text
共享产品与 UI 代码
    + port_esp.c     -> ESP32 设备
    + port_sim.c     -> Linux/macOS/Windows Host
```

`sim/build.py` 会排除板级启动、显示初始化、USB 和部分 Flash 录音文件，再把共享代码与 `port_sim.c` 一起编译。这样可以把产品行为和画面跑起来，同时把不适合 Host 的硬件路径保留给设备构建。

完整 ESP-IDF Linux target 的目标则是让更多原有 ESP-IDF 工程、组件和任务直接参与 Linux 构建。它会带来更高的固件相似度，也会把板级 HAL、目标驱动、NVS、USB、音频、传感器和调度差异一起带入 Host 迁移范围。

因此 The-Badge 并没有证明完整 Linux target 是必要的。它证明了对于产品 GUI 和用户流程，先建立清晰的 Host 适配边界通常更划算。

## 对 ESPocket 的对应关系

ESPocket 已经比从零开始更接近这条路线。现有 `firmware/test/host/fixtures/real_owner_lifecycle/CMakeLists.txt` 已经直接编译并组合多个真实 Brookesia 生产 translation unit，覆盖 `runtime_js`、`gui_interface`、`hal_interface`、`service_storage` 和 `system_core`。这说明真实产品层可以在 Host 上重新组合运行。

ESPocket 需要补的是更清晰的 Host 产品入口和显示输入边界。当前产品代码仍直接依赖 `brookesia_hal_adaptor`、Display Service、Audio Service、FreeRTOS、板级 IMU、GPIO、NVS、USB Serial/JTAG 和真实设备测试适配器。它不像 The-Badge 那样只有一个较窄的 `port.h`，因此不能简单复制一个 `port_sim.c` 就完成模拟器。

推荐的 ESPocket 结构如下。

```text
真实 ESPocket System、Circular Shell、Native App、Runtime App
    |
    +-- ESP-Brookesia 防腐层与产品适配接口
           |
           +-- Device backend
           |     真实 Display、Touch、Audio、IMU、Power、Storage、Wi-Fi
           |
           +-- Host backend
                 LVGL SDL 或无窗口 framebuffer
                 确定性 Touch、PWR、Clock、Storage、IMU、Audio、Network 替身
                 snapshot、截图和 release 协议
```

这里的 Host backend 是 The-Badge `port_sim.c` 的对应物，但实现位置应优先放在 ESP-Brookesia HAL、Service 和现有 Test Adapter 的边界上。ESPocket 不应重新创造第二套 System Core、Runtime Manager 或包格式。

## 对测试方向的调整

### 第一阶段

把现有 Host 业务链路扩展成一个可启动的 `host-sim` 产品进程。它先使用无窗口或确定性 framebuffer 后端，覆盖 Watch Face、Launcher、Card、App Page、Home、Back、PWR、Native App 和 Runtime App 生命周期。测试通过现有产品语义输入、snapshot 和 release 契约驱动。

### 第二阶段

接入 LVGL SDL 或等效 Host Display backend，输出固定分辨率的 PNG 和原始像素帧。此阶段加入 GUI 触摸坐标、关键帧、失败截图和必要的本地窗口调试。

### 第三阶段

增加 The-Badge 风格的浏览器控制层。用 WebSocket 或 Unix Socket 传递触摸、Home、Wake 和 PWR 输入，用 Canvas 展示 framebuffer，再由 Playwright 补充截图、视频和 trace。浏览器层应调用已有产品语义输入和 snapshot，不应复制导航规则。

QEMU、Wokwi 和真实设备继续承担各自的芯片、外设和物理验收边界。Host 模拟器的截图和 GUI 结果不能升级为真实面板、触摸电气、音频、Wi-Fi、功耗或实际帧率通过。

## 成本判断

以下是基于当前仓库证据的粗略工程估算，用于比较方向，不能当成排期承诺。

| 方向 | 初始可运行结果 | 完整覆盖成本 | 适合 ESPocket 当前目标 |
| --- | --- | --- | --- |
| The-Badge 风格 Host 产品组合 | 约 2 到 4 周完成一个最小产品切片 | 约 5 到 10 周，取决于 Audio、Assistant、Runtime 和资源覆盖 | 高 |
| 完整 ESP-IDF Linux target | 约 3 到 6 周完成最小启动验证 | 约 8 到 16 周以上，取决于目标组件适配 | 中低 |
| WASM App simulator | 约 1 到 3 周接入一个可打包 App | 不能覆盖完整 ESPocket System | 适合 App GUI 补充 |

The-Badge 的存在降低了 Host 产品组合方向的技术不确定性，但 ESPocket 的组件数量和产品层复杂度更高。上表没有把真机物理验收成本算入，因为任何一个 PC 方向都不能替代那部分工作。

## 最终建议

ESPocket 推荐选择 **The-Badge 风格的 Host 产品组合**，并将其正式化为 `host-sim` profile。

完整 ESP-IDF Linux target 保留为两个专项用途。一个是未来确实要把 Linux 作为正式产品平台时的产品目标，另一个是验证 ESP-IDF 组件和任务调度集成的专项 smoke。它不适合作为当前 GUI 和用户流程端到端测试的第一主线。

当前最重要的设计任务是定义 Host backend 的边界、启动入口、确定性时钟与存储、framebuffer 输出、GUI 输入桥、snapshot 关联和证据目录。The-Badge 已经把这条路线的最小形态展示出来，ESPocket 需要把它提升为适配 Brookesia System Core、Native App、Runtime App 和现有 Evidence Attempt 契约的版本。

## 核查来源

- [The-Badge README](https://github.com/curisama/The-Badge/blob/main/README.md)
- [共享硬件接口 `main/port.h`](https://github.com/curisama/The-Badge/blob/main/main/port.h)
- [PC 硬件替身 `sim/port_sim.c`](https://github.com/curisama/The-Badge/blob/main/sim/port_sim.c)
- [PC 构建入口 `sim/build.py`](https://github.com/curisama/The-Badge/blob/main/sim/build.py)
- [浏览器控制服务 `sim/server.py`](https://github.com/curisama/The-Badge/blob/main/sim/server.py)
- [历史缺陷回归检查 `tools/regress.sh`](https://github.com/curisama/The-Badge/blob/main/tools/regress.sh)
- [固件与模拟器 CI `.github/workflows/build.yml`](https://github.com/curisama/The-Badge/blob/main/.github/workflows/build.yml)
- [ESPocket Host fixture](../../../firmware/test/host/fixtures/real_owner_lifecycle/CMakeLists.txt)
- [ESPocket 分层测试策略](../testing-strategy.md)
