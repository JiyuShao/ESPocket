# Host 依赖审计与交付基线

## 结论

当前仓库没有 `espocket_sim`、`firmware/host/` 或 Host Product Composition 启动入口。Host 工作应先建立平台 seam，再扩展正式产品组合；不能把现有局部 fixture 的通过结果宣称为完整 GUI 产品启动。

审计范围覆盖当前 Host 设计直接会触及的时间、调度、存储、输入、电源、显示、USB、音频、IMU 和板级 HAL。源码依据为当前 `firmware/components/*/CMakeLists.txt`、生产 translation unit 及已有 Host fixture；本文件记录的是实施前基线，不表示替换已经完成。

## 依赖矩阵

| 能力 | 当前直接依赖与生产入口 | Host Platform 替代方案 | 必须替换 / 可复用边界 | 主要风险 | 最小验证 |
| --- | --- | --- | --- | --- | --- |
| 时间、timer、deadline | `esp_timer_get_time()` 分布在 System、Circular Shell、Test Adapter、IMU、音频效果和导航路径；例如 `espocket_system/src/system_power.cpp`、`shell_circular/src/shell_overlay.cpp` | `HostClock`，提供单调时间、可推进虚拟时间和 timer/deadline 调度 | 必须替换全局时间读取 seam；System、Shell、Navigator 的业务规则保持复用 | 墙上时间与虚拟时间混用会导致息屏、Runtime deadline、输入过期和动画不稳定 | `input_tick` 后验证目标 snapshot、`observationSeq` 和 deadline；禁止固定 sleep 判定完成 |
| FreeRTOS、任务和同步 | `espocket_system`、`espocket_test_adapter`、`runtime_render_probe` 使用 task、queue、semaphore；System CMake 直接要求 `freertos` | POSIX 线程/队列/条件变量，或 Host scheduler；HostClock 驱动可控 tick | 任务语义和 Owner 生命周期可复用；ESP-IDF task/capability API、stack/PSRAM 统计必须在 Host 适配 | 调度顺序、优先级、阻塞和停止清理不同，可能隐藏竞态 | 启动、输入、release、stop 重复执行；验证所有任务退出、队列清空和清理失败留痕 |
| 存储、NVS、AppData | System、Card/Runtime 存储及 `developer_mode_nvs.cpp` 使用 NVS/Storage；`espocket_system/CMakeLists.txt` 要求 `nvs_flash` | 每个 attempt 独立根目录：`storage/nvs`、`runtime`、`appdata`、`cache` | 必须替换 NVS/板级持久化 transport；产品的准入、包身份和状态规则复用 | 读写真实用户目录、跨 attempt 污染或成功覆盖失败证据 | 两次 attempt 隔离运行；检查路径拒绝根目录外访问、失败目录保留、release 后缓存清理 |
| USB / Test Protocol | `espocket_test_adapter` 的 USB frame、interaction adapter 和 screenshot 传输；设备正式操作名为 `stimulus.powerShort`、`stimulus.touch`、`snapshot`、`screenshot`、`screenshot.read`、`release` | `espocket_sim` stdin/stdout JSONL；stderr 仅日志 | Host 复用操作语义和错误分类；USB Serial/JTAG、开发者模式 NVS 和断连检测属于 Device 边界 | 把 Host 控制项 `input_tick` 混进设备协议，或把 ACK 当作业务完成 | hello 能力协商、请求/响应 ID 匹配、错误码、busy/release/stop；最终以 snapshot 状态断言 |
| 触摸、输入 | `system_test_input.cpp`、`touch_input_sequence.cpp` 将轨迹送入 Display/Shell 正式入口 | `HostTouch` 注入像素坐标轨迹、取消和显式 release | 必须替换输入来源；不能复制 Shell 导航或直接操作私有控件 | 坐标越界、轨迹调度挤压、清理失败造成残留输入 | 466×466 坐标校验；tap/swipe、取消、超时、重复 release；`inputBusy=false` 只能作为清理条件，不能单独判业务 PASS |
| 电源、熄屏、唤醒 | `system_power.cpp`、`power_key_monitor.cpp`、Display 状态和 Shell Home 逻辑 | `HostPower` 提供语义 `power_short`、固定电量/充电状态和 wake/screen-off | 复用 System 的 PWR/Home/Display 状态规则；GPIO、按键 task 和电气链路不进入 Host | Host 直接改 display flag 会绕过真实 Owner；电源与输入竞态难复现 | PWR 只经公开协议进入 System；验证 off→wake、Home、清理和旧 token 不再作用 |
| Display Service、LVGL、framebuffer | `system_display.cpp`、`display_screenshot.cpp`、`runtime_render_probe.cpp`；CMake 要求 Display、LVGL、`esp_lvgl_adapter` | `HostDisplay` + 466×466 RGB565 buffer；headless 后端，SDL 作为本地可选后端 | 必须替换设备 display/backlight/flush；System、Circular Shell、Native/Runtime GUI 和 LVGL 绘制尽量复用 | partial flush、锁、冻结读取、色彩格式或尺寸不一致会产生假截图 | 冻结 capture 后读取完整字节数，校验 RGB565、SHA-256、`frameRevision`；冻结期间后续画面不得修改 capture |
| USB 外的板级 HAL、backlight、GPIO、SPI/I²C | `system.cpp`、`system_display.cpp` 和 `espocket_imu/src/board_source.cpp` 依赖 `brookesia_hal_adaptor`、`esp_board_periph`、GPIO/I²C | Host platform capability objects；不支持项返回 `unsupported` | 板级 HAL、GPIO、I²C bus、面板光学和电源真实行为必须替换或明确不实现；产品状态 Owner 保持复用 | 伪造硬件能力会把 Host 结果误报 Physical Acceptance | hello 明确 capabilities；未支持能力不得静默成功；Host 结果标注 `Host` 或 `rendered-frame` |
| 音频 | `espocket_app_effects` 和 System 使用 Brookesia audio service、`esp_timer`；部分 Native App 依赖 audio device | `HostAudio` 记录播放、停止、音量、mute；默认不输出真实声音 | 替换音频设备与 codec/I²S；应用音频事件和停止清理可复用 | 阻塞、异步回调和静音状态影响生命周期；Host 不能证明声学结果 | 记录事件顺序、重复 stop、stop 清理；物理声学保持 `NOT_APPLICABLE` |
| IMU / 传感器 | `espocket_imu/src/board_source.cpp` 使用 QMI8658、I²C 和 `esp_timer` | `HostImu` 返回固定姿态、注入样本或 `unsupported` | 替换 QMI8658/I²C/采样 timestamp；传感器消费逻辑可单独复用 | 注入样本不能证明传感器、电气或校准 | 固定样本与释放生命周期；不支持时能力协商失败，不伪造设备通过 |
| Runtime、包和资源 | System CMake 组装真实 Runtime/Native 资源并执行包准入；Host fixture 可复用 Core/Runtime translation unit | attempt-scoped package/resource root，显式 package identity | 复用 Core admission、Running Instance 和 cleanup；不能从 fixture 推断完整 System/App 组合已启动 | 包、资源、存储和运行实例身份混淆；失败被后续成功覆盖 | 合法/非法包、重复 stop、清理失败和独立 attempt；报告关联 package、instance、scenario |

