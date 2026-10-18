# 2026-10-17 — ESP-Claw 能力梳理

## 范围与结论

用户希望重新理解 Claw 的完整能力，并判断它对“统一对话、控制设备和现有 App、生成和修改 App”的价值。本记录依据乐鑫官方 ESP-Claw commit `cd361ef31f7b6930a69b1ddb684b23ad4885ba96`（2026-10-14）的文档与源码，补充此前的[接入调研](2026-10-17-esp-claw-integration.md)。这是能力核查，不代表已经选定集成方式或通过 ESPocket 验证。

Claw 的核心价值是把目标变成多步工具执行，并把工具、脚本、事件和记忆组织起来。设备运行 Agent 循环与实际动作；模型推理通过 HTTP 请求配置的外部模型后端。不能把它理解为 ESP32 本地运行大语言模型，也不能把全部能力缩减为聊天生成 Lua。

## 三层组成

| 层次 | 作用 | 选择时的含义 |
|---|---|---|
| Agent 核心与基础模块 | 拼装上下文、请求模型、解析工具调用、执行工具并回传结果；管理能力、会话与事件 | 核心存在嵌入接口，但当前构建依赖仍是一组组件，并非一个完全独立的循环函数 |
| 可选能力模块 | Lua、文件、记忆、定时、IM、MCP、联网搜索、看图、多 Agent 等 | 按需要启用；不能从完整示例推导所有模块都必须启动 |
| 完整 `edge_agent` 示例 | 板级启动、联网、文件系统、配置页、本地 Web IM、Console、显示 UI 与各类能力的装配 | 更接近独立设备产品样例；ESPocket 已有部分相应职责，整套接入需要处理重叠 |

来源：[core 接口][core]、[core 构建依赖][core-build]、[app_claw Kconfig][app-config]、[条件组件依赖][app-deps]、[完整项目说明][project]。

## 能力图谱

| 能力 | 实际能做什么 | 关键边界与来源 |
|---|---|---|
| 多轮工具执行 | 接受一个目标，调用工具、读取结果，再决定下一步，最后返回答案；工具错误可以反馈给模型继续处理 | 依赖所配置模型的工具调用能力、可用工具和循环限制，不保证自动修复成功。[Agent loop][loop] |
| 设备与外设操作 | 通过已注册工具或 Lua 模块控制 GPIO、I2C、UART、PWM、屏幕/LVGL、传感器、音频、摄像头、BLE HID 等 | 需要真实硬件与相应原生模块；Claw 自有工具注册不自动产生 ESPocket 的 Permission。[工具体系][cap]、[Lua 模块][lua-modules] |
| Chat Coding / Lua | 模型借助文件工具创建或修改脚本，在设备运行；支持同步执行，以及可查询、停止、替换的异步任务 | 使用已编译模块时可免重编固件；新增原生能力仍需开发。脚本不自动具备 Brookesia App 包、生命周期、安装与更新语义。[Lua][lua]、[文件能力][files] |
| Skills | 按需加载工作流程、API 用法与脚本入口，并让相关工具对当前会话可见 | Skill 是知识与资源，不是模型训练。摘要先进入上下文，激活后完整文档通过工具结果进入历史；激活状态按会话持久化。[Skills 与 Capability][skills] |
| 会话与长期记忆 | 保存对话历史、跨会话持久事实、用户画像与角色信息；可通过工具增删改查，支持可选模型抽取 | 历史与长期事实是不同机制；当前长期记忆跨会话共享，不等于多用户权限隔离。本地保存仍可能将相关内容作为模型上下文发送出去。[memory 设计][memory]、[memory 模块][memory-core] |
| 定时和事件自动化 | 一次性、间隔、cron 触发事件；规则可以调用工具、运行脚本、发消息，或启动 Agent 处理复杂任务 | 定时器负责发布事件，动作由规则决定。已配置的本地规则和本地动作可不经过模型；网络动作仍需联网。[数据流与自动化][automation]、[scheduler][scheduler] |
| 远程工具与外部系统 | MCP client 发现与调用远端工具；MCP server 向外提供已配置设备工具 | server 需要显式添加工具；不能把文档中的概括理解为自动暴露全部能力。不是现成的 Brookesia Service 或 PC gateway。[MCP 文档][mcp]、[server 接口][mcp-server] |
| IM 与 Web 聊天入口 | 飞书、QQ、Telegram、微信后端与本地 Web IM；按平台接收消息/附件并发送文本、图片或文件 | 需要平台账号、凭证与配置；各平台能力不同，当前微信不支持通用文件发送。属于交互通道，不证明已有完整小智语音链路。[IM 平台][im] |
| HTTP 与联网搜索 | HTTP/HTTPS 调用外部 API；通过 Tavily 或 Brave Search 搜索信息 | HTTP 工具有域名准入设置；搜索依赖外部 API 和凭证。[HTTP][http]、[web search][search] |
| 看图理解 | 将本地图像与问题交给支持图像的外部模型，获取分析文本 | 当前具体工具是 `inspect_image`；独立模型请求仍可能计费。音频理解、文档摘要在该模块文档中是扩展示例，不能当作已实现工具。[图像分析][inspect]、[实现][inspect-source] |
| 多 Agent | 根 Agent 创建、继续、查看、关闭或删除子 Agent；子 Agent 有独立 core 与会话，完成后可异步通知根 Agent | 可选模块；并发上限默认 3，不等于常驻三个活跃 Agent。默认继承同一模型后端，不自动组成不同模型团队；并发会增加上下文与执行资源需求。[Agent manager][agents] |
| 配置与开发控制面 | Console/CLI、模型配置、时间、堆内存与网络信息、重启及完整示例的 Web 管理页面 | 便于开发与管理；管理接口存在不等于适合作为产品 Assistant 工具公开。[系统能力][system]、[完整项目说明][project] |

