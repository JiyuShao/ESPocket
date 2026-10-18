# ESP32 开源设置页调研与复用决策 — 2026-10-17

## 调研范围与证据规则

目标是回答“直接采用市面上的开源设置页，还是在 ESPocket 现有 Settings 上继续加功能”。只比较第一方仓库、README、许可证和官方文档；不把第三方教程或截图当作行为证据。外部项目的链接指向其维护者拥有的仓库/文档和可定位的源文件目录，采用前仍应按目标 commit 复核许可证和功能。ESPocket 本地部分以锁定的 `brookesia_app_settings` 0.8.3 源码为准。

本次项目分成三种形态：

1. **设备内原生菜单**：Meshtastic、Bruce、LilyGO T-Watch 示例。这类项目直接控制 LVGL/LovyanGFX 和板级驱动。
2. **浏览器设置页**：Tasmota、WLED。设置逻辑和界面主要通过 HTTP 发送给手机/桌面浏览器。
3. **可嵌入 UI/系统组件**：LVGL 和 ESP-Brookesia。它们提供控件或完整的设置 App，而不是某个具体产品的设置数据模型。

说明：当前执行环境无法解析外部 GitHub DNS，因此没有声称外部仓库的最新 commit、分支内容或构建结果；表格中的外部事实按本地只读 clone 的固定 commit 和官方仓库入口记录，正式引入前仍需在联网环境重新核对目标版本、LICENSE 和文件路径。ESP-Brookesia 的版本、提交和行为由本地锁定源码核对。

### 本地复核版本

以下 commit 是本次只读 clone 的证据锚点；固定链接只用于复核，不表示推荐直接合并这些仓库的代码。

