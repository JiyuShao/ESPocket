# 2026-10-17 — ESP-Claw 与小智的统一接入建议

## 范围与用户目标

本次按乐鑫官方 [espressif/esp-claw](https://github.com/espressif/esp-claw) 调研，固定源码为 `cd361ef31f7b6930a69b1ddb684b23ad4885ba96`，commit 日期 2026-10-14。本记录交付源码核查与方案建议，没有实施集成、构建或设备验证。

用户后续追问 Lua 支持后，另核查官方 Brookesia commit `68ac00e7aa9012cd8cbf0cbf6bee155801db0e8c`（2026-10-15），确认已有真实 Lua Runtime 后端。下文最初基于本项目已接入 JS 的生成方案保留为一个选项；“后续核查：Brookesia 已有 Lua 后端”补充新的优先验证路线，不应将本项目当前装配误读为框架只支持 JS。

用户进一步说明：已有小智，目前尚不确定具体分工，最终希望在一个交互界面中实现对话、控制设备和现有 App，以及对话生成、修改 App。下述分工是建议，尚未成为已接受的产品契约或 ADR。

## 建议结论

沿用现有 Chat 为统一呈现入口，先保留小智的语音与日常对话，通过受控 MCP 工具进入 ESPocket 的 Owner semantic Action；ESP-Claw 作为生成、修改 Runtime App 的专项任务执行器。用户无需选择小智或 Claw。只有委托的专项任务进入 Claw 的工具循环，普通设备控制不必增加一次 Claw 模型往返。

这是统一用户交互与分工编排，不意味着两个引擎自动共享全部历史、权限、音频或任意工具。用户可见的任务、确认与最终结果统一呈现，实际能力和副作用仍由 System、Shell、Service、App 与 Core 各自持有。

```text
一个 Chat 界面：用户目标、对话、任务状态、确认与结果
                  ↓
         小智：语音与日常对话
                  ↓ MCP 工具请求
   ESPocket：关联实际 caller、用户目标与受控任务
           ├─ 设备/App 操作 → semantic Action → 真实 Owner
           └─ 生成/修改 App → Claw 专项任务
                                  ↓
                      草稿 → SDK 打包/验证 → 候选
                                  ↓ 用户确认
                       Core 安装/更新 → Runtime App
```

图中的受控任务、Claw Adapter、生成工具、构建桥与确认呈现都需要实现；现有小智对话可用不等于这些链路已经接通。

## 上游事实与主来源

所有上游源码链接固定到上述 commit。源码中具备接口不表示已在 ESPocket 运行通过。

| 事实 | 主来源 | 接入含义 |
|---|---|---|
| 官方将项目定位为 Chat Coding，C 实现的设备端 agent framework，包含动态 Lua、IM、memory、MCP 等能力；主仓库 Apache-2.0 | [README](https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/README.md)、[LICENSE](https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/LICENSE) | 许可核查不替代逐项依赖审查；不是现成 Brookesia Agent Provider |
| core 提供 create/start/stop/destroy、submit/receive/receive_for、cancel_request、context providers、request_gate 与可注入 call_cap | [claw_core.h](https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_modules/claw_core/include/claw_core.h) | 有真实的设备端嵌入 Seam，可由宿主管理单个任务/会话 |
| core 提供 OpenAI-compatible、Anthropic 与自定义后端，实际通过 HTTP 请求配置的模型服务端 | [core 构建源码列表](https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_modules/claw_core/CMakeLists.txt)、[HTTP transport](https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_modules/claw_core/src/llm/claw_llm_http_transport.c) | 设备侧运行 agent loop，不等于在 ESP32 本地推理 LLM；专项任务仍有模型服务和网络需求 |
| 上游完整项目列出至少 8 MB Flash、8 MB PSRAM，支持 S3/P4/C5/S31 | [支持列表](https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/docs/src/content/docs/zh-cn/tutorial/supported-list.mdx) | 该数字不是精简 core 实测，也不代表 ESPocket 已占用资源之外仍能容纳完整上游 |
| agent loop 接收结构化 tool_calls、执行工具并追加 tool result，再请求模型；不要求每个任务执行脚本 | [claw_core_agent_loop.c](https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_modules/claw_core/src/claw_core_agent_loop.c) | 可以仅向模型提供 ESPocket 允许的具体任务工具 |
| request_gate 面向整次请求；call_cap 收到工具名、JSON 输入、当前 request 和宿主 context | [claw_core.h](https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_modules/claw_core/include/claw_core.h) | 整次请求通过不等于每次 Action 已获权，逐工具与提交前仍要检查 |
| core 的编译依赖含 http_reuse、claw_utils 和 claw_event_router；后者继续依赖 claw_cap 与 claw_manager，形成组件组依赖 | [core CMake](https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_modules/claw_core/CMakeLists.txt)、[router CMake](https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_modules/claw_event_router/CMakeLists.txt) | 不能把集成估为复制一个文件；是否可裁剪及链接后的资源成本需实际验证 |
| core 的出站消息发布受 request flags 控制 | [claw_core_events.c](https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_modules/claw_core/src/claw_core_events.c) | 初次试验优先使用 response queue，不启用另一套产品消息路由；组件链接不等于必须运行其全局 manager |
| Chat Coding 提供文件写入和 Lua 执行能力，Lua 是独立运行时 | [cap_files.c](https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_capabilities/cap_files/src/cap_files.c)、[cap_lua.c](https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_capabilities/cap_lua/src/cap_lua.c)、[Lua dependency](https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_capabilities/cap_lua/idf_component.yml) | 原始 Lua skill 不自动满足 ESPocket App 的包、HostBridge 和生命周期契约；Brookesia Lua 后端可以作为适配目标，仍不启用原始全卷写入或硬件旁路 |
| http_reuse 有固件全局 HTTP client linker wrap 配置，默认启用 | [Kconfig](https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/common/http_reuse/Kconfig.projbuild)、[CMake](https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/common/http_reuse/CMakeLists.txt) | 初次兼容性候选建议关闭 `HTTP_REUSE_ENABLE`，避免改变小智及已有下载链路的全局行为，再独立验证 |

源码核查未发现 Brookesia 依赖。ESP-Claw 自有 `claw_manager` 不是本仓库已有的 Brookesia Agent Manager；不能直接将两者实例化为竞争的产品生命周期或权限事实源。

## 本仓库当前事实

- [主组件依赖](../../../firmware/main/idf_component.yml)要求 IDF `>=6.0,<6.3`，Agent Manager、小智和 Coze 为 `0.8.2`，Runtime JS 为 `0.8.3`。ESP-Claw [构建文档](https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/docs/src/content/docs/en/reference-project/build-from-source.mdx)指定 IDF 5.5.4，[CI](https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/.gitlab/ci/build.yml)中 S3/P4/C5 使用 release-v5.5、S31 使用 latest；不据此宣称 IDF 6 不兼容，也不宣称已经兼容。
- [Chat README](../../../firmware/runtime_apps/ai_chatbot/README.md)与 [lifecycle.js](../../../firmware/runtime_apps/ai_chatbot/src/app/chatbot/lifecycle.js)表明现有 Chat `0.1.6` 是 Runtime App，负责 Agent discovery/选择、会话呈现、配置与用户交互。统一入口可沿用该界面，但任务、确认和草稿卡片尚未实现。
- 小智锁定源码已有 [MCP 工具注册与生成](../../../firmware/managed_components/espressif__brookesia_agent_xiaozhi/src/agent_xiaozhi.cpp)。[MCP utils](../../../firmware/managed_components/espressif__brookesia_mcp_utils/src/mcp_utils.cpp)将 Service tool 同步转发到真实 Service；空函数列表会暴露该 Service 的全部函数。产品集成应只注册逐项审核的语义工具，而非导出整个 Service。
- 当前 MCP callback 的工具参数不能直接证明可信用户目标或原始语音 turn；会话/请求的可信关联和实际 caller 传播仍需设计。无法关联时，应通过设备上的具体目标确认建立 User Intent，而不是相信模型传入的 `authorized` 或 grant 字段。
- [semantic contract 与 brightness](../../../firmware/components/espocket_semantics/README.md)已定义 Owner、caller、Permission、lifetime、取消与五类结果；[System Display 装配](../../../firmware/components/espocket_system/src/system_display.cpp)目前仅允许内部 Shell caller，Assistant 仍拒绝。现有功能不包含已经获准的 Assistant 设备控制。
- [009/03](../../009-ai-native-foundation/issues/03-add-local-assistant-entry.md)、[009/04](../../009-ai-native-foundation/issues/04-enforce-user-goal-authorization.md)、[009/05](../../009-ai-native-foundation/issues/05-verify-cancellation-and-result-semantics.md)仍持有本地 Assistant、授权与结果主线；[009/08](../../009-ai-native-foundation/issues/08-connect-a-voice-provider.md)持有 Agent Manager/小智语义接入。该研究不关闭或绕过这些票。
- Brookesia Agent Manager [Base 实现](../../../firmware/managed_components/espressif__brookesia_agent_manager/src/base.cpp)在 `on_start` 打开音频采集，`do_start` 打开编解码；当前公开 Manager 不提供通用文字提交 Interface。把纯文本 Claw 继承 Base 并不能自动复用当前 Chat 的完整交互。

## 如何把小智与 Claw 组合起来

### 对话与设备/App 控制

小智保留麦克风语音对话、远端对话模型和播报主路径。小智发起具体 MCP 工具请求，ESPocket Adapter 将其映射到已获权的 Context 或 Action，再由真实 Owner 执行。

首个闭环建议为“把屏幕亮度设为 30%”：关联实际会话和已确认目标，调用已有 brightness semantic Action，读取真实结果，再向小智和 Chat 报告。取消、拒绝、执行失败和提交后不确定必须保留原语义。不能直接把工具转发到 Display HAL 或因为模型说“用户同意了”就放行。

后续可增加“打开某 App”“切换某个作品/状态”等稳定产品能力。Native App 和 Runtime App 都可以有 semantic Action，但各 App 需要真实注册；当前并非所有 App 都已具备该接口。App capability 随 Running Instance 结束失效，跨实例能力归 Service，不靠延长 App 生命周期保留。

### Claw 专项任务

建议为“生成/修改 Runtime App 草稿”增加一个由 Brookesia Service 持有的具体任务 Adapter，内部管理 Claw core 与有限任务状态，不建立通用的全局 agent、capability 或 lifecycle manager。小智仅委托有边界的用户目标；Claw 获得的权限至多是该委托范围的子集。

建议工具语义为创建草稿、查询草稿、取消草稿；名称和参数待接口设计。首次 MCP 调用快速返回任务已受理和 task identity；Claw 的多轮模型请求与工具执行在 Owner worker 进行。Chat 观察真实任务状态，用户可以继续对话或取消。

任务应绑定会话、原用户目标、目标 App/version、请求 identity 与有效授权。Claw core 的 request_id/session_id 是关联素材，不能作为授权凭据。首版只传递经准入的目标、所需 Context 与针对 SDK 的说明，不复制全部会话和私有数据。

当前 MCP utils 是同步返回模型，没有证明小智具备跨长任务主动回填新语音消息的公开路径。短期可以用查询任务工具及 Chat 的 Owner 事件呈现结果；“后台完成后由小智自动主动播报”需要单独核查协议/公开 Seam，不能写成现成功能。完成事件不等同已安装。

小智不能直接当作任意 Claw 引擎可插拔的 ASR/TTS：当前 Provider 自带远端对话循环。若以后要让 Claw 主导全部对话，需要另行设计独立 ASR/TTS 与 Brookesia Audio 的组合、打断、PWR、取消与会话迁移，成本明显大于先做工具委托。

### 对话生成、修改 App

首版建议只针对 Runtime App。ESPocket 已有 JavaScript 入口、GUI JSON、manifest、导航声明与 SDK BPK 打包链路，见 [Hello manifest](../../../firmware/runtime_apps/hello/src/manifest.json)、[打包脚本](../../../scripts/firmware/prepare_local_runtime_apps.py)及[发行输入](../../../docs/development/runtime-release.md)。Native App 的 C++ 修改仍需要正常固件构建和部署，不能描述成设备内热更新。

建议任务流程：

1. 明确目标、目标 Runtime App 与允许修改范围，基于授权快照创建隔离草稿。生成过程只改草稿，不写已安装的代码、资源或验证记录。
2. 若沿用现有 JS 路线，Claw 使用面向 Brookesia SDK 的模板/说明与受控草稿工具，生成 JS、GUI JSON、导航声明及资源，并替换或不注册原始 Lua 执行工具。若采用后续核查的 Lua 路线，则生成面向 Brookesia Lua HostBridge 的脚本与 App 声明，不要求改写为 JS；原始 Claw 直接运行脚本的路径仍不能替代 Core 生命周期。
3. 通过官方 SDK 打包，校验 manifest、资源引用、导航、所需服务和目标设备限制，形成具有具体 identity/version/digest 的 BPK 候选。这些构建检查不能证明任意生成代码的运行行为正确。
4. 在同一 Chat 展示候选摘要、变化与权限，用户明确选择安装/更新后，调用真实 Core 的统一安装路径。运行结果由 Core/Runtime 观察，生成完成不能被报告为已经运行成功。
5. 更新沿用 Core 事务与用户数据保留规则；旧实例终止后旧 semantic handles 失效，新实例重新注册。安装失败保留旧可用版本；不直接覆盖运行中的 App。

现有打包工具依赖主机 Node/官方 SDK；没有核查到 ESP32 上可直接运行该工具链的证据。建议原型使用开发机/伴随构建端执行现有 SDK，设备端 Claw 通过需要新建的受控构建桥提交草稿。若要求完全设备内生成并安装，应单独验证打包方案和资源预算，不能假定本次研究已经解决。外置构建端不是官方已提供的 Claw 云 gateway。

普通模式的发行签名、[ADR-0018](../../../docs/adr/0018-developer-mode-allows-unsigned-packages.md)的开发者模式 unsigned 例外、[ADR-0019](../../../docs/adr/0019-reuse-protected-package-verification.md)的受保护内容与验证复用继续有效。生成代码不会自动成为可信发布者；首个本地原型可在用户明确开启的开发者模式中走同一 Core gate，不另建 Installer。

## 后续核查：Brookesia 已有 Lua 后端

用户问“Brookesia 没有支持 lua 吗”后补充核查；先前建议需要区分框架能力与本项目装配。

| 层级 | 已核查事实 | 来源 |
|---|---|---|
| 当前锁定 Runtime Manager | `BackendType` 已有 Lua，`IRuntimeBackend` 提供加载、启停、卸载、原生函数桥等扩展 Interface；本地 Lua 测试使用 FakeBackend，本身不实现解释器 | [types.hpp](../../../firmware/managed_components/espressif__brookesia_runtime_manager/include/brookesia/runtime_manager/types.hpp)、[backend.hpp](../../../firmware/managed_components/espressif__brookesia_runtime_manager/include/brookesia/runtime_manager/backend.hpp)、[test_runtime_manager.cpp](../../../firmware/managed_components/espressif__brookesia_runtime_manager/test_apps/main/test_runtime_manager.cpp) |
| 官方真实 Lua 后端 | 上游存在 `brookesia_runtime_lua 0.8.2`，依赖 `brookesia_runtime_manager 0.8.*` 与 `espressif/lua ^5.5.1` | [固定 manifest](https://github.com/espressif/esp-brookesia/blob/68ac00e7aa9012cd8cbf0cbf6bee155801db0e8c/runtime/brookesia_runtime_lua/idf_component.yml) |
| 后端实现 | `Backend final : public IRuntimeBackend`，实现 Lua 状态创建、脚本加载执行、load/start/stop/call_function；不是枚举占位或测试 fake | [backend.hpp](https://github.com/espressif/esp-brookesia/blob/68ac00e7aa9012cd8cbf0cbf6bee155801db0e8c/runtime/brookesia_runtime_lua/include/brookesia/runtime_lua/backend.hpp)、[backend.cpp](https://github.com/espressif/esp-brookesia/blob/68ac00e7aa9012cd8cbf0cbf6bee155801db0e8c/runtime/brookesia_runtime_lua/src/backend.cpp) |
| 本项目装配 | 主组件只声明 JS 后端，当前可验收路径是 JS；引入 Runtime Manager 不会自动带入 Lua 解释器后端 | [idf_component.yml](../../../firmware/main/idf_component.yml) |
| Core 包声明 | 当前解析使用 Runtime Manager enum，可描述 Lua 类型；没有据此验证 Lua 包构建、安装、GUI 与运行全链路 | [parse_backend_type](../../../firmware/managed_components/espressif__brookesia_system_core/src/app/package.cpp) |

Claw 与该 Brookesia Lua 后端的 Lua 依赖范围一致，因此值得优先验证：Claw 生成受控 Lua App 草稿 → 包构建/验证 → Core → Brookesia Lua backend → HostBridge/真实 Owner。它允许保留 Lua，不必为了本项目一律生成 JS。既有 JS 路线仍可作为复用已验证装配的选项，两者均不因该调查自动获准实施。

语言相同不代表 Claw 原有脚本、Lua modules、`lvgl`/外设对象和 Brookesia HostBridge 可以直接互换。生成说明、GUI/导航、服务调用、权限、Running Instance、定时器/订阅清理和停止回收都需适配。应用执行交给 Brookesia Lua backend；不再由 Claw 原有 Lua runner 为同一个 App 维护第二套生命周期。

一个具体兼容限制是该上游 Lua backend 的 native dispatcher 遇到只有异步实现、没有同步 `function` 的 native function 时，报错 `asynchronous native function is not supported by Lua backend`（见上表固定 `backend.cpp`）。因此“已有 Lua 后端”不能推导出当前 JS App 使用的所有异步 HostBridge 能力均可直接复用；后台 IO、Service 调用和界面响应需单独核查与验证。

本轮只修正调研与路线判断，没有引入组件、升级 Runtime Manager/Core 或改动固件。Lua 的具体构建版本、接口与内存兼容、包工具链、GUI 和生命周期验收仍未验证。

## 后续讨论：Service 形态与轻量路线

用户继续询问 Claw 是否已有 Service，并提出完整 Claw 可能偏重。已核查的 Claw 是 ESP-IDF 组件组，自带 core、agent/session manager、capability 和 event router，不是 Brookesia 已提供的 `ClawService`。此前提出的“Claw 专项任务 Service”是需要实现的宿主 Adapter，不是安装一个现成 Brookesia Service 即可获得的能力；Claw 的设备 HTTP/MCP 入口也不等于现成的通用 PC/云端代码生成服务。

“只嵌入 core”仍有上表列出的组件依赖和 HTTP/TLS 等资源成本。另建 Brookesia Service 包装只改变集成形态，不会自动减少引擎、上下文、队列和网络请求开销。本次没有 RAM/Flash/延迟测量，不能把依赖规模换算为实际占用，也不能因封装成 Service 就称其轻量。

针对当前统一助手目标，建议优先比较以下轻量候选：

| 目标 | 轻量候选 |
|---|---|
| 对话 | 继续使用现有小智语音/对话路径 |
| 控制设备与现有 App | 通过小智 MCP 调用已授权的 Owner semantic Action |
| 运行生成的 Lua App | 验证 Brookesia Lua backend，保持 Core 的 App 生命周期与包信任路径 |
| 生成/修改 App | 在云端/开发机生成草稿、验证和打包，设备接收具体候选并按用户确认安装；不要求设备内运行另一套 agent loop |

候选中的生成/构建端仍需实现或选用，并验证模型能力、受控工具交互、任务关联与返回结果；不能声称小智云端或 Claw 已现成提供该服务。前述小智授权、长任务、Core gate 与 Lua 兼容限制继续适用。此方案把代码生成所需的规划/构建工作放在设备外，不承诺整个流程离线或无外部依赖。

据此，Claw 可以先作为实现参考和后续专项执行器候选；需要设备本地自主多轮任务、事件自动化等能力时，再比较精简 core 与外部执行端的收益。用户的重量顾虑已记录，尚未决定采用哪条实施路线；本轮没有新增 Service 或引入 Claw 依赖。

## Exposure Decision 建议

| 能力 | 建议与 Owner | 授权、风险、lifetime、取消与结果 |
|---|---|---|
| 日常语音/对话 | 保持现有路径；小智 Provider、Audio、Chat 各守其职责 | 不因聊天自动产生系统操作授权；会话停止与 UI 实例结束分别按 Owner 清理 |
| 设备和现有 App 控制 | deferred；真实 System/Service/App Owner | 每个工具绑定 caller、具体目标与 User Intent/Scoped Grant；按动作风险准入；实例结束失效；保留五类结果与提交前取消语义 |
| 生成/修改草稿 | deferred；专项任务 Service | 用户限定目标与可读写草稿范围；模型不能扩大 scope；任务结束或撤销后失效；取消阻止后续工具提交，已提交外部任务的结果按实际事实报告 |
| 安装/更新候选 | deferred；Core/System | 绑定具体候选与用户确认；继续信任和开发者模式检查；Core 事务决定提交/失败，不能把请求受理或停止 UI 报告成成功/回滚 |
| 原始 HAL、任意 Service 调用、全卷文件读写、Lua 执行与保护目录修改 | unexposed | 不注册为本次 Assistant 工具；内部可达性不产生产品权限 |

以上 deferred 项是设计建议，不是本轮新授权的实施票；实施时应收敛到明确 ticket 并按 ADR-0009 完成 Exposure Decision。

## 推荐推进顺序与验证缺口

1. 先完成 009 的 User Intent/authorization/result 主线，再以小智 MCP → brightness 建立真实闭环。验证拒绝、具体目标确认、取消、提交后不确定与 PWR 响应。
2. 在同一 Chat 增加具体 App 工具与长任务呈现；验证旧会话/旧 Running Instance/旧任务结果不会覆盖当前状态。协议不能提供可靠关联时保持拒绝或要求本地目标确认。
3. 做隔离的 Claw core 组件组兼容性候选：锁定源码、验证 IDF 6、关闭 HTTP 全局 wrap 的影响、只注入受控工具，测量 Flash、内部 RAM、PSRAM、TLS、队列与最长响应时间；不启动另一套板级、GUI、音频或全局产品 manager。
4. 加入一个 Runtime App 草稿样例与主机 SDK 构建桥，走候选确认、Core 安装/更新和回退；通过后再扩大模板与工具集合。

如果 Claw 组件组的依赖无法满足当前 Owner/事件约束，应在上游可选依赖/公开回调上解决，或暂停设备内嵌；不通过第二套产品管理器绕过。另板运行 Claw/MCP 是可比较的原型方案，主机原生运行则需要 FreeRTOS/IDF 的 host port，不应宣称现成可启动的 PC gateway。

未验证项：IDF 6 编译与 ABI、当前板资源余量、实际小智服务端对新增工具的调用行为、可信 turn 关联、长任务主动播报、Claw 裁剪、JS 生成质量、SDK 构建桥、Core 安装链路和真机交互。当前结论仅证明存在可利用的源码 Seam 与符合现有契约的组合方向。

## 文档验证

`python3 scripts/docs/check.py --markdown` 通过。本次没有修改 firmware，也没有执行构建、刷写或真机验收。