## 一个任务里，模型与本地执行如何分工

以“按键触发一个自定义灯效，并每天定时运行”为例，假定相应硬件和模块已启用：

1. 用户自然语言描述效果；Agent 让模型生成 Lua，文件工具保存脚本，Lua 工具试运行并将结果反馈给模型。
2. 用户要求保存为自动化；Agent 配置按键事件路由和定时项。
3. 后续按键或到点时，规则直接运行脚本。动作完全本地时，不需要每次再次调用模型。
4. 用户要求修改效果时，再进入模型和工具循环。

这是上述已有机制的组合示例，不是本次验收结果。它展示了 Claw 同时承担“理解目标与编排”和“持久化后执行”的能力；生成、执行和自动化也可以按模块分别评估。

## 与小智、Brookesia 和 ESPocket 的关系

| 部分 | 对本项目目标的主要价值 | 当前判断 |
|---|---|---|
| 现有小智 | 语音与日常对话入口，通过 MCP 扩展受控设备操作 | 已有对话路径；对接真实 Owner 的 Assistant authorization 仍由 009 主线持有 |
| Brookesia | App、GUI、Service 与 Runtime 的运行和生命周期 | 上游已有真实 Lua 后端；本项目当前装配 JS。Lua 语言相同不等于 Claw 的原生 API、GUI、权限和 App 生命周期可直接复用 |
| Claw | 在设备上组织多步任务、脚本执行、Skills、记忆和事件自动化 | 可以成为专项执行器候选；是否放到设备内，以及启用哪些模块，仍需选择和测量 |

此前将 Claw 主要用作 App 生成执行器，是面向用户目标的一种分工建议，并非它的全部产品能力。控制单个设备动作可以通过小智的工具入口和真实 Owner 完成；如果需要在设备端持续推进多步任务、生成并运行脚本、创建事件自动化，Claw 的额外价值会更明确。

