# 2026-10-18 — 小智与 Claw 的模块差异和复用

## 结论与范围

本次回应“跟小智有哪些不一样的模块，怎么复用”。对照的是本项目锁定的 Brookesia XiaoZhi 0.8.2、esp_xiaozhi 0.1.2，与此前核查的官方 Claw commit `cd361ef31f7b6930a69b1ddb684b23ad4885ba96`。不据此判断小智全部服务端产品或自建服务的能力，不实施集成。

小智现有设备端主要负责语音连接、收发与工具响应；模型决策发生在服务端。Claw 的多轮工具执行循环由设备组织，通过 HTTP 请求配置的模型。二者都有工具调用路径；不能描述成“小智只能聊天，Claw 才能做多步任务”。服务端是否能稳定完成目标 App 的生成/修改，需要实际服务配置和验证。

复用重点是既有音频、系统会话、呈现和真实 Owner 的语义能力。Claw 按需提供额外任务执行，不为同一个用户交互再建立一份语音/会话/权限体系。保持[裁剪计划](../issues/02-minimal-claw-plan.md)的设备侧 core 候选，先验证已有小智工具链能够承担哪些任务，避免预设每个复杂任务都必须二次调用 Claw。

## 模块差异

| 模块 | 本项目小智路径 | Claw 上游能力 | 复用/取舍 |
|---|---|---|---|
| 语音收发与会话控制 | AgentManager/Base 和 Audio Owner 管理 capture/playback、Opus 数据及 listen/speak/sleep；服务端提供 ASR/LLM/TTS | core 未提供可直接替代的完整语音链路；Lua audio 是底层音频能力 | 沿用既有链路，不增加 Claw 音频装配；Claw 文本结果能否被小智主动播报另验 |
| 模型与工具循环 | 设备接收 MCP 请求并返回结果，服务端决定后续交互 | 设备 core 请求模型、调用工具、继续请求模型，限制轮数并取消 | 能力有重叠，循环位置不同；只有确需设备管理执行节奏时启用 Claw core |
| 设备和 App 工具 | 已有 service/custom MCP 注册机制 | `call_cap` 回调及上下文工具定义；完整装配另有 cap registry | 业务执行共用同一真实 Owner Interface；按协议分别转换 schema/参数/结果，不复制能力事实源 |
| 连接与凭据 | 激活后使用小智 WebSocket 或 MQTT/UDP 协议配置 | 直接请求配置的模型 HTTP endpoint | Wi-Fi、TLS 基础设施可共用；连接、模型 API key 和上下文不能直接互换 |
| Skills/任务知识 | 当前设备客户端无等价的 Claw Skill 激活系统；服务端提示词能力另行核查 | 按需加载工作流程、API 用法和相关工具 | 可以复用模板/说明内容；在 core context provider 或小智工具结果中按需提供，后者需验证服务端实际使用 |
| Lua 与文件工具 | 客户端没有 Claw 的通用脚本执行与文件编辑模块；可扩展 MCP 工具 | 受管文件操作、Lua 同步/异步 jobs、硬件 modules | 生成工具共用受限草稿 Owner；运行 App 交给 Brookesia backend/Core；不启用 Claw runner 形成第二套 App 生命周期 |
| 定时/事件规则 | 底层已有 scheduler/timer，不等同自然语言自动化产品 | scheduler + router，规则可绕过模型直接执行工具/脚本 | 首版延后；复用 Brookesia 基础设施，跨 App 规则需要真实持久 Owner |
| 记忆与历史 | 客户端协议会话和文字事件；服务端记忆取决于实际服务，系统历史已有产品设计 | 本地结构化长期记忆、画像、历史持久化与抽取 | 首版不启用 claw_memory；沿既有 Assistant Session 归档，最近 10 个会话是目标设计，尚非已完成实现 |
| 多 Agent | Brookesia AgentManager 管理 Provider 生命周期和选择 | Claw manager 可派生独立 core 子任务 | 名称相似但角色不同；首版不启用 Claw 子 Agent，不替换既有 AgentManager |
| 看图 | XiaoZhi 已有 `ExplainImage` 入口，需其 URL/token、图像和服务支持 | `inspect_image` 请求支持视觉的模型 | 存在功能重叠，不应把看图列为小智完全没有；首版不新增 Claw 视觉 |
| IM、Web UI、开发控制面 | 现有 Chat、Settings 和系统入口 | 多平台 IM、本地 Web IM、CLI、自有 UI/配置等 | 复用现有产品入口，关闭 Claw 完整装配 |

小智源码：[Provider 实现](../../../firmware/managed_components/espressif__brookesia_agent_xiaozhi/src/agent_xiaozhi.cpp)、[esp_xiaozhi 说明](../../../firmware/managed_components/espressif__esp_xiaozhi/README_CN.md)、[chat 公共 Interface](../../../firmware/managed_components/espressif__esp_xiaozhi/include/esp_xiaozhi_chat.h)、[MCP transport](../../../firmware/managed_components/espressif__esp_xiaozhi/src/esp_xiaozhi_mcp.c)、[Base](../../../firmware/managed_components/espressif__brookesia_agent_manager/include/brookesia/agent_manager/base.hpp)。Claw 固定来源与实现边界见[能力图谱](2026-10-17-esp-claw-capabilities.md)和[依赖核查](2026-10-17-esp-claw-trimming-evidence.md)。

