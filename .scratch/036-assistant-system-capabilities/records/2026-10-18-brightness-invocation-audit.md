# 亮度 AI 调用契约：兼容性与执行正确性审计

日期：2026-10-18。结论针对下述源码快照，不代表已经运行在设备上的固件。审计只读；临时材料位于 `/tmp/espocket-invocation-audit-20261018/`，没有修改生产代码或原设计契约。

现有 Owner / System / Provider 分工可以保留，但**目前不能宣称亮度已可供 AI 安全调用，也没有可验证的外部到确认再到 Owner 的端到端链路**。产品入口明确拒绝 Assistant；MCP 库有工具能力，但产品未注册亮度工具，且该依赖链尚未进入当前 lock。开放调用前，最实际的缺口是原始参数校验、可信调用关联、具体参数准入、提交排序和结果保真，不是再设计一套通用能力框架。

## 1. 审计身份与证据边界

- 仓库 HEAD：`d02b58f9d60d91c44495c1e161ca845567a842cb`。工作区有大量既存未提交修改；本次核验的是工作区文件，不把 HEAD 当作全部受审字节。
- 147 个相关输入文件的 SHA-256 清单位于临时材料 `source-sha256.json`，清单自身摘要为 `6614cac71078678b43361268f694b89b5d107b7c067bac2ae5b6519494e11634`。已保存对应源码快照；原始验证输入复核无漂移，后补入源码索引涉及的 UI/helper/test 文件。
- `firmware/dependencies.lock` 摘要：`8265e7a72808bec2455436bbcbc9429f3fa33b966e14e51552f231395332a212`。
- `brightness.cpp` 摘要：`b9650b72344f8725a6574fe6d89c462c9ddcf876a9078038ed141935fafefe0a`；`system_display.cpp` 摘要：`c6fcd97ce5f67ac36056ae1eb6a7444e0fa2a57aa20ced8b9012cc24d76e541e`。
- 现有设计文档 [调用契约提案](../../../docs/development/ai-capability-contract.md) 是待验证主张；本次没有修改它以让审计“通过”。

| 依赖 | 实际本地源码 | 当前 lock | 判断 |
|---|---|---|---|
| Display Service | `0.8.2` | `0.8.2`，component hash `2cd3731644ea9f7b93ad439f8de6210baeb1a85fec7bcfe09a97ec285aabd4be` | 已锁定 |
| Service Manager | `0.8.2` | `0.8.2` | 已锁定；同步等待不等于可撤销已排队工作 |
| XiaoZhi Agent | `0.8.2`，上游 `e9f22576bb4d19ca190a8105134010d514574a6b` | 无此条目 | main manifest 声明了版本，当前 lock 未覆盖 |
| MCP Utils | `0.8.0`，上游 `a077949fb7e3bea9afc0d1c8351160e286dc930d` | 无此条目 | 本地可审源码，不是可宣称的锁定产品依赖 |
| MCP C SDK | `2.0.1`，上游 `001a3a10f668691b175887661c0cc3bf88e7b8d0` | 无此条目 | 同上；SDK 支持不等于产品已使用 |
| esp_xiaozhi | `0.1.2`，上游 `5d75f3f0dc499d9ed4b69284a3741187c2b75a70` | 无此条目 | 同上 |

以上六个组件对随包 `CHECKSUMS.json` 的 246 个文件条目核对，未见已存在文件的摘要不匹配。这证明本地字节与随包清单一致，不证明包来源真实性、依赖已纳入产品 lock 或构建产物身份。

MCP SDK engine 实际支持日期为 `2024-11-05 / 2025-03-26 / 2025-06-18 / 2025-11-25`，因此本报告用 **2025-11-25** 官方规范核对较完整字段。实际连接须以 `initialize` 协商为准；没有抓到真实握手，不宣称设备使用该版本。原提案引用的 2026-07-28 页面不能作为这份 SDK 的兼容证明。

目标 tool calling API 按先前讨论解释为 **OpenAI Responses 的 function tools**。这是目标字段核对，仓库尚无亮度对应的已接通 Responses 适配器、锁定 OpenAI SDK、实际模型或请求配置。Chat App 中有 OpenAI 名称和配置校验，但没有因此构成亮度 tool calling 证据。Chat Completions 的嵌套 `function` 描述及 `tool_call_id` 不能混用。

### 第一手资料与源码索引