对话生成、修改可安装 App 仍需补上模板/API 契约、验证与构建、候选确认、Core 安装/更新链路。Claw 已有文件和脚本工具，并不证明这些平台能力已经完成。官方也没有现成的 Brookesia `ClawService`；Service Adapter 属于后续实现选择。上述本地事实、Lua 后端来源和约束见[接入调研](2026-10-17-esp-claw-integration.md)。

## 如何理解“重”

上游完整项目标示至少 8 MB Flash 与 8 MB PSRAM，来源为[硬件支持列表][hardware]。这是完整项目的要求，不是精简核心实测占用，也不是在 ESPocket 现有用量之外额外需要这些内存。

完整装配在 [Kconfig][app-config] 中默认打开多项能力，且[组件依赖][app-deps]对多项模块提供真实的条件引入；存在模块化裁减空间。但 core 仍依赖 HTTP/TLS、utils 与 router，router 又连接 cap/manager 等基础模块，不能仅凭关闭菜单就承诺最终固件大小或运行内存。

资源成本主要来自任务栈/队列、会话历史与 JSON、HTTP/TLS 连接、Lua 后台任务、记忆文件和可选模型抽取、媒体处理及活跃子 Agent。多轮工具任务、搜索、图像理解和记忆抽取还可能增加模型请求次数与延迟；本地规则直达动作能省去相应的模型往返。

因此可以确定“完整示例集成面较大，部分能力可裁减”，尚不能确定“ESPocket 加入最小 Claw 的增量占用是多少”。本次没有进行编译、Flash/RAM/PSRAM 测量、网络联调或真机测试，也没有新增 Claw/Lua 依赖。

## 验证

本次仅补充调研 Markdown。`python3 scripts/docs/check.py --markdown` 通过，检查 399 个 Markdown 文件；`git diff --check` 通过。核对本记录 25 个固定源码链接的路径均存在于相应提交快照。本次没有修改 firmware 或运行固件测试。

[core]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_modules/claw_core/include/claw_core.h
[core-build]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_modules/claw_core/CMakeLists.txt
[app-config]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/common/app_claw/Kconfig
[app-deps]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/common/app_claw/idf_component.yml
[project]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/docs/src/content/docs/zh-cn/reference-project/index.mdx
[loop]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_modules/claw_core/src/claw_core_agent_loop.c
[cap]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/docs/src/content/docs/zh-cn/reference-cap/index.mdx
[lua-modules]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/docs/src/content/docs/zh-cn/reference-cap/lua-modules.mdx
[lua]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/docs/src/content/docs/zh-cn/reference-cap/cap-lua.mdx
[files]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/docs/src/content/docs/zh-cn/reference-cap/cap-files.mdx
[skills]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/docs/src/content/docs/zh-cn/reference-project/skills-and-capability.mdx
[memory]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/docs/src/content/docs/zh-cn/reference-project/memory.mdx
[memory-core]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/docs/src/content/docs/zh-cn/reference-core/claw-memory.mdx
[automation]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/docs/src/content/docs/zh-cn/reference-project/dataflow-and-automation.mdx
[scheduler]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/docs/src/content/docs/zh-cn/reference-cap/cap-scheduler.mdx
[mcp]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/docs/src/content/docs/zh-cn/reference-cap/cap-mcp.mdx
[mcp-server]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_capabilities/cap_mcp_server/include/cap_mcp_server.h
[im]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/docs/src/content/docs/zh-cn/reference-cap/cap-im-platform.mdx
[http]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/docs/src/content/docs/zh-cn/reference-cap/cap-http-request.mdx
[search]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/docs/src/content/docs/zh-cn/reference-cap/cap-web-search.mdx
[inspect]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/docs/src/content/docs/zh-cn/reference-cap/cap-llm-inspect.mdx
[inspect-source]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_capabilities/cap_llm_inspect/src/cap_llm_inspect.c
[agents]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/docs/src/content/docs/zh-cn/reference-cap/cap-agent-mgr.mdx
[hardware]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/docs/src/content/docs/zh-cn/tutorial/supported-list.mdx
[system]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/docs/src/content/docs/zh-cn/reference-cap/cap-system.mdx