## 如何共用业务能力

一项能力由其真实 Owner 定义和实现，例如 `display.brightness.set` 或受限草稿操作。System 装配授权策略。两条协议入口分别适配同一能力：

```text
小智服务端工具调用 → 小智 MCP Adapter ─┐
                                     ├→ 可信调用关联与产品准入 → 同一 Owner Interface
Claw 模型工具调用 → core call_cap ────┘
```

图是目标设计，不是已接通链路。外部工具名称和 JSON 只在 Adapter 处转换，内部保留具体类型和结果事实。新工具先用真实小样本验证，多个真实能力出现重复后再提炼公共代码，不预建通用 `execute(name, json)` 业务引擎。Owner 状态、授权和提交顺序不移进 MCP registry 或 Claw cap registry。

小智的[现有 MCP utils](../../../firmware/managed_components/espressif__brookesia_mcp_utils/src/mcp_utils.cpp)可以复用 schema 构造和传输接入，但并非已经满足完整产品准入：

- service tool 目前同步转发 `call_function_sync`；不能用它阻塞协议线程等待长任务或本机确认。
- custom callback 接收参数与注册时静态 context，不能自动证明本次用户的 session/turn/call；这些关联仍由 [009/08](../../009-ai-native-foundation/issues/08-connect-a-voice-provider.md) 建立。
- `FunctionResult` 失败当前可被压为布尔 false，不能直接作为保真五态结果映射；边缘 Adapter 需按锁定协议表达实际状态和原因。
- service 函数名单为空会导出全部函数，产品只逐项注册已选择的能力。

内部契约的提案与已有缺口以[系统能力调用契约](../../../docs/development/ai-capability-contract.md)为准，不把接口存在视为实施完成。

## 如何共用一次对话

推荐由同一个 Assistant Session 接收用户目标、保存有限聊天历史，并接收任务进度与最终结果。语音与协议生命周期复用既有 AgentManager/Provider，Claw 只持有专项任务所需的上下文和工具轨迹。

委托复杂任务优先考虑一个受控的任务入口：小智调用任务提交工具，宿主准入后按需启动 Claw；提交立即返回受理和 task identity，查询/取消为独立操作。相关工具名、输入 schema 和异步语义仍需在具体实现中定义，task ID 本身不授予访问权。

完成时向系统会话通道交付，并由当前呈现端显示。小智服务端能否通过轮询或双方支持的异步机制取回结果、继续推理和主动播报，必须实际验证。已有 MCP 同步响应不等于任意时刻都能注入一个新结果；不得长期占用同步工具回调等待完成，也不把 accepted 报告成成功。

不要把所有 STT 文本同时送进小智和 Claw：小智服务端可能已经在执行同一目标，双路会导致重复操作。应由明确的委托工具/可信任务请求进入 Claw，并使同一业务操作只有一个执行发起者。

当前 `esp_xiaozhi_chat.h` 公开的是语音/监听/中断等 Interface，未见可以直接用于任意文本上下文注入或独立 `speak(text)` 的公开接口；内部 `transport_send_text` 发送的是协议 JSON。现有文字事件也不能代替完整的工具历史/可信调用关联。因此模型连接、全部上下文和任意 Claw 文本的 TTS 都不能假设现成可共享。

## 与当前跨页面决定对齐

[ADR-0021](../../../docs/adr/0021-assistant-session-survives-page-navigation.md) 已接受 Assistant Session 跨页面存在。上一日裁剪计划中“Chat 实例停止即取消任务”的建议已由该决定替代：Chat 仅解绑视图，Claw 任务仍关联系统会话；用户明确取消、结束会话、授权失效或任务到期时，进入可信取消路径。目标 App 停止仍使其 Running Instance capability 失效。

系统会话存续、Claw worker 是否运行、Provider 连接是否在线和音频是否占用是不同事实；不能因保留会话就常驻 Claw、持续收音或永久保持模型连接。历史归档沿系统会话 Owner 保存，Claw 不复制完整归档或恢复旧授权。这些是目标设计，跨页面 firmware 仍由 009/08 持有。

## 对裁剪实施的补充建议

先定义并验证一组受控工具，例如读模板、改草稿、验证草稿、请求构建及读取结果，让现有小智服务端尝试完成一个小 App 草稿任务。此路径可与 Claw 使用同一工具 Implementation，不要求先接入 Claw 才开始开发 App 工具。

如果实际小智服务能够稳定完成目标并满足任务期限/取消/结果要求，可以延后 core 内嵌；若服务端工具循环、上下文控制或长任务协议不足，再用裁剪 core 接管该专项任务。Claw 是可比较的设备侧执行器，不是每条工具请求的必经中转。这个验证前置不取消已有 P0/P1 裁剪候选，也不把小智服务端未知能力写成已支持。

## 验证

本轮只复查锁定源码并更新文档，没有修改 firmware、调用模型或访问设备。`python3 scripts/docs/check.py --markdown` 通过（488 个文件）；本 Effort 的 `git diff --check` 及三个本轮文档的直接空白检查通过。不以源码核查替代服务端循环、模型上下文共享、TTS 回填或跨页面 firmware 验收。
