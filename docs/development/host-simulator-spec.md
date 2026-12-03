# 原生 Host 模拟器规范

## 状态

设计已确认，代码尚未实现。本文是 `espocket_sim` 的实施规范，实施范围、Issue、状态和验收结果以 GitHub Issue 与 Pull Request 为准。

## 1. 范围

第一版必须运行以下真实产品组合：

```text
Watch Face
Launcher
Native App: espocket.app.hello
Runtime App: espocket.app.hello_runtime
```

第一条完整场景为：

```text
启动
  -> Watch Face
  -> Launcher
  -> Native Hello
  -> 点击按钮
  -> Detail Page
  -> Back
  -> Home
  -> Runtime Hello
  -> Home
  -> release
  -> stop
```

## 2. 目标

- 在 Linux CI 中无窗口运行真实 ESPocket 产品代码。
- 在 macOS 中打开 SDL 窗口进行本地调试。
- 通过正式 Test Protocol 语义注入 Touch、PWR 和时间推进。
- 读取真实 System、Shell、Native App 和 Runtime App snapshot。
- 捕获真实 LVGL framebuffer。
- 生成 PNG、RGB565、SHA-256 和不可变 Evidence Attempt。
- 复用同一套产品场景到 Host 和设备 Transport。

## 3. 非目标

- 把完整 ESP-IDF 工程迁移成 Linux 产品。
- 在 Host 中证明实体触摸、电源 GPIO、面板光学、音频声学、Wi-Fi、BLE、功耗和芯片时序。
- 为 Host 复制一套产品导航或 App 生命周期。
- 连接真实网络或开发机真实用户 Storage。

## 4. 构建契约

Host 构建必须拥有独立入口：

```text
firmware/host/CMakeLists.txt
scripts/firmware/build_host_sim.py
scripts/firmware/run_host_sim.py
```

目标名为：

```text
espocket_sim
```

建议命令：

```bash
python3 scripts/firmware/build_host_sim.py \
  --profile product \
  --build-dir build/host-sim
```

```bash
python3 scripts/firmware/run_host_sim.py \
  --profile product \
  --headless \
  --attempt-dir /private/tmp/espocket-host-attempt
```

```bash
python3 scripts/firmware/run_host_sim.py \
  --profile product \
  --sdl
```

构建产物必须记录：

- 源码 commit
- Host profile
- 编译器 identity
- ESP-Brookesia 版本
- LVGL 版本
- 产品资源 identity
- Runtime 包 identity
- Host backend

## 5. 进程契约

`espocket_sim` 是单一原生进程，支持两种模式：

| 模式 | 用途 |
|---|---|
| `headless` | CI、回归测试、截图和证据生成 |
| `sdl` | 本地窗口调试和人工观察 |

标准输入和标准输出只承载 JSONL。普通日志写入标准错误。

Host 进程由 `HostSupervisor` 管理：

- 创建 attempt 目录
- 启动进程
- 等待 `ready`
- 发送命令
- 处理响应超时
- 保存 stdout 和 stderr
- 发送 `release`
- 停止进程
- 写入最终报告

## 6. Host Platform 契约

建议接口：

```cpp
class HostPlatform {
public:
    HostClock& clock();
    HostStorage& storage();
    HostDisplay& display();
    HostTouch& touch();
    HostPower& power();
    HostImu& imu();
    HostAudio& audio();
    HostNetwork& network();
};
```

### 6.1 Display

必须提供：

- 466×466 framebuffer
- RGB565 输出
- LVGL 绘制
- headless 后端
- SDL 后端
- 当前 frame revision
- 冻结截图

### 6.2 Touch

HostTouch 必须通过正式协议操作 `stimulus.touch` 支持：

- tap
- swipe
- 多点轨迹
- 显式 release
- 取消
- 坐标范围校验

测试坐标使用产品像素坐标 `0..465`。

### 6.3 Power

必须支持：

- 正式协议操作 `stimulus.powerShort`
- screen off
- wake
- Home
- 固定电量
- 固定充电状态

### 6.4 Clock

无窗口模式必须支持虚拟时间：

```json
{"id": 12, "op": "input_tick", "advance_ms": 80}
```

HostClock 负责 timer、deadline、息屏、Runtime 和异步 Owner 时间。

### 6.5 Storage

每次执行绑定一个 attempt 根目录：

```text
attempt/storage/nvs
attempt/storage/runtime
attempt/storage/appdata
attempt/storage/cache
```

不得读取或写入开发机真实用户目录。

### 6.6 IMU、Audio 和 Network

第一版使用确定性替身：

- IMU 返回固定姿态或注入样本。
- Audio 记录播放、停止、音量和 mute 事件。
- Network 使用固定成功、失败、超时和格式错误 fixture。

不支持能力返回 `unsupported`。

## 7. Protocol v1