| 项目 | 复核 commit | 关键源码/许可证固定链接 |
|---|---|---|
| Meshtastic firmware | `fad52bba0db68aff926aa02a55f4d2c4989f68dd` | [`src/graphics`](https://github.com/meshtastic/firmware/tree/fad52bba0db68aff926aa02a55f4d2c4989f68dd/src/graphics) · [`LICENSE`](https://github.com/meshtastic/firmware/blob/fad52bba0db68aff926aa02a55f4d2c4989f68dd/LICENSE) |
| Tasmota | `6776e2ea9a5e1ddda389efe9fe2b678a35844092` | [`xdrv_01_9_webserver.ino`](https://github.com/arendst/Tasmota/blob/6776e2ea9a5e1ddda389efe9fe2b678a35844092/tasmota/tasmota_xdrv_driver/xdrv_01_9_webserver.ino) · [`LICENSE.txt`](https://github.com/arendst/Tasmota/blob/6776e2ea9a5e1ddda389efe9fe2b678a35844092/LICENSE.txt) |
| WLED | `4a4e93d56212293f4c337f6923ed02aacd1e7fe6` | [`settings_wifi.htm`](https://github.com/Aircoookie/WLED/blob/4a4e93d56212293f4c337f6923ed02aacd1e7fe6/wled00/data/settings_wifi.htm) · [`settings_sec.htm`](https://github.com/Aircoookie/WLED/blob/4a4e93d56212293f4c337f6923ed02aacd1e7fe6/wled00/data/settings_sec.htm) · [`LICENSE`](https://github.com/Aircoookie/WLED/blob/4a4e93d56212293f4c337f6923ed02aacd1e7fe6/LICENSE) |
| Bruce | `a59213f3ec6cd302fa32c2042b2700c9c24d991a` | [`ConfigMenu.cpp`](https://github.com/pr3y/Bruce/blob/a59213f3ec6cd302fa32c2042b2700c9c24d991a/src/core/menu_items/ConfigMenu.cpp) · [`LICENSE`](https://github.com/pr3y/Bruce/blob/a59213f3ec6cd302fa32c2042b2700c9c24d991a/LICENSE) |

## 项目对照

| 项目 | 设置能力与 UI 形态 | 许可证（以官方仓库为准） | 对 ESPocket 的可复用性 | 适配成本与主要风险 |
|---|---|---|---|---|
| [Meshtastic firmware](https://github.com/meshtastic/firmware) | 设备内菜单与配置模型围绕 LoRa Mesh：无线/频道、设备、位置、蓝牙/网络、功耗和显示等。官方文档同时说明可通过设备菜单、CLI 和 Web/客户端配置；原生菜单入口在仓库 [`src/graphics`](https://github.com/meshtastic/firmware/tree/master/src/graphics)，浏览器端另有官方 [Meshtastic Web Client](https://github.com/meshtastic/web)。 | [GPL-3.0](https://github.com/meshtastic/firmware/blob/master/LICENSE) | 可借鉴“设置按设备能力分组”和配置字段分层；UI 代码和 LoRa 配置模型与 ESPocket 没有共同 Owner，不能直接嵌入。Meshtastic Web Client 是 TypeScript 浏览器应用，通过 BLE/串口/TCP/HTTP transport 与节点通信，也不属于 LVGL Native App。 | **高**。需要从 Arduino/板级图形循环或浏览器 transport 改到 Brookesia App contract，并清理 LoRa 专属页面；GPL 衍生和分发义务需要法务确认。 |
| [Tasmota](https://github.com/arendst/Tasmota) | 典型 Web 设置页：Wi-Fi、MQTT、日志、模块/模板、定时器、其他系统选项和固件升级。后端路由与页面生成在 [`tasmota/tasmota_xdrv_driver/xdrv_01_9_webserver.ino`](https://github.com/arendst/Tasmota/blob/development/tasmota/tasmota_xdrv_driver/xdrv_01_9_webserver.ino)，压缩后的页面资源在 [`tasmota/html_compressed`](https://github.com/arendst/Tasmota/tree/development/tasmota/html_compressed)。 | [GPL-3.0](https://github.com/arendst/Tasmota/blob/development/LICENSE.txt) | 能借鉴设置项覆盖面、分组和“保存/重启”语义；浏览器 HTML 和 Tasmota 命令模型不能直接成为 LVGL 页面。 | **高**。需要保留 HTTP/WebSocket 服务器或重写全部控件/事件；配置持久化、模块模板与 ESPocket Service/Owner 不匹配。 |
| [WLED](https://github.com/Aircoookie/WLED) | 浏览器设置分成 WiFi、LED Preferences、Sync Interfaces、Time & Macros、Security & Updates、Configs、DMX 等标签；官方文档以 Web UI 为主，页面资源在 [`wled00/data`](https://github.com/Aircoookie/WLED/tree/main/wled00/data)，设置处理在 [`wled00`](https://github.com/Aircoookie/WLED/tree/main/wled00)。 | [EUPL-1.2 or later](https://github.com/Aircoookie/WLED/blob/main/LICENSE) | 可借鉴分标签的高级设置与配置导入/导出信息架构，但设置项绑定 LED/UDP/DMX 领域，不能直接复用业务代码；EUPL 条款需在引入代码前做合规审查。 | **中到高**。许可证和 Web UI 都增加引入成本；要把表单改成圆屏触摸控件，并重写 Wi-Fi/同步/更新逻辑与 ESPocket Services 对接。 |
| [Bruce firmware](https://github.com/pr3y/Bruce) | 面向 M5Stack、LilyGO、CYD 等多板的设备内工具菜单，覆盖 Wi-Fi、Bluetooth、IR、RFID/NFC、GPIO/SD 等硬件能力；其 README 与 `src` 目录展示的是功能驱动的菜单式固件，而非通用设置组件。 | [AGPL-3.0](https://github.com/pr3y/Bruce/blob/main/LICENSE) | 可借鉴“按硬件能力显示菜单”和开发者工具分组；板级输入、无线驱动和应用生命周期与 ESPocket 不同。 | **高**。需要重做 App 生命周期、屏幕布局、持久化和权限边界；AGPL 衍生风险与快速变化的多板适配矩阵增加维护成本。 |
| [LilyGO TTGO_TWatch_Library](https://github.com/Xinyuan-LilyGO/TTGO_TWatch_Library) | 官方 T-Watch 库提供 LVGL/触摸/RTC/电源等手表硬件示例和 Watch UI；它是板级库和示例集合，并没有跨产品的设置数据服务。入口见仓库的 [`examples`](https://github.com/Xinyuan-LilyGO/TTGO_TWatch_Library/tree/master/examples) 与 [`src`](https://github.com/Xinyuan-LilyGO/TTGO_TWatch_Library/tree/master/src)。 | [MIT（以仓库 LICENSE 为准）](https://github.com/Xinyuan-LilyGO/TTGO_TWatch_Library/blob/master/LICENSE) | 可借鉴小圆屏控件密度、触摸和电源设置呈现；没有可直接移入 ESPocket 的页面/服务契约。 | **中**（仅借鉴 UI），**高**（直接移植）。T-Watch 的驱动、坐标与事件循环需改接 ESPocket HAL/Brookesia；应先确认具体 Watch 版本与许可证。 |
| [LVGL](https://github.com/lvgl/lvgl) | MIT 许可的嵌入式 GUI 工具包；`lv_menu`、`lv_list`、`lv_switch`、`lv_slider`、`lv_dropdown` 等控件可拼出设置树，官方文档列出控件 API。它不提供 Wi-Fi/音频/时区等设置业务和持久化。 | [MIT](https://github.com/lvgl/lvgl/blob/master/LICENCE.txt) | **高（控件层）**。ESPocket 已使用 Brookesia 的 LVGL backend，可复用控件概念和样式，不应再引入第二个导航/状态事实源。 | **低到中**。直接使用控件成本低；若绕过 Brookesia 自建页面，则必须重新实现 Page/Back、主题、生命周期和测试。 |
| [ESP-Brookesia](https://github.com/espressif/esp-brookesia) `brookesia_app_settings` | 面向 System Core/Super 的原生 Settings App；资源是 JSON Screen/Template/Flow，C++ action 连接 Wi-Fi、显示、声音、SNTP、存储等 Service。官方设置 App 文档见 [Programming Guide](https://docs.espressif.com/projects/esp-brookesia/en/latest/app/settings.html)。 | [Apache-2.0](https://github.com/espressif/esp-brookesia/blob/master/LICENSE)；本地组件 `0.8.3` 另有 [`license.txt`](../../../firmware/managed_components/espressif__brookesia_app_settings/license.txt) | **最高**。与 ESPocket 的 System Core、GUI backend、Service 和圆屏 App contract 相同，是唯一可直接沿用当前导航/主题/生命周期的候选。 | **低到中**（复用已有页面）；**中到高**（新增大页面）。0.8.3 没有公开自定义 page/section 注册 API，应保持官方 Settings 的导航 Owner；需要大量产品页时创建 ESPocket 自有 Settings App 或先推动上游扩展。 |

## 与 ESPocket 当前实现的差异

本地锁定组件是 `brookesia_app_settings` 0.8.3，manifest 记录上游提交 `01939b5e58fd50d18339b1c35fb74c4e808962c7`；许可证为 Apache-2.0。资源和行为可以从以下文件复核：

- [`idf_component.yml`](../../../firmware/managed_components/espressif__brookesia_app_settings/idf_component.yml) 声明 `0.8.*` 的 System Core、Wi-Fi、Storage、Device、SNTP 依赖。
- [`settings_home.json`](../../../firmware/managed_components/espressif__brookesia_app_settings/package/res/screens/settings_home.json) 和 [`more.json`](../../../firmware/managed_components/espressif__brookesia_app_settings/package/res/screens/more.json) 提供设备、Wi-Fi、声音、显示、语言和时区入口。
- [`settings_app.cpp`](../../../firmware/managed_components/espressif__brookesia_app_settings/src/settings_app.cpp) 注册 screen flow、动作和官方 Back 处理；Wi-Fi 扫描/连接、亮度、音量、静音、语言、时区和 Debug 观察均由该 App 及其 Service 完成。
- [`settings_app.hpp`](../../../firmware/managed_components/espressif__brookesia_app_settings/include/brookesia/app_settings/settings_app.hpp) 将 `SettingsApp` 声明为 `final`，页面状态、服务绑定和刷新函数均为 private；0.8.3 没有公开的“注册自定义设置页/section”接口。新增大页面不能通过 ESPocket Adapter 隐式注入。
- [ADR-0012](../../../docs/adr/0012-official-settings-keeps-its-navigation-owner.md) 明确 ESPocket 只读取官方 Settings 的真实 Screen Flow 并把 Back 委托给 Settings，不复制第二套页面栈；managed component 是生成依赖，不应直接改文件。

这意味着外部项目的功能列表可以作为需求输入，但其页面、配置模型和持久化实现都不能直接替换 ESPocket 当前事实源。Tasmota/WLED 的浏览器设置尤其不适合拿来当圆屏 Native App；Meshtastic 的 GPL 与 Bruce 的 AGPL 固件则同时有领域耦合和衍生分发义务。

## 复用决策

### 推荐：继续扩展现有 ESP-Brookesia Settings

第一阶段继续使用官方 Settings 的根页面和导航 Owner，补齐其已有页面所需的真实 Owner 与 Service；同时向上游提出需要的扩展点，或为超出 0.8.3 公开接口的页面建立产品自有 App。不要直接修改 `managed_components`。优先级建议：

1. **设备与电源**：息屏超时、亮度、充电/电池状态、重启、恢复出厂；状态由 Display/Power/Storage Owner 提供。
2. **连接**：在现有 Wi-Fi 之外增加 SoftAP 配网入口和 BLE 配对/已配对设备；不要复制 Tasmota/WLED 的 HTTP 配置页。
3. **系统与存储**：设备名称、固件/硬件版本、容量、文件策略、语言和时区。
4. **开发者选项**：把现有 Debug 入口变成明确的开发者模式，并保留与生产设置隔离的可见性规则。

每个页面都应通过 Brookesia Service 或 ESPocket 的真实 Owner 读写状态；不能把控件文字当作状态缓存，也不能在 ESPocket 适配层再建立导航栈。

### 何时考虑自有 Settings App

当产品需要圆屏专属信息架构、跨多个自有 Service 的事务（例如配网向导、恢复出厂确认、BLE 配对流程），而官方 0.8.3 没有公开 JSON/Action 扩展点承载时，创建 ESPocket 自有 Settings App。它仍复用 Brookesia GUI/LVGL、主题和 System Core App contract，保留原官方 Settings 作为升级参考；ADR-0012 已将“深度定制时再比较自有 App”列为允许路径。另一条路径是先向 ESP-Brookesia 上游提交可维护的 Settings 扩展点，待版本锁定后再接入。

### 不建议直接采用的候选

- **Tasmota/WLED**：浏览器 UI 与 ESPocket 的设备内 Native UI 不同；可以借鉴分类和完成/重启语义，不能搬页面。
- **Meshtastic/Bruce**：功能和驱动强绑定产品领域，GPL/AGPL 许可会把复用成本推高；可借鉴能力分组和开发者选项的组织方式。
- **LilyGO T-Watch 示例**：适合参考圆屏密度与触摸反馈，缺少可复用的设置服务和导航契约。
- **只用 LVGL 自建页面**：控件可复用，但会绕过 Brookesia App contract；除非明确决定承担第二套导航/生命周期，否则不采用。

## 结论

ESPocket 目前最优路线是“**保留官方 ESP-Brookesia Settings 作为基础，先补齐已有能力；需要新增大页面时创建 ESPocket 自有 Settings App（或先推动上游扩展点）**”，同时吸收外部项目的信息架构并逐项接入真实 Owner。外部开源项目里只有 ESP-Brookesia 与现有系统的生命周期、GUI backend 和 Service 边界相同；其余项目适合作为功能清单和交互参考。不要移植一个完整的 Tasmota、WLED、Meshtastic 或 Bruce 页面。

## 来源索引

- Meshtastic: [firmware README](https://github.com/meshtastic/firmware), [configuration docs](https://meshtastic.org/docs/configuration/), [graphics source](https://github.com/meshtastic/firmware/tree/master/src/graphics), [GPL-3.0](https://github.com/meshtastic/firmware/blob/master/LICENSE)
- Tasmota: [repository](https://github.com/arendst/Tasmota), [web server source](https://github.com/arendst/Tasmota/blob/development/tasmota/tasmota_xdrv_driver/xdrv_01_9_webserver.ino), [compressed HTML](https://github.com/arendst/Tasmota/tree/development/tasmota/html_compressed), [GPL-3.0](https://github.com/arendst/Tasmota/blob/development/LICENSE.txt)
- WLED: [repository](https://github.com/Aircoookie/WLED), [web UI docs](https://kno.wled.ge/interfaces/web/), [data pages](https://github.com/Aircoookie/WLED/tree/main/wled00/data), [EUPL-1.2](https://github.com/Aircoookie/WLED/blob/main/LICENSE)
- Bruce: [repository and README](https://github.com/pr3y/Bruce), [source](https://github.com/pr3y/Bruce/tree/main/src), [AGPL-3.0](https://github.com/pr3y/Bruce/blob/main/LICENSE)
- LilyGO T-Watch: [library](https://github.com/Xinyuan-LilyGO/TTGO_TWatch_Library), [examples](https://github.com/Xinyuan-LilyGO/TTGO_TWatch_Library/tree/master/examples), [source](https://github.com/Xinyuan-LilyGO/TTGO_TWatch_Library/tree/master/src), [LICENSE](https://github.com/Xinyuan-LilyGO/TTGO_TWatch_Library/blob/master/LICENSE)
- LVGL: [widgets docs](https://docs.lvgl.io/master/widgets/index.html), [menu source](https://github.com/lvgl/lvgl/tree/master/src/widgets/menu), [MIT](https://github.com/lvgl/lvgl/blob/master/LICENCE.txt)
- ESP-Brookesia: [Settings README](https://github.com/espressif/esp-brookesia/tree/master/app/brookesia_app_settings), [Settings guide](https://docs.espressif.com/projects/esp-brookesia/en/latest/app/settings.html), [Apache-2.0](https://github.com/espressif/esp-brookesia/blob/master/LICENSE)