| ID | 来源及定位 |
|---|---|
| N1 | MCP [2025-11-25 Tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)；[官方 JSON Schema](https://raw.githubusercontent.com/modelcontextprotocol/modelcontextprotocol/2025-11-25/schema/2025-11-25/schema.json)，`$defs.Tool / ToolAnnotations / CallToolRequest / CallToolResult` |
| N2 | MCP [2025-11-25 Authorization](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization)，Purpose and Scope / Protocol Requirements |
| N3 | OpenAI [Function calling](https://developers.openai.com/api/docs/guides/function-calling)，Defining functions / Handling function calls / Strict mode；[Responses create reference](https://developers.openai.com/api/reference/resources/responses/methods/create)，Function / FunctionCall / FunctionCallOutput |
| C1 | [semantic_contract.hpp](../../../firmware/components/espocket_semantics/include/espocket/semantic_contract.hpp)：13 风险、18 Caller、31 Registration、44 Permission、51 Access、61 LifetimeScope |
| C2 | [brightness.hpp](../../../firmware/components/espocket_semantics/include/espocket/brightness.hpp)：11 结果、20 Adapter、26 回调、31 set；[brightness.cpp](../../../firmware/components/espocket_semantics/src/brightness.cpp)：8 注册、16 准入、36 set、51 写、54 不确定结果 |
| C3 | [system_display.cpp](../../../firmware/components/espocket_system/src/system_display.cpp)：238 装配、249 admission；[system.cpp](../../../firmware/components/espocket_system/src/system.cpp)：468 UI binding、602 invalidate |
| C4 | [shell_quick_settings.cpp](../../../firmware/components/shell_circular/src/shell_quick_settings.cpp)：66 消费 GUI intent；[circular_shell.cpp](../../../firmware/components/shell_circular/src/circular_shell.cpp)：135 GUI subscription；[Settings device.ipp](../../../firmware/components/espocket_settings/src/service/device.ipp)：510 另一个真实 Display client |
| C5 | [agent_xiaozhi.cpp](../../../firmware/managed_components/espressif__brookesia_agent_xiaozhi/src/agent_xiaozhi.cpp)：321 添加 Service tools、339 custom tools、486 engine、496 generate/add |
| C6 | [mcp_utils.cpp](../../../firmware/managed_components/espressif__brookesia_mcp_utils/src/mcp_utils.cpp)：112 schema 转换、158 参数转换、212 结果转换、270 空列表全量导出、313 原始 Service 调用、376 custom callback、477 工具生成 |
| C7 | [esp_mcp_engine.c](../../../firmware/managed_components/espressif__mcp-c-sdk/src/esp_mcp_engine.c)：37 版本、841/862 去重、1311 支持版本、1789 参数解析、2247 普通调用、2322 handler、3628 输入互斥、3777 request context、3897 取消通知、4002 重复检查、4010 authenticated gate |
| C8 | [esp_mcp_tool.c](../../../firmware/managed_components/espressif__mcp-c-sdk/src/esp_mcp_tool.c)：39 结果序列化、257 structured object 校验、372/378 output schema / annotations setter、401 descriptor、502 callback 执行；[esp_mcp_item.h](../../../firmware/managed_components/espressif__mcp-c-sdk/src/priv_include/esp_mcp_item.h)：227 最近 64 个 ID |
| C9 | [esp_xiaozhi_chat.c](../../../firmware/managed_components/espressif__esp_xiaozhi/src/esp_xiaozhi_chat.c)：379 清会话、518 收 MCP、544 本地 chat session 关联；[esp_xiaozhi_mcp.c](../../../firmware/managed_components/espressif__esp_xiaozhi/src/esp_xiaozhi_mcp.c)：40 manager 调用及 response envelope |
| C10 | [display_backlight.cpp](../../../firmware/managed_components/espressif__brookesia_service_display/src/display_backlight.cpp)：32 写入、100 读缓存值、692 百分比校验和 `lround`；[ServiceBase](../../../firmware/managed_components/espressif__brookesia_service_manager/src/service/base.cpp)：416 同步调用、505 异步提交及等待超时 |
| C11 | [Display Function schema](../../../firmware/managed_components/espressif__brookesia_service_helper/include/brookesia/service_helper/media/display.hpp)：384 参数、572 原始 setter；[main manifest](../../../firmware/main/idf_component.yml)：18 Agent 依赖；[lock](../../../firmware/dependencies.lock)：295 Display、336 Service Manager |
| V1 | 既有 [host runner](../../../firmware/components/espocket_semantics/test/test_host_semantics.py)；[test_brightness.cpp](../../../firmware/components/espocket_semantics/test/test_brightness.cpp)；本次实际执行 2 个 unittest 通过 |
| V2 | 临时 `brightness_probe.cpp` + 真实 `brightness.cpp` 编译运行；11 个带断言探针 B01–B11，输出保存在 `brightness-output.txt` |
| V3 | 临时 `sdk_probe.py`：编译真实 SDK tool/property/data 三个完整 C 文件，原样抽取 engine 的参数解析、普通调用与两段 ID cache 函数；结果在 `sdk-output.txt` |

N1 的官方 JSON Schema 原文 SHA-256：`1ffe4c5577974012f5fa02af14ea88df4b7146679df1abaaad497c8d9230ca8a`。N3 function calling 缓存 HTML 摘要：`287e0b754d03a34e74aa8dcaa1f560318ab9269449e01e89209aa5d8cc8f0987`；本次取得的 Responses reference HTML 摘要：`320ddd01e63881517fa526f8f8562347ad6a169b8824994cb968ed4bb308293a`。在线文档会变化，以保存原文为本次证据。

## 2. 实际路径：有完整本地操作，没有完整外部调用

### 已连接的产品亮度链路

`GUI slider → Shell 保存 intent → Owner tick 消费 → System 固定内部 Shell Caller → Brightness::set → admission → before-read → admission / cancellation 重查 → DisplayHelper 同步调用 → Display Service → after-read → BrightnessResult → Shell 显示`

1. GUI 订阅校验 slider 来源并将值限到 10–100，原子合并 intent；不在 GUI callback 做 Display IO（C4）。这是 UI 行为，不是 AI 参数规范；Adapter 接受的合法数值仍是 0–100。
2. System 闭包内部构造 `Caller{ProductUi,"espocket.shell",0}`（C3）。其可信性来自这个闭包的装配来源，而不是该字符串的秘密性。
3. admission 只接受上述 Caller 值，并检查 System 未 stopping、Display binding 有效和 Service available。返回的三个 Permission 布尔值分别是 `{ui,available,available}`；后两者没有证明额外的细粒度 Framework ACL（C3）。
4. Adapter 先校验 finite / 0–100，检查准入和取消，读取前值，再次检查准入和取消，才调用 write（C2）。当前 admission 的 `Access` 不含 `percent`，无法自己按亮度参数判断普通范围或极端值。
5. write 通过选定 output 的公开 Display Service 方法执行，Owner 验证百分比并四舍五入到整数，更新其保存值，调用 HAL，失败恢复其旧保存值；变化后调用保存和事件逻辑（C10）。Adapter 的三次 Service 调用是分开的，不构成跨客户端事务。
6. 写调用返回错误或写后读取失败，Adapter 返回 `Uncertain`，不重试、不发本次变化事件。写前读失败为 `Failed`；拒绝为 `NotExecuted`；提交前取消为 `Cancelled`（C2、V1、V2）。
7. `Succeeded` 的直接证据是“写调用应答且回读得到合法百分比”。UI binding 取 observed 或 detail，未对外序列化五态，也没有 Provider call ID 结果回送（C3）。

**确认这一步在此链路中不存在。**不存在绑定亮度参数的 Dialog、过期判断、确认消费或可信 User Intent / Grant。当前 UI 直接操作的成功不能填补这些空白。

### 本地依赖提供的 MCP 路径及断点

`XiaoZhi 收到 MCP payload → 用本地 chat session 设置 request context → engine 做协议准入/解析 → 已注册 Tool callback → Wrapper → Service 或 custom callback → SDK CallToolResult → XiaoZhi response envelope`

- 收包时采用 `xiaozhi_chat->session_id`，而非直接使用工具 arguments 内的 session；调用 context 设置为 `auth_subject=null, is_authenticated=true`（C9）。这关联了一条 chat 连接，**没有证明发起请求的是本次真实用户意图**，也不等于产品 Scoped Grant。
- engine 有 `request_authenticated` gate、会话初始化状态和近期 ID 检查（C7），但 Wrapper callback 只取得转换后的参数和注册时的静态 Context；没有现成的每次本地意图、确认和 operation 关联（C6）。静态指针可以绑定 Owner，不能自动成为本次可信调用凭证。
- XiaoZhi 启动时从 ToolRegistry 生成已添加的 tools。仓库产品代码检索未见给亮度添加 Service/custom MCP tool 的调用；`display.brightness.set` 仅存在于语义 Adapter 注册和说明中。System / main 也没有将此语义注册转成外部工具的桥接。语义 `Registration` 不等于 MCP `tools/list` 注册。
- 即使未来直接注册 `Service.Display.SetBacklightBrightness`，Wrapper 也会直达原始 Service（C6），绕开 `Brightness` 的产品准入、调用者、读回和五态。**这是可达的错误接法，不是已经发现的设备远程绕过。**空函数列表还会导出全部 Service 方法，应避免使用这个默认值。
- Brightness 对 `CallerKind::Assistant` 目前明确拒绝（C3、B01）。所以本报告不能把上述两个独立链路拼接成一次已经成功的 AI 调用。

## 3. 字段和语义映射表

以下四个证据层级不可互换：**N 规范允许；S 被锁定 SDK 支持；I 当前产品具备；V 已实际验证**。MCP 三个新增组件没有进入 lock，所以 S 列只能报告“本地 SDK 源码支持”，严格的“锁定 SDK 支持”尚未成立；OpenAI 没有目标 SDK 可核验。

| 契约项 | N：MCP 2025-11-25 / Responses | S：本地 SDK 源码能力 | I：当前 ESPocket | V：本次证据 |
|---|---|---|---|---|
| 工具标识/发现 | MCP `Tool.name`，`tools/list`；Responses `{type:"function",name,...}`（N1/N3） | SDK 可生成 descriptor；Wrapper 自动加 `Service.` 或 `Custom.` 前缀（C6/C8） | 有内部 `display.brightness.set`，没有外部工具注册 | V3 真实 descriptor 输出；未抓到产品 `tools/list` |
| 版本 | MCP `initialize.protocolVersion`；业务 schema 版本没有统一标准字段 | engine 支持上述四日期（C7） | 尚无锁定 Provider 握手；内部 `schema_version` 只是提案 | 仅源码核对；无握手验证 |
| 描述/标题 | MCP description/title；Responses description 说明用途 | SDK 支持；Wrapper 使用 FunctionSchema description | Registration 无 JSON descriptor | V3 生成 description；提示文案不证明执行 |
| 参数定义 | MCP `inputSchema`；Responses `parameters`，并显式选 `strict:true`（N1/N3） | Wrapper 将 Number 转 FLOAT；SDK 宣告 object/required/禁止额外属性；未等价执行（C6/C7/C8） | C++ 入口只拿到 double，无原始 JSON | S02–S08 证明类型、额外字段、大小写和省略参数的缺口 |
| strict | MCP 无同名的 OpenAI strict 开关；Responses strict 要求每个 object 禁止额外属性、属性全部 required，optional 用 nullable（N3） | Wrapper 不产生 Responses tool；SDK schema 不是完整 JSON Schema 验证器 | 未实现 Responses seam | 未向 OpenAI API 提交；不能宣称服务端接受或模型遵循 |
| 身份/请求关联 | MCP JSON-RPC `id`、Responses `call_id` 是响应关联；不授予设备权限 | engine 有 session/auth context 和 cache；Wrapper 不将完整逐次关联传给 callback（C6/C7/C9） | Caller 可构造；System 只内部装配 Shell Caller，无 Assistant trusted context | B01 拒绝 AI；B02 复制 Caller 值可通过模拟准入，未证实远程可伪造 |
| 权限要求 | 两种 Tool 核心描述均没有 ESPocket 的 `Permission`、Grant 或 `confirmed` 标准字段；MCP HTTP OAuth 是另一个传输层面（N1/N2/N3） | engine authenticated gate 不是产品参数授权 | Permission 是可信 admission 的运行时结论（C1/C3） | V1/V2 证明 AND 准入及拒绝；未验证真实用户目标 |
| 风险/执行方式 | MCP annotations 为可选提示；Responses 基础 function tool 没有等价风险授权字段（N1/N3） | SDK 支持 annotations setter，Wrapper 未调用（C6/C8） | 静态 Reversible；无参数化风险及 Allow/RequireConfirmation 等决策 | V3 可序列化提示；没有风险策略运行证据 |
| 确认/过期/消费 | 不能从标准 tool call 或提示推导出本机精确确认；需本地运行时实现 | SDK tasks/elicitation 能力不等于 ESPocket 本机确认 | 现有 Dialog 基础设施未绑定亮度；无 TTL/单次消费 | 不存在的实现不记为测试通过 |
| 返回结果 | MCP content + 可选 object `structuredContent` / `outputSchema` / `isError`；Responses `function_call_output` 的 `output` 可装 JSON 字符串（N1/N3） | SDK ex callback 支持；Wrapper 却把错误转普通 bool false，object 也只转文本（C6/C8） | Brightness 五态在 C++；未有 Provider 映射 | V3 `false` 文本且 `isError:false`；ex 能产生结构结果但不自动校验 outputSchema |
| 错误分层 | MCP 找不到工具等用协议 error；工具执行错误用 result.isError。五态是内部扩展，不是协议枚举（N1） | 基础 callback 的 false 不触发 isError；ex 可以显式设置 | Adapter 已区分未执行、写前失败和写后未知 | B07/B08 验证 Uncertain；V3 验证 envelope，未跑真实 Wrapper |
| 重复/取消/幂等 | 协议 ID 与取消通知不保证业务只执行一次；idempotentHint 也不授权重试（N1） | 最近 64 ID、会话清理；取消信息没有接入 Brightness cancelled callback（C7/C9） | Adapter 无 operation ID；自身取消回调是可选接口，System UI 不传 | D01/D02 缓存及淘汰；B03 两次 Write；B04–B06 撤销/取消边界 |

补充：Responses 当前 reference 还存在 `allowed_callers` / 输出 `caller` 等字段，其 direct/programmatic 调用上下文不能直接映射成 ESPocket 的 ProductUi/Assistant/App 权限身份。本次只审基础 function tool，不引入这些可选能力。工具名采用明确的双向映射，例如内部 `display.brightness.set` → 对外 `display_brightness_set_v1`；不能直接把所有点替换为下划线而不检查冲突。该映射是建议，不是产品现有注册，也不把未实测的名称约束写成 API 拒收结论。

### 权限、风险究竟放在哪里，谁执行

| 内容 | 声明/决定位置 | 执行责任 | annotations 能证明的范围 |
|---|---|---|---|
| 亮度的目标、取值约束、静态副作用与取消边界 | 真实 Owner 的亮度语义定义；当前有 Registration/Reversible 与 typed set | Brightness / Display 校验并执行 | 只能表达工具作者给客户端的行为提示 |
| 哪些用户目标/Caller 可以操作，什么参数需确认 | System 的可信产品装配；必须拿到经过校验的本次 percent、target 等事实 | System 逐次评估；Owner 提交时检查与消费相关准入 | 不能证明存在 Grant、参数匹配、确认未过期或权限未撤销 |
| 单次确认、Owner 代次、取消与提交的排序 | 现有操作关联及 Owner 提交序列；Core 保持 Dialog 身份，Shell 呈现 | 不交给模型、Settings 页面或客户端自行决定 | 不能证明执行方式被落实 |
| 标准协议字段、ID 关联、结果 envelope | Provider seam | Provider 校验报文并保真转译 | 合法 JSON / schema 也不证明副作用正确发生 |

权限**要求**与风险应在内部显式定义，但不用另建权限数据库，也不用给模型一个 `permission` 参数。当前 Registration 只表达静态风险，Permission 是三个布尔结论；两者都未承载提案的完整具体参数策略。

对亮度 setter，`readOnlyHint:false` 和本地选定输出对应的 `openWorldHint:false` 可以作为已核实描述；`destructiveHint:false` 的规范含义是“仅增量添加”，不能因为亮度可逆就这样标。保留保守默认即可。`idempotentHint:true` 须核实全部副作用；即使同一个百分比第二次没有追加写入，旧请求重放也可能覆盖用户后来的选择，不能据此恢复旧权限或盲目重试。C10 的同值短路仅是 Owner 层的一部分证据。

MCP N2 的 authorization 本来就是可选的传输授权规范，针对 HTTP 时有具体要求；XiaoZhi 的替代传输不能因 engine 设置 authenticated 就声称完成了 MCP OAuth，也不必为了本地亮度额外建设 OAuth server。

## 4. 最小报文与实测差异

### 从真实 SDK 生成的最小 descriptor

临时回调只模拟“返回 false”，输入属性按 Wrapper 对 Number 的真实构造方式建立；未注册到产品，也不是设备抓包。以下 descriptor 与 CallToolResult 内体由未改动 SDK 序列化器生成。

```json
{"name":"display.brightness.set","description":"Brightness audit temporary tool","inputSchema":{"type":"object","additionalProperties":false,"properties":{"percent":{"type":"number"}},"required":["percent"]}}
```

测试把标准 call 中的 arguments 交给原样抽取的 engine 普通调用函数：

```json
{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"display.brightness.set","arguments":{"percent":"60"}}}
```

**实测 callback 收到 percent=0，并被调用一次。**把返回 bool false 交给真实 SDK 产生：

```json
{"content":[{"type":"text","text":"false"}],"isError":false}
```

宿主 stub 仅为上述内体补 JSON-RPC `jsonrpc/id/result` 外壳；engine 顶层解析、initialize、transport、认证和真实 Wrapper 不在这次运行中。Wrapper 的“业务失败 → bool false”转换是 C6 的源码证据，不能冒充已编译验证的 Wrapper 行为。

这说明：普通 JSON 中的类型错误可能被转换成一个**合法但意思不同的亮度数值**；转换后再在 `Brightness::set(double)` 检查 0–100 已经太晚。现有 Assistant 拒绝门仍在，不据此声称设备已经可远程熄暗。

真实 SDK extended callback 的另一组输出为：

```json
{"content":[{"type":"text","text":"{\"status\":\"Uncertain\"}"}],"isError":true,"structuredContent":{"status":"Uncertain"}}
```

这证明不必为了保留五态更换 MCP 协议；但只注册 outputSchema 不会自动执行结果校验。本次将 schema 改为要求缺失的 `missing` 属性后，SDK 仍序列化同一结果。服务器仍须履行 N1 的 schema 一致性要求。

### Responses 的目标 fixture：仅规范核对

下面是尚未实现的最小映射示例；不能把内部 `input_schema/schema_version` 或 MCP annotations 原样附上。

```json
{
  "type":"function",
  "name":"display_brightness_set_v1",
  "description":"Set the selected display brightness percentage; local policy is enforced by the device.",
  "parameters":{
    "type":"object",
    "properties":{"percent":{"type":"number","minimum":0,"maximum":100}},
    "required":["percent"],
    "additionalProperties":false
  },
  "strict":true
}
```

对应模型调用与回传形状：

```json
{"type":"function_call","name":"display_brightness_set_v1","call_id":"call_demo","arguments":"{\"percent\":40}"}
```

```json
{"type":"function_call_output","call_id":"call_demo","output":"{\"status\":\"Uncertain\",\"detail\":\"write_timeout\"}"}
```

`call_demo` 是演示值，status/detail 是 ESPocket 内部数据。没有 OpenAI API 请求、模型快照或完整 JSON Schema validator 验证；数值关键字的模型支持、实际 API 接受和网络往返均未证实。strict 约束模型生成的形状，不能替代设备对原始参数、权限和提交的验证。上下文重放也不能把这份调用 ID 变成授权。

五态建议采用以下固定映射。这是 ESPocket 亮度 seam 的内部约定，MCP 只标准化 envelope，没有规定这五个枚举或要求所有非成功业务结论都采用同一 isError 值。Responses 基础 function_call_output 没有对应的顶层 isError，保留 output 内的业务状态即可。

| 内部终态 | 本次亮度证据范围 | 建议 MCP result.isError | Responses output |
|---|---|---|---|
| Succeeded | Owner 写应答 + 合法回读，可能经过归一化 | false | status + requested/observed，不扩大成整个用户目标成功 |
| NotExecuted | Adapter 的参数/准入拒绝，未提交 | true | 同一 status + 稳定拒绝原因 |
| Failed | 提交前读取等失败，已知尚未写入 | true | 同一 status + 失败原因 |
| Cancelled | 在确定提交点之前取消，已知未写入 | true | 同一 status；提交后不能这样声称 |
| Uncertain | 写调用失败或写后回读失败，不能判断效果 | true | 同一 status + unknown 原因，禁止自动重试 |

原始报文在 dispatch 前已不合法，仍可走协议错误；这与 Adapter 已受理后给出的业务终态分开。`waiting_confirmation` 只表示进度，不映射成 Succeeded，也不通过增加第六个终态掩盖传输无法延迟完成的问题。

## 5. 关键执行不变量与验证

V1 使用既有测试设施；V2 直接链接真实 Brightness；V3 使用真实 SDK 实现与有限 host support。探针通过意味着**观察到表中现象并满足断言**，其中也包括对缺口的反例，不意味着安全验收全部通过。

| 不变量或边界 | 源码与验证证据 | 审计判定 |
|---|---|---|
| 未获准 Assistant 不应产生读写副作用 | C3；B01 的生产等价 Caller 谓词：NotExecuted、writes=0；V1 | Adapter 边界已验证；没有运行完整 System 装配或远程请求 |
| 不能把调用者自报身份当 authority | C1 的 Caller 可构造；B02 用复制的 Shell Caller 得 Succeeded、writes=1 | 可信来源必须由边界保证；不是已证实的远程伪造漏洞 |
| 原始参数必须按已声明的 schema 严格解释 | S01 正常 40；S02 string、S03 null、S04 bool 均调用 callback 且 parsed=0；S05 多余 confirmed 被忽略；S06 大写 PERCENT 被接受 | 本地 SDK 未实现此不变量；额外 confirmed 没有被当权限使用，但也未按提案拒绝 |
| required 与范围须运行时成立 | S07 `{}` 阻止 callback；S08 整个 arguments 省略却调用并取 0；S09 Number FLOAT 未声明范围而传入 101 | required 执行不一致；101 可由 Adapter 拦住，但错误类型变 0 无法在 double 层恢复 |
| 确认必须绑定确切操作，参数变更不沿用 | C1 Access 无 percent，C2 set 无准备/确认引用，C3 无 pending 关联 | 尚无该机制；不能以不存在流程的模拟通过替代产品证明 |
| 过期、Owner 代次变化、会话结束须使未提交授权失效 | 当前只有 lifetime handle 和 availability；无确认 TTL/operation/session generation | 授权层未实现；协议 session TTL 也不能代替操作授权期限 |
| 相同业务操作不得因重复回调重复提交 | B03 两次 set 调用 Write 两次；D01 同 session ID 命中；D02 64 个后续 ID 淘汰旧项 | SDK cache 不是业务 exactly-once；不是所有重复的相同百分比都应禁止，新的用户请求须可执行 |
| 撤销早于最终检查时不提交 | B04 在 before-read 撤销，NotExecuted、writes=0；V1 | 已验证此检查点 |
| 撤销/取消与提交须有同一确定排序 | B05/B06 用 semaphore 在最后一次判定读值后暂停，外线程撤销/取消，再返回原 false/true 判定，最后仍写入一次并 Succeeded | 两次检查本身不提供原子提交；缺少已消费/已提交状态，不能可靠回答谁赢了 |
| Owner invalidate 后不得有新的 Adapter 操作 | C2 set/read/invalidate 共用 mutex；B11 并行 invalidate 后的新 set 被拒绝、总 writes=1 | Adapter 生命周期串行成立；不等于全系统所有 Display client 都被此锁覆盖 |
| 已排队/提交的副作用不承诺取消或回滚 | C10 同步超时未撤销已投递任务；B10 用“入队后返回 timeout”的 backend 模型，invalidate 后仍可完成旧工作 | late effect 是源代码允许的情况；B10 只验证 Adapter 不管理后端队列，不证明真机调度时序 |
| 写后结果未知须保留 Uncertain，不自动重试 | B07 已生效后返回 error：Uncertain、writes=1；B08 写成功后 readback error：同样 Uncertain；均无事件 | Adapter 已验证；Provider 未有保真映射 |
| Succeeded 不能超出实际证据 | B09 请求 80、注入 Owner 回读 79 仍 Succeeded；C10 实际 Service 对 double 做 lround，read 返回保存值 | 保留现有可归一化语义；不承诺精确设到 80、不等于物理亮度测量 |
| 事件不冒充因果或全局订阅 | C2 仅在 before/after 不同且 ObserveEvent 准入时附一次 event；Settings 也直接写同 Service（C4） | 单 Adapter mutex 不能阻止其他 client 在多次读写之间插入；BrightnessChanged 不证明全部变化由此请求引起 |

B05 的确定性调度是：`admission 读取 grant=true → 暂停 → 另一线程 revoke=false → admission 返回已读值 → write`。B06 把同样调度放在最后的 cancelled callback。它们直接反驳“检查越靠近 write 就等于提交原子性”，没有依赖概率性竞态或硬件故障注入；但当前产品不开放 Assistant，不能据此将 UI-only 代码定性为已发生的越权。

现有 Service 将读回值取自 `output.backlight_brightness`。这足以证明 Owner 报告的设置值；不能证明光学输出、用户此时可见、亮度校准、掉电后已持久化，或其他客户端稍后不会改变它。也不能将注入的 80→79 归一化行为描述成当前锁定 Service 对整数 80 的实际量化规则。

### 复现方式与测试材料

在仓库根目录运行基线：

```bash
python3 -m unittest discover -s firmware/components/espocket_semantics/test -p 'test_*.py' -v
```

本次结果：2 tests，OK。使用 Apple clang 21.0.0，C++23 / pthread。

临时材料完整保留探针、生成脚本、host stubs、原始输出、受审源码快照与规范原文。解开随附临时证据包至 `/tmp/espocket-invocation-audit-20261018/` 后，可离线重跑：

```bash
clang++ -std=c++23 -pthread \
  -I /tmp/espocket-invocation-audit-20261018/snapshot/firmware/components/espocket_semantics/include \
  /tmp/espocket-invocation-audit-20261018/snapshot/firmware/components/espocket_semantics/src/brightness.cpp \
  /tmp/espocket-invocation-audit-20261018/brightness_probe.cpp \
  -o /tmp/espocket-invocation-audit-20261018/brightness_probe
/tmp/espocket-invocation-audit-20261018/brightness_probe
ESPOCKET_AUDIT_REPO=/tmp/espocket-invocation-audit-20261018/snapshot \
  python3 /tmp/espocket-invocation-audit-20261018/sdk_probe.py
```

V3 原样抽取 `esp_mcp_tool_args_cb / esp_mcp_do_tool_call / esp_mcp_is_duplicate_request_id / esp_mcp_remember_request_id`；RTOS mutex 换成 pthread，日志为空，reply 函数仅包装结果，auth/transport 没有被替身“验证通过”。host support cJSON.c 摘要为 `607e756460fa0de37d20a7a9181f2de29c97bfb7ce5a0e6c2f548243836cd852`。`engine-extracted.c.inc` 摘要为 `f34554735182568ddf2c438abe8a219c736132bf9e1c1a2e3ee60541d07fcab7`；`sdk-output.txt` 摘要为 `6fcc6c563f2b5d0b9f06a4c6567920c6182bf3707caeec816f500e747bb20ba3`；`brightness-output.txt` 摘要为 `a3067a9bb6b3a190805d2cad7cbaa06ac267abacf6340e467a0d857eca11d3e4`。

本次没有全固件构建、烧录、物理亮度测量、真实触屏确认、断网/重连抓包、设备并发或 Responses API 往返。没有把 SDK test_apps 的存在当成已运行的证据，也没有对全部 MCP 能力作合规认证。

## 6. 按必要性排序的最小修改建议

以下是后续实施建议，本次均未修改。最小目标始终是一条亮度链路，不要求预建全部能力的通用框架。

### 必须修复才能接入

| 顺序 | 解决的实际问题 | 最小改动 | 验收及停止条件 |
|---|---|---|---|
| M1 固定实际 Provider/协议与一条工具路由 | 当前未接通且依赖未被 lock 覆盖，无法复现产品行为 | 对实际选用 Provider 解析并锁定依赖；只显式注册选定输出的亮度语义工具，调用现有 Brightness；禁止借此直接导出 Display Service | 留下匹配固件/lock 的 initialize、tools/list、一次 call/result；断言无原始 setter 旁路。没有实际 Provider 时停在未开放状态，不凭本地库存在放行 |
| M2 在有损转换前严格验证亮度原始参数 | 字符串/null/bool 可变成 0；未知字段被忽略 | 在现有 Provider 收包 seam 对这一工具校验原始 JSON：精确且唯一的 percent、number、finite、范围、无额外字段；缺省拒绝。不能仅在已转成 FunctionParameterMap 的 custom callback 内补查 | 将 S02–S08 变为零 Owner 调用；超范围仍零写。验证成功即停，不为这一字段引入通用 schema 引擎 |
| M3 可信关联及按参数授权 | 自报 Caller、连接 authenticated 和工具可见性都不证明本次用户许可 | 在现有操作记录关联可信会话代次、本地用户目标、Provider call ID 与设备 operation ID；业务参数不能写 Caller/Grant。让亮度的可信准入取得 validated percent 和选定目标 | AI 无目标、伪造 caller/confirmed、旧会话均零写；普通/极端阈值未有依据前，相关写入保持拒绝，不由模型填风险等级 |
| M4 确认绑定、过期、单次消费 | 无法证明“用户批准的就是执行的参数”，也挡不住重复确认 | 仅对亮度保留不可变的参数/target/Owner 代次/期限关联，用已有 Core Dialog 的真实选择回调；参数改变重判，monotonic 期限到点失效；重复同 operation 返回已有进度/结果，参数不一致拒绝 | 确认后改参、过期、Owner/会话结束、二次回调均零额外写。若 Provider 不能延迟完成，需确认范围继续拒绝；不能阻塞输入等待确认或把 accepted 当终态成功 |
| M5 给撤销/取消/确认消费与 Owner 提交一个共同排序点 | 二次检查与 enqueue 之间仍有窗口；后端可能排队后超时 | 在现有 Owner 提交序列内完成最后校验、确认消费和提交状态转移；撤销/取消走同一关联的同步边界。明确何时算不可撤回，超过此点返回已提交/TooLate 语义，等待实际结果或 Uncertain | 用 B05/B06 的屏障验证：先撤销则零写，先提交则不声称 Cancelled。覆盖排队 timeout 后迟到完成；做到此处即停，不要求硬件回滚或新事务管理器 |
| M6 结果完整送回 | Wrapper false 会丢失 Failed/Uncertain，模型可能错误重试或报成功 | 亮度路径直接保留五态并序列化；MCP 用已有 ex callback 或同等窄 seam 输出 structuredContent + text，并一致设置 isError；Responses 将同一业务结果放 output，按原 call_id 匹配。拒绝/取消等不应冒充 JSON-RPC 协议损坏 | B07/B08 在最终报文仍为 Uncertain，无自动第二次写、无成功宣称。成功只说 Owner 观察值；按该工具公布的 outputSchema 验证固定结果形状即可 |

M4/M5 是开放“需要确认的亮度范围”的门槛；如果先只接入有证据支持的直接执行范围，必须显式拒绝尚未实现的确认路径。这样是缩小**开放集合**，不是将已同意的产品能力删掉或将确认降级成模型判断。M1–M6 可以在既有 009 的准入、结果与 Provider 工作中完成，不需要另起实施体系。

### 可低成本补齐

| 投入 | 实际收益与最小改动 | 停止条件 |
|---|---|---|
| requested / observed / reason / operation correlation | 在 Provider 固定亮度结果中保留请求值、Owner 回读值和稳定原因；缺失值保持缺失，未知不造 observed。无需重定义当前 Succeeded | 模型最终输出不把 79 说成精确 80；回归现有 UI 调用无损即可 |
| 保守的行为提示与固定名字映射 | 附上经核实的 readOnly/openWorld 提示，省略未知幂等声明；显式工具名映射并检查冲突 | descriptor 与实际唯一亮度工具一致；不建设 annotations 风险推理系统 |
| 将本次少量反例留在既有测试入口 | M2–M6 实施时复用现有 host runner，保留类型变 0、重复确认、提交排序、写后未知等行为测试；补最少 request ID / phase / result 关联日志，不记录秘密 | 新边界有针对性回归证据即停，不扩成通用测试平台或全部设置矩阵 |

### 应延后

| 项目 | 为什么此刻不划算 | 继续投入/停止条件 |
|---|---|---|
| 全量 MCP tasks / elicitation / OAuth / 多 Provider 兼容 | 本次只需证明一条亮度链路；SDK 有接口不等于目标客户端会协商支持，更不等于本机确认 | 仅实际选用 transport/client 的最小延迟回传确有阻塞时核验相应功能；否则不实现 |
| 持久化 exactly-once、跨重启结果恢复、通用 Grant/operation 库 | 没有已接通的单条 action，先做耐久调度会引入独立状态和恢复责任 | 当前会话内有限 pending/结果关联先正确；重启撤销未消费授权、旧动作不重放。出现实际耐久任务需求再评估 |
| 精确物理亮度、全局观察事务、统一所有 UI 写入口 | Service 读回是设置值，用户没有要求光学测量或全系统串行快照；多个真实 client 已存在 | 本次准确报告 observed 和不确定性即可；仅当产品承诺精确视觉效果/强因果时再补 Owner 支持 |

### 不值得做

| 项目 | 判断及停止条件 |
|---|---|
| 用 annotations、strict、description 或模型推断替代权限与确认 | 无法解决任何实际授权边界；无论提示多完整都停止这条路线，执行依赖本地可信事实 |
| 为“都符合标准”新增第二套 registry、AI manager、通用 execute(JSON) 或权限数据库 | 现有 Brightness、System 装配、Provider 与 Core Dialog 已有职责归属；没有第二个真实样本证明抽象收益。完成一条链路后停止 |
| 把所有 Settings/Display 方法注册出去再打风险标签 | 会绕开语义边界，尤其空函数列表默认全导出；停止批量导出，只允许显式亮度工具 |
| 为亮度追求数学上的永久 exactly-once、未知结果后自动补偿/重试 | 不能从传输 ID 证明物理效果，旧请求也可能覆盖新人工操作；保持 Uncertain、提供新读取事实，除非新的用户意图明确要求再次执行 |

## 7. 审计验收记录

- 既有语义测试：2/2 通过。
- 真实 Brightness + 注入 backend：B01–B11 共 11 个探针断言通过；其中 B05/B06 是缺口反例，B10 仅为队列 backend 模型。
- 真实 SDK serializer/property/data + 抽取 engine：9 组参数输入、2 组 cache 边界、extended result/object 限制及 outputSchema 不执行的探针断言通过。没有把这些计为产品端到端通过。
- 全仓 Markdown 检查已通过，共 483 个文件；初轮并行任务阻塞及检查过程由审计 ticket 记录。范围空白检查无误，147 个输入无漂移；本报告不改变设计提案身份或任何 firmware 实施状态。