Host Transport 复用设备 Test Protocol 的正式操作语义。除下表明确标注的 Host-only extension 外，Host 和 Device 必须使用相同的操作名和参数语义。

| 操作 | 范围 | 目的 |
|---|---|---|
| `hello` | Host + Device | 返回版本、identity、分辨率和 capabilities |
| `snapshot` | Host + Device | 读取产品状态 |
| `stimulus.touch` | Host + Device | 注入正式触摸序列 |
| `stimulus.powerShort` | Host + Device | 注入语义 PWR 短按 |
| `input_tick` | **Host-only extension** | 推进 HostClock 并执行待处理任务；不加入设备 Test Protocol capabilities，也不改变 Device 操作名 |
| `screenshot` | Host + Device（按 capabilities） | 创建冻结截图 |
| `screenshot.read` | Host + Device（按 capabilities） | 分块读取 RGB565 |
| `release` | Host + Device | 清除输入和截图资源 |
| `stop` | Host process lifecycle | 停止模拟器；不是设备导航语义 |

正式触摸和 PWR 操作必须分别保持为 `stimulus.touch` 与 `stimulus.powerShort`。Host 场景调用 `input_tick` 时，必须将其记录为 Host transport 控制步骤，不得把它转发为设备命令或要求 Device Supervisor 实现该操作。

请求格式：

```json
{"id": 1, "op": "hello"}
```

响应必须包含：

```json
{
  "id": 1,
  "ok": true,
  "operation": "hello"
}
```

错误至少区分：

```text
developer_mode_off
bad_request
unsupported
busy
invalid_state
timeout
internal
```

Host 测试可以默认开启开发者能力，但协议版本、能力协商和错误语义必须保持一致。

## 8. Snapshot 契约

Host 的 transport 证据字段采用 snake_case；Device Test Protocol 当前正式 snapshot 字段保持既有 camelCase。两者是同一 Owner 语义的明确映射，不是两套导航契约：

| Host transport / evidence | Device Test Protocol | 含义 |
|---|---|---|
| `observation_seq` | `seq` | 对外观察序号 |
| `state_revision` | （当前未提供） | 产品状态提交版本；Host 证据字段，不能伪造为 Device 字段 |
| `frame_revision` | （当前未提供） | framebuffer 提交版本；Host 证据字段，不能伪造为 Device 字段 |
| `surface` | `surface` | 当前 Shell Surface |
| `display_state` | `display` | 显示开关状态；Host 使用字符串 `on`/`off`，Device 使用 boolean |
| `foreground_app_id` | `foregroundAppId` | 当前前台 App |
| `page_id` | `pageId` | 当前 App Page |
| `can_back` | `canBack` | 当前是否允许 Back |
| `back_pending` | `backPending` | Back 是否等待 App 结果 |
| `input_busy` | `inputBusy` | 输入或 System 操作是否仍占用资源 |
| `navigation_available` | `navigationAvailable` | 导航能力是否真实接入 |

`state_revision` 和 `frame_revision` 是 Host 证据层字段；Device 当前只提供 `seq` 以及现有状态字段，不应为了名称对称而虚构对应的 Device 字段。

Host JSON 示例：

```json
{
  "observation_seq": 14,
  "state_revision": 9,
  "frame_revision": 12,
  "surface": "watch_face",
  "display_state": "on",
  "foreground_app_id": "",
  "page_id": "",
  "can_back": false,
  "back_pending": false,
  "input_busy": false,
  "navigation_available": true
}
```

字段来源和兼容规则：

- `observation_seq` 是 Host 对外观察序号；在 Device 侧对应既有 `seq`，不会把 Host 的 `state_revision` 或 `frame_revision` 映射成设备字段。
- Host Runner 只在 Host transport 中使用 snake_case；Device Supervisor 保持设备返回的 camelCase 原样，场景语义层通过映射访问同一字段含义。
- `display_state` 的 `on`/`off` 映射到 Device 的 `display: true`/`false`；其余字符串、布尔值和 identity 字段按上表一一映射。
- 兼容旧快照时，Host 适配层可读取 Device camelCase 字段后生成 snake_case 证据，但不得同时定义第二套导航状态。

Snapshot 至少包含：

```json
{
  "observation_seq": 14,
  "state_revision": 9,
  "frame_revision": 12,
  "surface": "watch_face",
  "display_state": "on",
  "foreground_app_id": "",
  "page_id": "",
  "can_back": false,
  "back_pending": false,
  "input_busy": false
}
```

字段含义：

| 字段 | 含义 |
|---|---|
| `observation_seq` | 对外观察序号 |
| `state_revision` | 产品状态提交版本 |
| `frame_revision` | framebuffer 提交版本 |
| `surface` | 当前 Shell Surface |
| `foreground_app_id` | 当前前台 App |
| `page_id` | 当前 App Page |
| `can_back` | 当前是否允许 Back |
| `back_pending` | Back 是否等待 App 结果 |
| `input_busy` | 输入或 System 操作是否仍占用资源 |

