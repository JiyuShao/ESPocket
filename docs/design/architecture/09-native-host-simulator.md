# 09 — 原生 Host 模拟器

## 目的

定义一个复用真实 ESPocket 产品代码的原生 PC Host 模拟器。它运行 System、Circular Shell、Native App 和 Runtime App，接受 Test Protocol 语义输入，输出真实 LVGL framebuffer、snapshot、PNG、RGB565 和不可变 Evidence Attempt。

## 支撑的产品要求

- [DEV-001–DEV-006](../product/07-developer-mode-testing.md)
- [APP-021–APP-028](../product/04-app-contract.md)
- [INT-004、INT-007、INT-018、INT-022–INT-025](../product/03-interaction-model.md)
- [ADR-0025](../../adr/0025-layered-testing-and-evidence.md)

## 结构

![ESPocket 原生 Host 模拟器架构](assets/native-host-simulator.svg)

Host Supervisor 通过 JSONL transport 驱动 `espocket_sim`。模拟器组合真实 System、Circular Shell、Native App 和 Runtime App，再把设备能力请求交给 Host Platform。Display 输出进入真实 LVGL framebuffer，FrameCapture 从 framebuffer 生成截图和 Evidence Attempt。

## 产品组合

Host 只新增启动和平台接入。以下行为必须来自真实产品代码：

- Watch Face
- Home Space
- Launcher
- Card
- Quick Settings
- App Root 和 Detail
- Back 和 Home
- Display State
- Native App Running Instance
- Runtime App Running Instance
- Runtime package admission
- Owner snapshot
- release 和清理

Host 不建立第二套 System、Navigator、Runtime Manager、包格式或 App 生命周期管理器。

## Host Platform

Host Platform 是设备平台实现的 PC 对应边界。

| Module | Host 责任 |
|---|---|
| `HostDisplay` | 466×466 RGB565 framebuffer、LVGL 输出、SDL 窗口 |
| `HostTouch` | 单点、轨迹、多点、取消和坐标映射 |
| `HostPower` | PWR、熄屏、唤醒、电量和充电状态 |
| `HostClock` | 单调时间、虚拟时间、timer 和 deadline |
| `HostStorage` | 独立 attempt Storage、NVS、AppData、Runtime 和 cache |
| `HostImu` | 固定姿态、注入样本和关闭状态 |
| `HostAudio` | 播放、停止、音量和 mute 观察记录 |
| `HostNetwork` | 固定成功、失败、超时和格式错误 fixture |

未实现能力必须通过 `unsupported` 明确报告。

## 架构不变量

| ID | Invariant |
|---|---|
| HST-001 | Host 和 Device 使用同一套产品代码。 |
| HST-002 | Host 硬件替身只位于 Host Platform。 |
| HST-003 | Test Driver 只发送正式产品语义输入。 |
| HST-004 | Host Storage 绑定到单次 Evidence Attempt。 |
| HST-005 | 无窗口测试使用可推进的 HostClock。 |
| HST-006 | framebuffer、产品状态和对外 observation 的版本字段分别维护。 |
| HST-007 | Screenshot 从真实 LVGL framebuffer 冻结并读取。 |
| HST-008 | Host 证据带有明确限制，不能证明 Physical Acceptance。 |
| HST-009 | 清理失败使 Evidence Attempt 失败。 |

## 任务与时间

Host 使用 POSIX 线程承载产品任务，使用 `HostClock` 统一时间读取。无窗口模式中的 `input_tick` 推进虚拟时间，并执行待处理任务和 LVGL timer。SDL 模式可以使用墙上时间。

涉及测试行为的产品时间读取必须经过可注入的时间 seam。Phase 0 需要审计并收敛直接使用 `esp_timer_get_time()` 的代码。

## 显示和截图

```text
HostDisplay
    -> HostFrameBuffer
        -> FrameCapture
            -> RGB565 raw
            -> PNG
            -> SHA-256
```

固定显示参数为：

```text
width: 466
height: 466
pixel_format: RGB565
```

截图必须关联：

- `observationSeq`
- `stateRevision`
- `frameRevision`
- `captureId`
- width、height、pixel format
- byte length
- SHA-256

## AI Native

Exposure Decision：Test Protocol、Host Platform 和截图能力属于开发与测试基础设施，不注册为 Assistant Capability。Assistant 继续通过正式 System 和 Owner 语义运行。

## Code Anchors

- [现有 Host fixture](../../../firmware/test/host/fixtures/real_owner_lifecycle/CMakeLists.txt)
- [Test Protocol](../../../firmware/components/espocket_test_adapter/include/espocket/test_protocol.hpp)
- [Test Adapter](../../../firmware/components/espocket_test_adapter/include/espocket/interaction_test_adapter.hpp)
- [System](../../../firmware/components/espocket_system/include/espocket/system.hpp)
- [Circular Shell](../../../firmware/components/shell_circular/include/espocket/circular_shell.hpp)
- [Host 相关测试](../../../firmware/test/host)

## 非目标

- 把完整 ESP-IDF Linux target 作为当前主线。
- 复制 System、Shell、Navigator 或 Runtime Manager。
- 用 Host 结果替代 Physical Acceptance。
- 通过测试协议执行任意 App 私有操作。
