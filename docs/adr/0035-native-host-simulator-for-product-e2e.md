# ADR-0035: 使用原生 Host 产品组合承载 PC 端到端测试

- Status: `accepted`
- Recorded: 2026-12-03
- Origin: 用户确认 The-Badge 风格 Host 模拟器设计

## Context

ESPocket 需要在无设备环境中运行真实 System、Circular Shell、Native App 和 Runtime App，验证启动、输入、导航、生命周期、GUI 输出、截图和清理。

当前 Host fixture 已经可以组合真实 Brookesia 生产代码，但还没有正式的 PC 产品运行入口。完整 ESP-IDF Linux target 会把板级 HAL、目标驱动、NVS、USB、音频、传感器和调度差异同时带入主线，范围大于当前 GUI 与产品流程测试的需求。

The-Badge 已经验证了另一条路线。产品 UI 与 App 代码通过窄硬件边界复用，实体设备和 PC 分别提供平台实现，PC 端拥有独立构建入口、原生模拟器、截图和回归检查。

## Decision

ESPocket 采用 The-Badge 风格的原生 Host 产品组合，新增 `firmware/host/` 和 `espocket_sim`。

Host Platform 负责 Display、Touch、Storage、Clock、Power、IMU、Audio 和 Network 的受控实现。Host 复用真实 System、Shell、Native App、Runtime App、Brookesia System Core、GUI、主题、字体和产品资源。

Host 使用独立 CMake 构建和 Python 启动入口。`espocket_sim` 支持无窗口 framebuffer 模式和 SDL 本地调试模式。测试通过标准输入输出上的 JSONL transport 发送现有 Test Protocol 语义，截图通过分块读取返回 RGB565，并同时保存 PNG。

第一条产品链路固定使用 Watch Face、Launcher、`espocket.app.hello` 和 `espocket.app.hello_runtime`。Linux 是 CI 像素基线，macOS 提供本地 SDL 调试，Windows 后续接入。

## Invariants

| ID | 不变量 |
|---|---|
| HOST-001 | Host 与 Device 复用同一套产品 System、Shell、App 和 Runtime 代码。 |
| HOST-002 | 平台差异只能通过 Host Platform 或 Device Platform 进入产品组合。 |
| HOST-003 | Host 测试只能使用正式 Test Protocol 语义，不能直接修改导航栈或调用 App 私有方法。 |
| HOST-004 | Host 使用独立 attempt Storage，不读取或修改开发机真实用户目录。 |
| HOST-005 | 时间、输入、存储、资源和 framebuffer 在无窗口测试中必须可控且可重复。 |
| HOST-006 | `observationSeq`、`stateRevision`、`frameRevision` 和 `captureId` 必须保持独立。 |
| HOST-007 | 截图必须来自真实 LVGL Host framebuffer，不能由测试代码重新绘制。 |
| HOST-008 | Host 结果只能标记为 Host 或 rendered-frame 证据，不能升级为 Physical Acceptance。 |
| HOST-009 | 失败 attempt 不得被后续成功覆盖，重试必须创建新的 attempt。 |
| HOST-010 | Test Protocol 不注册为 Assistant Capability。 |

## Alternatives rejected

- **完整 ESP-IDF Linux target 作为主线**：保留为未来 Linux 产品目标或 ESP-IDF 组件专项验证，不承担当前 PC 产品流程主线。
- **继续扩展临时 Host fixture**：fixture 适合组件和局部生命周期证明，不能替代正式产品运行入口。
- **为 Host 重写 System 或导航逻辑**：会产生第二套产品行为，破坏 Native 与 Runtime 共享 System Core 契约。

## Consequences

- 需要新增 Host Platform、Host 构建入口、进程 transport、framebuffer 和证据归档。
- 需要逐步收敛产品代码中直接依赖 `esp_timer`、目标 FreeRTOS、USB、NVS、GPIO 和板级 HAL 的位置。
- Host 可以快速验证软件产品流程和 GUI 输出，真实触摸、电源、面板、音频、网络、功耗和芯片时序仍由真机验收承担。
- 现有 `firmware/test/host`、设备 Test Adapter 和六层测试模型继续有效。

## Related decisions

- [ADR-0001](0001-espocket-is-a-product-layer-over-brookesia.md)
- [ADR-0003](0003-native-and-runtime-share-the-system-core-contract.md)
- [ADR-0025](0025-layered-testing-and-evidence.md)
- [Host 模拟器规范](../development/host-simulator-spec.md)