测试必须等待目标状态和序号变化。输入响应成功本身不能作为业务 PASS。

## 9. Screenshot 契约

截图参数固定为：

```text
width: 466
height: 466
pixel_format: rgb565
```

截图流程：

```text
screenshot begin
  -> freeze framebuffer
  -> return capture_id
  -> screenshot.read by offset
  -> verify byte length
  -> verify SHA-256
  -> save PNG and raw RGB565
```

截图必须记录：

- `capture_id`
- `state_revision`
- `frame_revision`
- width
- height
- pixel format
- byte length
- SHA-256

冻结期间 framebuffer 不得被后续画面修改。

## 10. 测试 Runner 契约

测试代码拆成：

```text
InteractionClient
  共享协议和场景语义

HostSupervisor
  Host 进程生命周期

DeviceSupervisor
  设备 lease、烧录、USB 和恢复
```

场景不直接访问 C++ 对象，也不复制导航逻辑。

第一批场景：

```text
firmware/test/host_sim/scenarios/
  hello_native.json
  hello_runtime.json
  navigation_back_home.json
  screen_off_resume.json
```

## 11. Evidence Attempt

每次执行生成新目录：

```text
attempt/
  attempt.json
  command.jsonl
  stdout.log
  stderr.log
  snapshot.initial.json
  snapshot.final.json
  frames/
    frame-000001.rgb565
    frame-000001.png
  report.json
```

`report.json` 必须包含：

- 源码 commit
- 构建 identity
- profile
- backend
- capabilities
- 测试场景
- 每个命令结果
- snapshot 变化
- frame 变化
- 截图哈希
- 清理结果
- PASS、FAIL、NOT_RUN、BLOCKED 或 NOT_APPLICABLE
- 可证明范围
- 证据限制

清理失败使 attempt 失败。后续重试生成新的 attempt。

## 12. Golden Screenshot

Linux CI 保存稳定页面的 RGB565 golden 和 SHA-256：

- Watch Face
- Launcher
- Native Hello Root
- Native Hello Detail
- Runtime Hello Root

语义 snapshot 负责产品状态断言。截图负责稳定页面视觉断言、失败现场和 GUI 输出证据。动画页面保存关键帧，不要求每个时刻逐像素一致。

## 13. 实施阶段

### Phase 0

- 审计产品对 `esp_timer`、FreeRTOS、Display、Storage、Power、IMU、Audio、USB 和 Network 的依赖。
- 定义 Host Platform、HostClock、HostStorage 和 FrameCapture。
- 固定 Host 可编译源文件清单。
- 保留现有 Host fixture 作为基线。

### Phase 1

- 生成 `espocket_sim`。
- 启动 Watch Face。
- 打开 Launcher。
- 运行 Native Hello。
- 支持 Touch、PWR、Back、Home、snapshot、截图和 release。

### Phase 2

- 接入 Runtime Hello。
- 记录 Runtime package identity。
- 验证加载、显示、Home、停止和资源清理。

### Phase 3

- 接入无窗口 CI。
- 接入 SDL 本地窗口。
- 接入 Python Runner。
- 接入 Evidence Attempt。
- 接入稳定页面 golden。
- 接入 `scripts/check.py` Host profile。

## 14. 验收条件

第一版必须满足：

- CMake 生成 `espocket_sim`。
- Watch Face 可以启动。
- Launcher 可以打开。
- Native Hello 流程通过。
- Runtime Hello 流程通过。
- JSONL 可以发送全部 Protocol v1 操作。
- Snapshot 序号单调递增。
- Frame revision 和 capture identity 一致。
- Screenshot 可以分块读取并通过 SHA-256 校验。
- PNG 和 RGB565 同时生成。
- Storage 不污染开发机真实目录。
- Linux CI 可以无窗口运行。
- macOS 可以打开 SDL 窗口。
- 失败保留日志、snapshot 和截图。
- release 失败时 attempt 失败。

## 15. 估算

| 阶段 | 粗略估算 |
|---|---:|
| Phase 0 | 1 至 2 周 |
| Phase 1 | 2 至 4 周 |
| Phase 2 | 1 至 2 周 |
| Phase 3 | 1 至 2 周 |
| 合计 | 5 至 10 周 |

该估算用于比较方向，实际执行以依赖审计和 Issue 验收为准。

## 16. 证据限制

Host 可以证明软件产品流程、GUI 输出、状态转换、Native/Runtime 生命周期、Test Protocol 和清理。

Host 不能证明实体触摸电气行为、PWR GPIO、LCD 光学效果、真实音频声学、Wi-Fi/BLE 射频、功耗、I²C 时序、PSRAM/DMA/Cache 行为和物理帧率。

Host 证据必须标记为 Host 或 rendered-frame。Physical Acceptance 继续由真实设备和受管设备流程承担。