## `real_owner_lifecycle` 的证明边界

已有 `firmware/test/host/fixtures/real_owner_lifecycle` 是有价值的局部基线：它编译完整、未抽取的 Brookesia production translation units，保留真实 ServiceManager、Core lifecycle、HostBridge、Runtime、QuickJS、GUI Runtime/datastore 和 native scheduler task groups；只把文件 transport 和 GUI hardware boundary 替换为 fixture。它能证明：

- Core 入口、`on_start`/`on_stop`、Running Instance identity 与 activity epoch；
- 正常停止、抛异常停止、旧 Promise/callback 失效和 GUI action 隔离；
- `preload_dom` 的保留/重新加载行为，以及 attempt 目录内文件访问边界。

它不能证明：

- `System::init`、完整 Watch Face/Circular Shell/Launcher/Native/Runtime 产品组合能够启动；
- LVGL/ESP Display Service、466×466 framebuffer、冻结截图、PNG/RGB565 或 SDL/headless 后端；
- 真实 Test Protocol transport、HostClock、触摸/PWR、电源状态、USB 断连、NVS、音频、IMU、板级 HAL；
- 真实 package admission、完整资源 staging、物理触摸/GPIO、面板光学、声学、功耗或产品候选发布。

因此它应作为 Host 实施的 production-translation-unit 复用证据，而不是 `espocket_sim` 启动通过证据。Phase 1 必须新增独立 CMake 入口和端到端报告，不能把该 fixture 改名为产品模拟器。

