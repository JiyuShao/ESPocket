# ESPocket

**面向 ESP 系列轻量智能设备的应用平台。**

[![Host checks](https://github.com/JiyuShao/ESPocket/actions/workflows/host-check.yml/badge.svg)](https://github.com/JiyuShao/ESPocket/actions/workflows/host-check.yml)
[![Firmware build](https://github.com/JiyuShao/ESPocket/actions/workflows/firmware-build.yml/badge.svg)](https://github.com/JiyuShao/ESPocket/actions/workflows/firmware-build.yml)
[![项目代码：Apache-2.0](https://img.shields.io/badge/project_code-Apache--2.0-blue.svg)](LICENSE)

[English](README.md) · **简体中文**

ESPocket 将表盘、系统导航、应用和设备服务整合到小型触摸设备上。你可以用 C++ 或 JavaScript 开发应用，让它们出现在同一个 Launcher 中，共享一致的 Home、Back、暂停与唤醒行为。

项目基于 [ESP-Brookesia](https://github.com/espressif/esp-brookesia)：ESPocket 负责产品体验与系统装配，Brookesia 提供应用框架、Runtime、GUI、Service 和硬件抽象。首个实现是面向 Waveshare ESP32-S3-Touch-AMOLED-1.75C 的 **Circular Shell**。

**开发状态：** V0.x 正在持续开发，硬件适配、应用行为和真机验收以[Matt/GitHub Issues](https://github.com/JiyuShao/ESPocket-Private/issues)为准。部分内置应用与表盘素材的再发行权尚未确认，公开源码包或固件前请阅读[第三方来源与许可说明](THIRD_PARTY_NOTICES.md)。

[快速开始](#快速开始) · [应用](#应用) · [应用开发](#应用开发) · [文档](#文档) · [第三方许可](THIRD_PARTY_NOTICES.md)

## 界面图集

黑白系统界面，搭配保留原色的 App 图标与表盘。下列画面来自运行中的开发版设备，按 466 × 466 圆屏边界裁切，点击可查看原尺寸；私人 Wi-Fi 名称已遮盖。

[Home Space](#home-space) · [表盘](#表盘) · [陪伴交互](#陪伴交互) · [控制中心与设置](#控制中心与设置) · [应用商店与开发示例](#应用商店与开发示例) · [游戏](#游戏) · [工具与互动玩具](#工具与互动玩具)

### Home Space

| 宝可梦陪伴 | 表盘选择器 | 控制中心 · Quick Settings |
| :---: | :---: | :---: |
| [<img src="docs/assets/readme/companion-home.png" alt="宝可梦陪伴" width="220">](docs/assets/readme/companion-home.png) | [<img src="docs/assets/readme/watch-face-selector.png" alt="表盘选择器" width="220">](docs/assets/readme/watch-face-selector.png) | [<img src="docs/assets/readme/quick-settings.png" alt="控制中心 · Quick Settings" width="220">](docs/assets/readme/quick-settings.png) |

| Launcher · 系统与 Runtime | Launcher · 游戏与工具 | Launcher · 更多应用 |
| :---: | :---: | :---: |
| [<img src="docs/assets/readme/launcher.png" alt="Launcher · 系统与 Runtime" width="220">](docs/assets/readme/launcher.png) | [<img src="docs/assets/readme/launcher-games.png" alt="Launcher · 游戏与工具" width="220">](docs/assets/readme/launcher-games.png) | [<img src="docs/assets/readme/launcher-more.png" alt="Launcher · 更多应用" width="220">](docs/assets/readme/launcher-more.png) |

Launcher 每页采用三列两行的六宫格，左右滑动翻页，点击底部分页控件循环切组。Quick Settings 以 Control Center 呈现，提供 Wi-Fi、静音、亮度滑杆和设置入口。

### 表盘

四张静态表盘来自 [Chronos Dials](https://chronos.ke/dials)，点击各表盘名称可查看原始分享页。ESPocket 将这些资源适配到圆屏、实际时间与电量显示；Chronos 是素材来源目录，原作者与底层素材的权利仍需分别确认。

| [TIGER](https://chronos.ke/dials?share=0b2a257d5bc9e29403bb796d830acbd7) | [Blue Arctic](https://chronos.ke/dials?share=30390c0cbf27afd72c599e05d235485a) | [A Clean Outline](https://chronos.ke/dials?share=81137bc0581740d17aa68a1ec1cbaed8) | [BatSlap](https://chronos.ke/dials?share=0c5731999ed4308c631b42f951b7d3d7) |
| :---: | :---: | :---: | :---: |
| [<img src="docs/assets/readme/watch-face-tiger.png" alt="TIGER" width="220">](docs/assets/readme/watch-face-tiger.png) | [<img src="docs/assets/readme/watch-face-blue-arctic.png" alt="Blue Arctic" width="220">](docs/assets/readme/watch-face-blue-arctic.png) | [<img src="docs/assets/readme/watch-face-clean-outline.png" alt="A Clean Outline" width="220">](docs/assets/readme/watch-face-clean-outline.png) | [<img src="docs/assets/readme/watch-face-batslap.png" alt="BatSlap" width="220">](docs/assets/readme/watch-face-batslap.png) |

### 陪伴交互

| 摸摸 · 爱心回应 | 投喂 · 树果回应 |
| :---: | :---: |
| [<img src="docs/assets/readme/companion-pet.png" alt="摸摸 · 爱心回应" width="220">](docs/assets/readme/companion-pet.png) | [<img src="docs/assets/readme/companion-feed.png" alt="投喂 · 树果回应" width="220">](docs/assets/readme/companion-feed.png) |

<details>
<summary>查看全部八只陪伴角色</summary>

| 伊布 | 卡比兽 | 妙蛙种子 | 小火龙 |
| :---: | :---: | :---: | :---: |
| [<img src="docs/assets/readme/companion-eevee.png" alt="伊布" width="220">](docs/assets/readme/companion-eevee.png) | [<img src="docs/assets/readme/companion-snorlax.png" alt="卡比兽" width="220">](docs/assets/readme/companion-snorlax.png) | [<img src="docs/assets/readme/companion-bulbasaur.png" alt="妙蛙种子" width="220">](docs/assets/readme/companion-bulbasaur.png) | [<img src="docs/assets/readme/companion-charmander.png" alt="小火龙" width="220">](docs/assets/readme/companion-charmander.png) |

| 杰尼龟 | 皮卡丘 | 可达鸭 | 耿鬼 |
| :---: | :---: | :---: | :---: |
| [<img src="docs/assets/readme/companion-squirtle.png" alt="杰尼龟" width="220">](docs/assets/readme/companion-squirtle.png) | [<img src="docs/assets/readme/companion-pikachu.png" alt="皮卡丘" width="220">](docs/assets/readme/companion-pikachu.png) | [<img src="docs/assets/readme/companion-psyduck.png" alt="可达鸭" width="220">](docs/assets/readme/companion-psyduck.png) | [<img src="docs/assets/readme/companion-gengar.png" alt="耿鬼" width="220">](docs/assets/readme/companion-gengar.png) |

</details>

陪伴交互与八角色样例沿用较早开发版本的设备截图。Pokémon 是实验性第三方角色素材，来源与权利边界见[第三方说明](THIRD_PARTY_NOTICES.md#pokémon-companions)；展示或致谢不代表获得再发行授权。

### 控制中心与设置

| 设置首页 | 静音 · 开启 | 亮度 · 滑杆 | Wi-Fi · 关闭 |
| :---: | :---: | :---: | :---: |
| [<img src="docs/assets/readme/settings.png" alt="设置首页" width="220">](docs/assets/readme/settings.png) | [<img src="docs/assets/readme/quick-settings-muted.png" alt="静音 · 开启" width="220">](docs/assets/readme/quick-settings-muted.png) | [<img src="docs/assets/readme/quick-settings-brightness.png" alt="亮度 · 滑杆" width="220">](docs/assets/readme/quick-settings-brightness.png) | [<img src="docs/assets/readme/quick-settings-wifi-off.png" alt="Wi-Fi · 关闭" width="220">](docs/assets/readme/quick-settings-wifi-off.png) |

### 应用商店与开发示例

| App Store · 应用目录 | Hello · Native App | Hello · JavaScript Runtime |
| :---: | :---: | :---: |
| [<img src="docs/assets/readme/app-store.png" alt="App Store · 应用目录" width="220">](docs/assets/readme/app-store.png) | [<img src="docs/assets/readme/hello-native.png" alt="Hello · Native App" width="220">](docs/assets/readme/hello-native.png) | [<img src="docs/assets/readme/hello-runtime.png" alt="Hello · JavaScript Runtime" width="220">](docs/assets/readme/hello-runtime.png) |

App Store 展示应用目录；两个 Hello Reference App 分别演示 Native 与 JavaScript Runtime 的界面和页面导航。

### 游戏

| 打砖块 | 泡泡纸 | 弹球 | 重力迷宫 |
| :---: | :---: | :---: | :---: |
| [<img src="docs/assets/readme/brick-breaker.png" alt="打砖块" width="220">](docs/assets/readme/brick-breaker.png) | [<img src="docs/assets/readme/bubble-wrap.png" alt="泡泡纸" width="220">](docs/assets/readme/bubble-wrap.png) | [<img src="docs/assets/readme/pinball.png" alt="弹球" width="220">](docs/assets/readme/pinball.png) | [<img src="docs/assets/readme/gravity-maze.png" alt="重力迷宫" width="220">](docs/assets/readme/gravity-maze.png) |

### 工具与互动玩具

| 计算器 · JavaScript Runtime | 蓝牙遥控 · 触控板 | 水池 · 倾斜与触摸 | 太阳系 · 星球选择 |
| :---: | :---: | :---: | :---: |
| [<img src="docs/assets/readme/calculator.png" alt="计算器 · JavaScript Runtime" width="220">](docs/assets/readme/calculator.png) | [<img src="docs/assets/readme/ble-remote.png" alt="蓝牙遥控 · 触控板" width="220">](docs/assets/readme/ble-remote.png) | [<img src="docs/assets/readme/water.png" alt="水池 · 倾斜与触摸" width="220">](docs/assets/readme/water.png) | [<img src="docs/assets/readme/solar-system-menu.png" alt="太阳系 · 星球选择" width="220">](docs/assets/readme/solar-system-menu.png) |

各应用可能使用中英文标签。星球截图目前展示选择菜单。AI Chatbot、左右 Card、星球浏览、详细设置页和系统弹窗的新样式截图尚待补齐；Launcher 中出现的其他应用入口也不代表其功能已全部验收。

## 主要能力

- **面向圆屏的交互。** Watch Face 是 Home Space 的中心，上方是 Quick Settings，下方是 Launcher，左右是内容 Card。Launcher 每页采用三列两行的六宫格，通过底部分页控件或横向滑动切组。
- **C++ 与 JavaScript 应用。** Native App 编译进固件，Runtime App 从 Brookesia 软件包加载，两种执行模型遵循相同的产品导航与生命周期规则。
- **一致的系统行为。** Home 回到表盘，Back 在应用内部返回；临时系统控件保留底层应用状态，只在原运行实例仍有效时恢复。
- **统一的设备服务。** 应用接入显示、触控、音频、Wi-Fi、存储和时间服务；Native 示例还通过平台适配器使用 IMU 与 BLE HID。
- **可以继续扩展的应用示例。** 仓库包含 Reference App、游戏、互动玩具、应用打包工具、主机检查与设备测试工具。

### AI Native 方向

ESPocket 的 [AI Native 设计](docs/design/product/02-ai-native.md)规定 Assistant 如何通过已注册的 Context、Action 与 Event 使用产品能力，并遵守与 UI 相同的所有权和授权边界。这部分设计与集成仍在推进。内置 AI Chatbot 使用 Brookesia 的 Agent 服务，在线功能需要配置所选服务及其凭据。

## 应用

| 类别 | 内置示例 |
| --- | --- |
| 系统 | Settings、App Store、Quick Settings、表盘选择 |
| 游戏 | [泡泡纸](firmware/native_apps/bubble_wrap/README.md)、[打砖块](firmware/native_apps/brick_breaker/README.md)、[弹球](firmware/native_apps/pinball/README.md)、[重力迷宫](firmware/native_apps/gravity_maze/README.md) |
| 互动玩具 | [水池](firmware/native_apps/water/README.md)、[太阳系](firmware/native_apps/solar_system/README.md) |
| 设备输入 | [蓝牙遥控](firmware/native_apps/ble_remote/README.md)，包含触控板与 IMU 空中鼠标模式 |
| Runtime App | Hello、[计算器](firmware/runtime_apps/calculator/README.md)、[AI Chatbot](firmware/runtime_apps/ai_chatbot/README.md) |

各应用的 README 说明具体行为、来源及验证边界。多个游戏和玩具改编自 [The-Badge](https://github.com/curisama/The-Badge)，Settings 与 App Store 基于 Espressif 的工作。项目代码与第三方内容的许可区别见[开源致谢与许可](#开源致谢与许可)。

## 快速开始

### 硬件与工具

| 项目 | 当前开发目标 |
| --- | --- |
| 开发板 | Waveshare ESP32-S3-Touch-AMOLED-1.75C |
| MCU | ESP32-S3 |
| 屏幕 | 1.75 英寸、466 × 466 AMOLED 触摸屏 |
| ESP-IDF | 6.0.1 |
| Target / Board selector | `esp32s3` / `esp32_s3_touch_amoled_1_75c` |

构建前先安装并激活 [ESP-IDF](https://docs.espressif.com/projects/esp-idf/en/v6.0.1/esp32s3/get-started/) 环境。仓库工具使用 Python 3；Runtime App 打包与部分主机测试使用 Node.js 22；主机 C++ 测试还需要支持 C++23 的编译器和 CMake。

ESPocket 的产品模型可以面向其他设备形态，上述开发板是当前实现目标。

### 构建固件

克隆仓库：

```bash
git clone https://github.com/JiyuShao/ESPocket.git
cd ESPocket
```

激活 ESP-IDF 6.0.1 后，物化依赖并生成板级配置：

```bash
idf.py -C firmware set-target esp32s3
idf.py -C firmware reconfigure

board_path="$PWD/firmware/managed_components/espressif__brookesia_hal_boards/boards/waveshare/esp32_s3_touch_amoled_1_75c"
idf.py -C firmware gen-bmgr-config -b "$board_path"
```

在 checkout 外的全新目录构建产品候选：

```bash
python3 scripts/firmware/build_patched_firmware.py \
  --workspace /tmp/espocket-patched-build \
  --sdkconfig firmware/sdkconfig
```

产品入口在隔离工作区应用锁定版本的上游修复补丁，产物汇集在 `/tmp/espocket-patched-build/candidate/`。每次构建使用新的 workspace 路径。

烧录、升级已有设备，以及保留应用和用户数据的步骤见 [Firmware 指南](firmware/README.md)。构建生成的 LittleFS 镜像是全新文件系统，已有设备需按指南进行备份与迁移。

### 基本操作

- 从表盘上滑打开 Launcher，点击底部分页控件循环切组，左右滑动切换相邻组。
- 从顶部边缘下拉打开控制中心（Quick Settings），调节亮度、Wi-Fi 或静音；收起后恢复此前仍有效的页面。
- 从表盘左右滑动浏览 Card。
- 短按 PWR 返回 Home；在表盘上再次短按息屏，息屏后按键唤醒。
- 长按表盘进入表盘选择。

完整规则见[系统交互模型](docs/design/product/03-interaction-model.md)。

## 应用开发

**Native App** 位于 [`firmware/native_apps/`](firmware/native_apps/)。可从 Hello Reference App 开始，再参考游戏中的自绘、受控触摸与传感器接入。

**Runtime App** 位于 [`firmware/runtime_apps/`](firmware/runtime_apps/)。每个维护中的应用持有自己的 JavaScript、声明式 GUI 资源和导航声明；布局修改在应用资源内完成。第三方矩形应用在圆屏上使用通用安全 viewport。

打包本地维护的 Chatbot 与 Calculator 前，先安装锁定 SDK：

```bash
cd firmware/runtime_apps/hello
npm ci
cd ../../..
python3 scripts/firmware/prepare_local_runtime_apps.py
```

输出位于各应用的 `dist/`。这些是未签名开发包，通过 Core 安装时需要开启开发者模式；公开发行还需取得相应再发行权，并满足[发行输入要求](docs/development/runtime-release.md)。

导航、Card、暂停、自绘、设备输入及资源预算从[开发契约](docs/development/README.md)开始阅读。

## 文档

详细文档目前以中文为主，API 名称和代码使用英文。

| 文档 | 内容 |
| --- | --- |
| [文档入口](docs/README.md) | 各类信息的权威位置 |
| [产品设计](docs/design/product/README.md) | 用户体验与产品契约 |
| [架构视图](docs/design/architecture/README.md) | 系统边界、生命周期与架构图 |
| [架构决策](docs/adr/README.md) | 长期决定与取舍 |
| [开发契约](docs/development/README.md) | 应用 API 与设备测试协议 |
| [Firmware 指南](firmware/README.md) | 环境、构建、升级与测试 |
| [项目词汇](GLOSSARY.md) | 统一术语 |
| [Matt/GitHub Issues](https://github.com/JiyuShao/ESPocket-Private/issues) | Spec、ticket、依赖与验收证据 |
| [仓库脚本](scripts/README.md) | 检查、诊断与维护工具 |

## 参与贡献

欢迎改进应用、设备支持、测试、文档和翻译。修改前先阅读相关设计与[工作项](https://github.com/JiyuShao/ESPocket-Private/issues)，协作约定从 [AGENTS.md](AGENTS.md) 进入。

修改文档后运行：

```bash
python3 scripts/docs/check.py --markdown
```

修改固件后，先按 [Firmware 指南](firmware/README.md)准备主机依赖，再运行：

```bash
python3 scripts/check.py
```

Pull request 应说明变更内容和验证结果，分别记录主机检查、完整构建与真机验收。引入第三方代码或素材时，同时补充来源与许可信息。

## 开源致谢与许可

ESPocket 基于多个项目和贡献者的工作构建：

| 项目 | 在 ESPocket 中的作用 |
| --- | --- |
| [ESP-Brookesia](https://github.com/espressif/esp-brookesia) | 应用框架、Runtime、Service、GUI 集成、Settings 与 App Store |
| [ESP-IDF](https://github.com/espressif/esp-idf) | ESP 平台 SDK、操作系统集成、网络及设备支持 |
| [LVGL](https://github.com/lvgl/lvgl) 与 [QuickJS-NG](https://github.com/quickjs-ng/quickjs) | 嵌入式图形与 JavaScript 执行 |
| [Waveshare](https://github.com/waveshareteam) | 目标硬件、触摸支持及 QMI8658 驱动 |
| [The-Badge](https://github.com/curisama/The-Badge) | 多个游戏和互动玩具的来源代码 |
| [Chronos Dials](https://chronos.ke/dials) | TIGER、Blue Arctic、A Clean Outline、BatSlap 四张表盘的来源目录；独立分享链接见图集 |
| [esp32-lvgl-watchface](https://github.com/fbiego/esp32-lvgl-watchface) | 表盘二进制转换器的参考实现 |
| [思源黑体](https://github.com/adobe-fonts/source-han-sans)与 Montserrat | 中文与拉丁文字体 |

ESPocket 原创代码使用 [Apache License 2.0](LICENSE)。第三方代码、字体、图像、音频和应用包保留各自的许可条件。[第三方来源与许可说明](THIRD_PARTY_NOTICES.md)列出具体来源、保留的许可证及尚未解决的再发行权，包括实验性的 **Pokémon Companions（宝可梦陪伴）** 表盘。注明出处不等于取得第三方内容的再发行授权。

[许可证原文与使用条件](LICENSES/README.md)集中收录依赖、字体的许可证、版权声明及来源哈希清单，分发时需一并保留适用的声明。ESP-SR 存在硬件使用范围限制，Nofrendo 随附许可声明的不一致也需在二进制再发行前澄清。

ESPocket 是独立项目；对上游项目、硬件厂商及宝可梦的引用不代表合作、授权或背书。