## 交付拆分与依赖

1. **0A：契约**（ESPO-16）先冻结正式 Test Protocol 操作名、字段、时间推进和 revision 来源，并抽取 Host/Device 共用的场景语义。
2. **0B：本审计**（ESPO-13）完成依赖矩阵、fixture 边界、设计图和生成物清理；本阶段不新增业务启动代码。
3. **1：Headless Host**（ESPO-15）在 0A/0B 完成后建立 `firmware/host/CMakeLists.txt`、`espocket_sim` 和最小平台替身。
4. **2+：Native Hello、Runtime Hello、渲染/CI**（ESPO-18、ESPO-14、ESPO-17）按父 Issue 阶段依赖推进，不在本阶段预先实现。

目标分支保持当前任务分支 `agent/developer/espo-13`；后续实现应从该交付继续，并以 `develop` 为合并目标。当前仓库不需要新增外部依赖：优先使用已有 CMake、POSIX/标准库、LVGL 和 Brookesia 依赖；是否引入 SDL 应在 ESPO-15/17 根据构建环境确认。

## 风险等级与验证计划

初步风险为 **L2**（跨 Owner 生命周期、协议、资源和 Host 构建）；当变更进入显示、触摸、音频、IMU、板级 HAL 或调度性能时升级为 **L3**。每个后续阶段至少保留：

- 静态：`python3 scripts/docs/check.py --diagrams`、Markdown 检查和依赖/资源 allowlist；
- Host：启动、虚拟时间、输入、snapshot、screenshot、release、stop 和失败清理；
- 协议：能力协商、字段映射、busy/invalid_state/unsupported、序号和证据 attempt；
- 证据：每次运行新建 attempt，保留失败日志、最终 snapshot、frame/hash 和 cleanup 结果；Host/rendered-frame 不能升级为 Physical Acceptance。

## 当前 Markdown 基线问题

在本工作区运行 `python3 scripts/docs/check.py --markdown` 的失败不是本次 Host 文档新增：

- `.claude/skills/multica-platform/**` 和根 `CLAUDE.md` 属于运行时注入的 Agent 文档；其中 `mention://...` 是平台语法，不是仓库内 Markdown 目标，且若未纳入文档索引会触发 discoverability 检查。后续应由检查器排除运行时目录，或由平台文档单独提供检查入口。
- `docs/design/architecture/04-boot-lifecycle.md`、`05-navigation-runtime.md`、`07-ai-native.md`、`08-interaction-test-seam.md` 仍指向未检出的 `firmware/managed_components/...` 上游源码。后续应在依赖准备或文档重构时更新为可复现 code anchor；本阶段不伪造这些上游文件。

本文件和新增 Host 设计内容只引用当前存在的仓库文件；该基线不能作为 Host 文档通过的替代。`--diagrams` 是本阶段的独立验收门禁，必须单独通过。
