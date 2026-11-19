# 系统能力调用契约

本文定义基于既有 `espocket_semantics` 的系统能力契约。产品范围见 [AI Native](../design/product/02-ai-native.md)，所有权见 [AI Native 架构](../design/architecture/07-ai-native.md)。本契约面向系统装配、能力 Owner 与 Provider Adapter，独立于模型供应商及 MCP 等传输协议。目标规则与当前锁定接入的具体限制分别说明；实现、构建和验收状态由 [009](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F009-ai-native-foundation%2F%22) 的票与记录持有。

## 当前锁定接入

`AssistantRuntime` 是产品会话装配，复用既有 AgentManager 与单个 Assistant worker；它不持有第二个云端 Conversation。Chat 只绑定同一会话的呈现。`attach`/`detach` 不开麦，`start`/`resume` 才申请语音，`pause`/息屏暂停语音，`end` 撤销未提交工作。打开控制先暂停，关闭控制不自动恢复收音。未核实的实体 AI 键接线保持禁用。

System 装配以下 28 个明确操作，不按 Service 方法或 Settings 页面批量导出：

| 范围 | 稳定操作名 |
|---|---|
| 设备 | `device.snapshot`、`device.name.set`、`system.restart` |
| 屏幕 | `display.brightness.get/set`、`display.wake/sleep`、`display.timeout.set` |
| 声音 | `audio.snapshot`、`audio.volume.set`、`audio.mute.set`、`audio.stop` |
| 时间与偏好 | `time.zone.get/set`、`preferences.get`、`preferences.theme.set/language.set` |
| 导航 | `apps.list`、`navigation.snapshot`、`app.launch`、`navigation.home/back`、`settings.open_page` |
| 个性化 | `watchfaces.list`、`watchface.select`、`cards.get/set` |
| 调用观察 | `invocation.result` |

这里的 `get/set` 写法表示两个独立操作名。输入声明由 `assistant_capability.hpp/.cpp` 集中维护；Provider 原始参数只解析一次为 `CapabilityRequest` 和封闭的强类型 variant。Owner 工作与结果保持类型化，JSON 只用于协议呈现和既有 Service 自身要求的传输。所有写操作要求绑定具体参数、实际 Core Dialog ID 的本机确认，期限 30 秒；本接入没有可靠的远端用户目标证明，因此不启用普通设置免确认，也不从模型文本建立 Grant。

范围约束以真实 Owner 为准：亮度 10–100%，超时为 0/15/30/60/120/300 秒，主题为 `dark/light`，语言来自实际 GUI 支持列表，时区为 Settings 支持的六个稳定值。App 必须可见且获准；Back 绑定真实 Running Instance 与原页面，导航受理后必须观察到达才报告成功。主题/语言分别返回当前与已保存值，并明确重启需求。`audio.stop` **仅请求 URL/file AudioPlayback 停止**，成功事实是该 Owner 的请求已确认；结果明确 `scope=url_file_playback` 和 `decoder_affected=false`，不代表停止 Mario 或 Agent 的 Decoder。播放静音/音量仍经实际 AudioPlayback 控制 Owner。

语音启动通过真实 Audio Owner 的 `only_if_idle` 准入；既有 URL 播放、延迟任务、暂停队列或 Decoder 占用时拒绝，不先 Stop 原播放，也不以一次 Idle 快照充当预约。自动暂停/恢复原播放尚不由此承诺。硬件打断、防回音与声学效果另行验收。

XiaoZhi 接入复用锁定 MCP SDK 的 Custom Tool callback：每个 `Custom.ESPocket.<operation>` 接收一个严格 JSON 对象字符串 `arguments`。该 SDK 映射不是新建完整 MCP server，也不表示已接通 OpenAI function calling。可信 Session 与 Provider registration lease 由装配建立，不能从参数自报。Stop/Stopped/Activate 退休旧 registration；旧 callback 捕获原工具 Context，不能借重新注册的新 Context。lease 一直传到真实 Owner claim，claim 与 revoke 线性排序；确认通过后、尚未提交的排队工作仍可取消。已 claim 的副作用继续由原 Owner 完成并发布真实状态，不复活旧会话授权。

读取也返回有界 Invocation ID，随后用 `invocation.result` 查询；`Queued`、`WaitingConfirmation`、`Running` 和 `Accepted` 都不是成功。Core tick 主动推进 Accepted 观察；到达未被观察到时终结为 Uncertain。最多保留 8 个调用，未终态不能被缓存淘汰；Provider 队列最多 8 个，Assistant 命令队列 4 个。枚举 App 最多 64、表盘最多 32，条目字节另有限制；统一输出在构造前限制字符串 8 KiB/条目 128，最终 JSON 上限 16 KiB，超限明确返回未核实状态，不静默截断。

锁定 SDK 不提供可用于这条路径的可信稳定网络 tool-call 去重身份。每次新远端写调用都需要新本机确认，不宣称网络重传 exactly-once，不自动重试写入；同一内部 Invocation 的结果查询不再次执行。传输超时保留“不自动重试”的明确结果。

所有 Service/Storage 等待在既有单个 Assistant worker，栈预算为 PSRAM 8 KiB；Core 只做有限导航、GUI 与结果发布。普通 `end` 不等待 Service。System 完整 stop/deinit 需要等该 worker 退出后再销毁 Owner，可能等待既有 Service timeout；它不构成普通会话关闭或 PWR 路径的同步等待承诺。Card 与 Watch Face 持久化沿各自真实 Owner 的有界序列执行，Session End 不撤销已提交存储，Watch Face 序列在旧 Shell 的保存回调仍存活时跨 Shell 重建复用。保存失败或可能部分写入时报告 Uncertain，不宣称旧值一定完好。

Device、AudioPlayback、SNTP 的每次 worker 调用都持有真实 ServiceBinding，包含失败路径在内按作用域释放；注册存在不等于 Service 正在运行。必要的 Service 生命周期启动只建立获准查询依赖，不触发扫描、连接、播放或收音，不常驻持有音频硬件来掩盖停止窗口。

默认关闭的 `CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST` 只在 Developer Mode 暴露固定 `acceptance.assistant` 验收命令。它运行固定的静音 Owner 用例，经真实 Core Dialog 与既有触摸输入适配确认，不接受任意 operation/args，也不作为 AI 能力注册。普通产品候选关闭该选项。该测试不启动麦克风或 Agent，不能替代真实云端 MCP、语音、声学与实体键验收。

## 固定术语

System 的 AI 核心概念固定为 `Assistant`、`Session`、`Capability`、`Owner`、`Confirmation` 和 `Invocation`。应用只接触 `Assistant Session`、`Assistant Control` 和 `Assistant Snapshot`；`attach`、`detach`、`start`、`pause`、`resume`、`end`、`snapshot` 是这些应用概念的操作，不是新的生命周期对象。

`Confirmation` 是 `Invocation` 的阶段，`Result` 是 `Invocation` 的结果字段。`AgentManager`、Storage、AudioPlayback、Core Dialog 和各种 Adapter 是既有服务或实现部件，不是 Assistant 概念。`Context`、`Action`、`Event`、`Permission`、`User Intent`、`Scoped Grant`、`Action Risk` 和 `Capability Discovery` 继续作为 Capability 契约属性或 System 策略输入，不建立对应的公共运行时对象。

新文档不要新增 `Semantic Registration`、`Capability Registration`、`InvocationContext`、`AdmissionDecision` 或 `ExecutionMode` 作为公共概念；需要表达时，直接描述 Capability 声明、调用关联、准入结果或具体执行策略。

## 契约分工

| 契约 | 声明或维护者 | 调用方获得的保证 |
|---|---|---|
| 能力定义 | 真实 Owner / 聚焦 Adapter | 稳定 identity、类型化输入输出、目标、约束、风险基础、结果与生命周期 |
| 产品暴露和执行策略 | System 装配 | 哪些能力可发现；具体请求允许、需确认、拒绝或不可用 |
| 可信调用关联 | System 入口与 Provider 接入 seam | 实际 caller、有效会话/轮次/请求、用户目标或 Grant、期限与取消关联 |
| 业务准备和提交 | 真实 Owner / Adapter | 严格校验、影响事实、提交前重查、串行化及权威结果 |
| 确认交互 | System 编排、Core 持有 Dialog、Shell 呈现 | 用户选择只能消费一次，并绑定实际目标和具体参数 |
| Provider 工具映射 | Provider Adapter | 受控 JSON 与内部类型转换、工具请求和内部调用关联、进度与最终结果投影 |

不增加全局 AI Manager、能力状态库、权限库、事件总线或第二个 Conversation Owner。System 可以枚举已装配 Owner 的获准描述和临时句柄，不能复制它们的业务状态或把发现结果持久化为执行资格。

## 能力定义

沿用 `Context / Action / Event` 作为 Capability 契约属性，不要求每项能力同时具有三种属性。`capability_id`、Owner、lifetime 和 operation ID 作为 Capability 的声明元数据保留；参数 schema 与每个操作的结果语义作为具体 Adapter 的配套定义。一个 Capability 未来有多个 Action 时逐项描述，不用大量可空字符串预留所有可能接口。

每个可暴露操作至少定义以下内容：

| 字段或规则 | 含义 |
|---|---|
| `capability_id`、`operation_id`、`schema_version` | 稳定产品名及 schema 版本；不兼容变更使用新主版本，不原地改变旧参数含义 |
| Owner 和 lifetime | System/Shell/Service 跟随实际 Owner；App 绑定 Running Instance，停止后旧引用全部失效 |
| 输入与输出类型 | 字段、类型、单位、必填、范围、枚举、长度和输出上限；严格拒绝未知字段、NaN/Inf、隐式类型转换 |
| 目标规则 | 单一绑定目标或获准稳定 target ID；目标解析后绑定真实 Owner 代次，禁止任意 GUI、GPIO、路径或 Service 名 |
| 风险与影响 | 静态风险基础及 Owner 对本次参数给出的影响事实；实际确认由 System 决定 |
| 结果语义 | 此操作成功究竟承诺什么；当前生效、已保存、需重启和导航到达分别描述 |
| 提交与取消 | 提交边界、提交前可取消点、提交后是否有真正取消接口；无接口不声称能够回滚 |
| 重复与观察 | 绝对设置优先；如何查询已提交结果、是否支持安全重试、Event 的覆盖范围与顺序 |

Discovery 只返回调用者可发现的描述，不携带状态、凭据或授权。动态的当前值另走获准 Context；发现能力不启动 App、扫描网络或申请音频。

例如亮度操作的协议无关内部描述如下；`schema_version`、`input_schema` 是本契约的示意字段，不是可以直接发送给 MCP 或 OpenAI 的标准 Tool 对象，也不是新的固件配置文件格式：

```json
{
  "name": "display.brightness.set",
  "schema_version": 1,
  "input_schema": {
    "type": "object",
    "properties": {
      "percent": {"type": "number", "minimum": 0, "maximum": 100}
    },
    "required": ["percent"],
    "additionalProperties": false
  }
}
```

物理范围与产品准入范围不同。schema 的 0–100 只表达值域，不能据此认定任何亮度都允许直接执行。产品尚未确定的极端参数路径不开放。Owner 的合法量化/归一必须事先声明并回传实际值，不得静默截断名称或把不支持的超时档位取近似值。

Provider 的每个工具名在本次连接中固定映射一个受支持版本；版本选择由装配/适配完成，不从模型参数接受新 schema 或执行函数。不能让同名旧工具在重连后悄悄改变语义。

## MCP 与 function calling 的映射

内部能力定义为单一来源，Provider Adapter 生成目标协议要求的工具对象；字段命名相似不代表已实现完整 MCP server 或任意供应商 API。以 [MCP Tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools) 和 [OpenAI function calling](https://developers.openai.com/api/docs/guides/function-calling) 为例：

| 内部语义 | MCP Tool | OpenAI Responses function tool |
|---|---|---|
| 操作名和说明 | `name`、`description`，可加 `title` | `type: function`、`name`、`description` |
| 输入 schema | `inputSchema` | `parameters`；建议 `strict: true` |
| 输出 schema/事实 | 可选 `outputSchema`，结果放 `structuredContent` 并按版本兼容提供 text | 通过关联 call ID 的 function-call output 返回序列化业务结果；不自创 function tool 顶层 `outputSchema` |
| 行为提示 | 可选 `annotations` | 不直接复制 MCP annotations 到 function tool；遵守目标 API 允许字段 |
| 内部 schema 版本 | 由 Adapter 绑定工具版本，不把内部字段随意塞进标准对象 | 同左；必要扩展另按供应商支持方式处理 |

同一稳定操作可映射为 MCP `display.brightness.set` 与 OpenAI `display_brightness_set` 等兼容名称，由 Adapter 做确定且无冲突的映射。Chat Completions 的 function 对象封装和 Responses 不同，具体接入按对应 API 生成，不能混发两种结构。

OpenAI strict schema 要求每个 object 设置 `additionalProperties: false`，`properties` 中字段均列入 `required`；可选业务值按支持的 nullable schema 表达。支持的 JSON Schema 子集由目标模型/API 校验，范围等业务约束仍由设备复核；strict 不校验产品授权或硬件状态。

MCP 的 `tools/list`、`tools/call`、消息关联、版本/能力协商、传输及结果错误格式须按选定版本实现。结构化业务结果放在标准结果 envelope 内，不能把五类 ResultStatus 当成 MCP 自定义顶层响应；`isError` 表达工具执行错误，保留业务状态细节，协议错误另用 JSON-RPC error。需要确认/长操作时，只使用双方声明支持的异步或任务机制，不能凭空增加标准协议状态。

完整互操作性需以锁定版本和实际客户端测试证明。当前 SDK 的版本协商和功能上限不因为新文档存在而自动升级；外部 MCP 协议版本、内部能力 schema 版本和本地 Owner 代次是三种不同信息。

## 权限要求、风险和协议提示

**权限要求和风险在内部显式声明，实际 Permission 在每次调用中计算。**它们与业务参数分别维护，但依附真实 Owner 定义和 System 产品装配，不新增另一套权限数据库。协议层 annotations 是可选展示提示，不能承载设备的执行许可。

| 内容 | 声明/判断位置 | 示例 |
|---|---|---|
| 访问要求 | Owner 操作契约 + System 暴露策略 | 读取哪些字段、允许的 caller 类别/目标范围、Assistant 写入需 User Intent 或有效 Grant；不声明 `permission=true` |
| 风险基础和副作用事实 | Owner 声明，System 产品分类可增加限制 | 当前 `ReadOnly / Reversible / HighImpact`；会修改什么、影响是否持久、是否需重启，以及本次参数带来的影响 |
| 是否要求本机确认 | System 结合可信授权、参数与 Owner 事实逐次判断 | 普通音量与进入高音量区采用不同准入；静态可逆风险不保证免确认 |
| 最终 Permission | 提交前可信产品授权、Owner admission 与框架 admission 求交 | 已确认仍可因 Owner 结束或框架拒绝而不执行 |

MCP [ToolAnnotations](https://modelcontextprotocol.io/specification/2026-07-28/schema#toolannotations) 提供以下提示，都是可选项，不是一套完整的产品风险/权限模型：

| 提示 | 标准含义及映射约束 |
|---|---|
| `readOnlyHint` | 是否不修改环境；只读仍可能涉及敏感数据读取，不能据此免授权 |
| `destructiveHint` | 是否可能破坏性更新；false 表示仅增量添加，不等于“可逆所以安全”。覆盖既有偏好不能只因可逆就自动填 false |
| `idempotentHint` | 相同参数重复调用是否没有额外环境影响；仅在完整操作确有保证时设 true，不能据此绕过 Uncertain 处理或允许无限重试 |
| `openWorldHint` | 是否可能与开放的外部实体交互；不等同于联网开关或权限等级 |

Adapter 根据已经核实的行为生成 annotations。未知时保留协议的保守默认，不将所有设置都标成只读/非破坏/幂等；不能从字符串 description 反推执行策略。客户端对不可信 server 提供的 annotations 不得直接作为安全依据；ESPocket 执行始终检查自己的可信规则。

例如音量写入的内部声明可以表达“可逆变更、写入播放音量、Assistant 需可信目标或 Grant，由音频 Owner 提供本次目标音量事实”；System 再按固定策略决定是否确认。这些内容不作为 `arguments` 字段，也不假称 `risk`、`permission` 或 `requires_confirmation` 是 MCP/OpenAI 标准 Tool 字段。

[MCP Authorization](https://modelcontextprotocol.io/specification/latest/basic/authorization) 定义 HTTP 传输场景的授权流程，可通过 token/scope 限制访问。它不替代设备侧参数/目标检查与本机高影响确认；OAuth scope 不是一次触屏确认，建立连接不授权所有操作。本地或 Provider 内部工具接入不因采用相似 Tool schema 就必须新建 OAuth 服务；远程 HTTP MCP 接入按选定传输和授权规范另行落实。

## 模型请求与可信调用关联

模型只提交获准操作名及业务参数，例如：

```json
{
  "name": "display.brightness.set",
  "arguments": {"percent": 40}
}
```

`caller`、`Permission`、`confirmed`、`User Intent`、Grant、Owner 代次及内部 request ID 都不属于模型参数。模型输出这些字段应校验失败，不能忽略后又作为授权输入使用。Provider 的 tool-call ID 只用于协议响应匹配，不是产品身份或去重授权证明。

内部调用关联由可信接入路径建立，至少包含下表信息。下列为字段语义，具体 C++ 类型不在本提案中锁定：

| 信息 | 来源和用途 |
|---|---|
| 实际 caller | System 装配的 ProductUi、Assistant 或 App 身份；App 包含真实 Running Instance，不能由工具 JSON 自报 |
| 本地 session、交互代次、Provider 连接代次 | 区分跨页会话、当前交互与重连；Provider 切换或重连后旧事件不得附到新交互 |
| request ID | 设备为每次有效操作分配；关联确认、结果和取消，不从模型文本接受或重用 |
| 用户目标或 Grant 的内部引用 | 指向可信目标/授权关联；唤起 AI 本身不证明模型随后提出的任意操作代表用户目标 |
| 截止时间和取消关联 | 设备侧时钟和受信生命周期控制；模型不能延长期限或伪造未取消 |

这些内部 ID 是关联标签，不是凭据。原有公开 `Caller` struct 可作为可信内部值使用，但不能仅凭它的字符串认定外部调用者身份。Provider、Runtime 与测试等入口都必须先证明自己的接入来源，不能把模型参数直接反序列化为内部授权对象。

无法可靠关联当次目标/轮次时，写操作不走直接放行：由本机显示具体操作供用户确认，或拒绝该路径。旧会话历史和重新播放的文本不能补出新的 User Intent。

## Owner 准备、System 判断、Owner 提交

这三个阶段描述同一 `Invocation` 的执行边界，不引入通用事务对象或新的公共概念：

| 阶段或事实 | 形状与归属 |
|---|---|
| Capability 声明 | Owner 的只读 operation schema、版本和结果规则，保留已有元数据 |
| 调用关联 | 可信入口建立的内部调用关联，作为具体 typed Interface 的受控参数 |
| `SetBrightness` / 音量请求类型 | 各 Adapter 自有业务参数；不使用通用 JSON 作为内部执行类型 |
| 亮度/音量的准备事实 | 各 Adapter 自有的已校验参数、影响及短期引用；不先提炼泛型 PreparedAction |
| 准入结果 | System 的允许/需确认/拒绝/不可用及原因；不是请求可填字段 |
| 确认关联 | 既有 pending 请求保存具体操作到 Core Dialog 的绑定，保持单次消费 |
| 请求进度与具体结果 | 进度关联请求，结果保留 `ResultStatus` 与能力自身事实；沿原执行机制完成 |

这些是 Invocation 的执行事实，不是已发布 C++ ABI。Owner 代次与版本不复用 App 的 Running Instance 含义：操作 schema 版本表达契约，Owner 运行代次表达本次存活身份；稳定 ID 相同不能使旧引用复活。

对内部 Interface，推荐用下列三个阶段定义行为。它们可以是具体 Adapter 内部方法，不强制给每个调用者公开一套通用事务 API：

```text
Owner.prepare(类型化参数、已绑定目标)
    → 校验后的操作 + 影响事实 + 受生命周期约束的准备引用
System.evaluate(可信调用关联、操作、影响事实)
    → Allow / RequireConfirmation / Deny / Unavailable
Owner.commit(准备引用、可信准入关联)
    → 提交事实与结果观察
```

普通直接执行路径可以在一次类型化调用内完成。只有需要确认或异步等待的路径保留短期准备引用；引用由 Owner/Adapter 持有，System 的 pending 只关联它和已有 Dialog，不复制业务快照或创建第二套任务队列。

`prepare` 不修改设置、不启动扫描/连接/音频，也不把暂存等同于成功。它核实参数、目标可用性与必要当前状态，返回例如请求音量、当前值、合法归一值、是否进入高音量区、是否需重启等影响事实。事实数据属于具体能力类型，不使用任意 key/value 字典传播内部对象。

System 的决策结果必须分开：

| 决策 | 行为 |
|---|---|
| Allow | 产品侧允许本次请求；Owner 和框架仍需准入，尚不表示已执行 |
| RequireConfirmation | 创建/关联本机确认，保持进度为等待确认 |
| Deny | 产品或授权不允许；返回稳定原因，不提交 |
| Unavailable | 能力、目标或必要参数依据暂不可用；返回稳定原因，不提交 |

`ActionRisk` 继续表达风险，`Permission` 继续表示可信准入交集；不新增混合只读、手动跳转和是否弹窗的 `ExecutionMode`。具体 Schema 和风险阈值分别属于 Owner 约束与 System 策略，不由 Provider 修改。

`commit` 必须在真实 Owner 的执行序列内重查：准备引用仍有效、目标代次不变、参数与已确认操作一致、权限未撤销、未超时/取消，Owner/框架仍允许。失效、取消和提交的并发顺序在该序列内明确；弱 lifetime handle 不充当锁，二次检查后仍可异步绕过的副作用也不能算安全提交。

确认消费、最后准入与提交须有共同的线性化顺序：撤销若先于提交获处理则阻止提交，提交若已先发生则按提交后结果观察。System 在一个线程检查完再无条件排队写入另一线程不满足此约束。实现可用 Owner 执行 lane 或等价同步机制，不要求把所有能力放进全局锁；无法跨真实 Service 客户端保证的状态条件必须明确承诺边界或在 Owner seam 补齐。

状态变化会改变已展示的影响时，准备失效并重新判断；必要时重新确认。无需对所有毫不相关的状态更新重新弹窗。不得在等待触屏选择或网络返回期间持有 GUI 锁、全局 System 锁或阻塞 PWR 的同步调用。

## 确认契约

确认绑定实际 caller、请求、操作与版本、精确的规范化参数、稳定 target 与 Owner 代次、相关影响事实、产品策略版本和有效期。确认文案由产品/Owner 的结构化事实生成，不接受模型任意编写的授权摘要。

Core 持有 Dialog request ID、队列、选择与失效事实；Shell 只显示和采集输入，System 保存业务请求到 Dialog 的关联。选择回调须来自当前有效的真实 Dialog，确认只消费一次；不能接受工具参数 `confirmed=true`、语音“好的”或普通 App click。

用户确认只解除产品侧本次确认要求，不能覆盖 Owner/框架拒绝。参数、目标、影响或策略发生相关变化后，不能拿旧确认执行新内容。拒绝、超时、Owner 失效和调用取消分别保留原因；息屏、打开 QS 和进入控制面板均不延长原期限。

## 结果、进度与重复调用

沿用 `Succeeded / NotExecuted / Failed / Cancelled / Uncertain` 五种最终状态。`accepted / waiting_confirmation / running` 是请求进度；本机确认通常不在单次 Provider callback 中同步等待，由接入 seam 映射异步结果。传输不支持延迟完成时明确反馈限制，不能把 accepted 当成功或堵住设备输入线程。

| 最终状态 | 语义 |
|---|---|
| Succeeded | 已按该操作声明核实结果；不自动承诺用户整个目标完成 |
| NotExecuted | 参数无效、拒绝、能力不可用或前置不满足，未进入副作用提交 |
| Failed | 有证据表明操作失败；错误发生在提交后且无法确定影响时改为 Uncertain |
| Cancelled | 在可取消边界内确实取消；停止播报或关闭面板不等于 Action 已取消 |
| Uncertain | 已提交或可能产生影响，但无法核实结果；不自动重试、不声称回滚 |

具体结果保留内部 request ID、操作身份、稳定 reason code 和该能力的类型化事实。Provider 只获得获准投影，不原样导出内部 caller、凭据、调试信息或 raw Service 错误。补充说明可以本地化，客户端逻辑只依赖稳定 code。

公共错误类别建议最少包括 `invalid_arguments`、`denied`、`unavailable`、`busy`、`expired`、`owner_invalidated`、`cancelled_before_submission` 和 `observation_failed`；具体能力可增加有文档的 reason。错误类别不单独决定最终状态，例如超时在提交前和提交后必须结合提交事实分别判断。

Event 的交付授权与操作完成分别检查；已撤权的接收方不得因曾订阅就继续收到结果细节。内部提交记录可继续由 Owner 核实，向原会话归档或其他界面交付时再核实相应读取资格，不因撤权而误报副作用已撤销。

设置类结果按能力需要区分 `requested / effective / persisted / activation`，未提供的事实不能猜测：

```json
{
  "status": "Succeeded",
  "operation": "display.brightness.set",
  "reason": "applied",
  "facts": {"requested_percent": 40, "effective_percent": 40}
}
```

主题偏好保存可以成功，但 `activation=restart_required` 时不得声称当前主题已变。打开设置页成功只表示到达，不表示设置已修改。亮度受 Owner 合法量化时回传实际值；并发其他调用导致观察值不同且不能确认本次效果时，不把任意读回当作请求目标成功的证明。

同一内部请求的重复回调返回既有进度/结果，不再执行；复用请求标识却改变参数必须拒绝。去重和待决记录必须有界，过期旧请求不当作新请求重新提交。模型重新生成另一个 tool call 不自动证明这是重试，也不获得重复执行许可。绝对设置降低重复风险，不提供断电后的 exactly-once 保证。

超时发生在提交前可终结为未执行/已取消；发生在提交后只停止等待，不自动撤销副作用，保留原请求关联查询真实结果。若最终仍无法确认，返回 Uncertain；新会话不得接管旧操作的授权或补执行它。

## Context、Event 与生命周期

Context 返回类型化值及有效性、样本身份和时间信息。`unsupported` 表示硬件/编译不支持，`unavailable` 表示本次无法读取，设备确实无电池可以是有效事实；不得都填成数值 0。陈旧度与读取失败分开，采样时间和设备接收时间无法等同时分别表达；跨重启的单调时间不作为绝对时间。

读取不隐式启动服务、联网、扫描或录音。依赖启动的能力应有独立明确操作及准入，不把副作用藏在 Context getter 中。

Event 只描述 Owner 已观察到的事实，带目标、Owner 代次、序号/采样身份；丢失、合并和订阅范围必须声明。先订阅再读取初始快照时用 Owner 序号/请求代次处理乱序；不以墙钟时间比较不同 Owner 的事件顺序。高频状态允许合并为最新值，操作终态不能当普通状态静默覆盖。

订阅句柄绑定实际 caller 和 Owner lifetime，两者任一结束都解除；结束后迟到回调不得触达 GUI、新会话或授予权限。App 停止、重启或卸载时旧 registration/target handle 失效；系统会话跨页存续不延长目标 App 实例。持续订阅不是首批能力必需项，当前亮度随调用返回的 Changed 事实不能宣传为覆盖所有写入者的全局事件流。

## 会话控制与音频契约

物理键和 QS 是受信入口，不作为模型工具暴露；模型不能自行开始收音、建立 User Intent 或批准确认。下面是产品交互的语义请求，不表示新增公开 Tool：

| 请求 | 必须观察的事实 |
|---|---|
| 打开 Assistant / 已有会话控制 | 无会话时准备并按准入聆听；有会话时关联原会话控制，不启动第二会话 |
| 打开控制或暂停语音 | 原音频 Owner 停止收音/播报并释放占用后才报告已暂停，保留会话与已提交结果关联 |
| 继续说话 | 新鲜的用户操作重新准入，Owner 确认就绪后才报告正在聆听 |
| 关闭控制 | 只解除呈现，不自动开麦或结束会话 |
| 结束会话 | 撤销该会话未消费授权和可取消工作、释放音频；已提交操作保留原请求身份核实，不假报回滚 |
| 查看/继续历史 | 查看只读本地归档；继续才按需输入有限文本，不恢复旧确认、工具或 Grant |

QS、确认或键盘已接管输入时，AI 键不抢占且不排队；它的迟到输入不补发。屏幕熄灭后停止语音，唤醒只恢复有效呈现。实际音频占用的建立/释放由原 Owner 提供事实，System 据此临时抑制/恢复自动息屏，不修改用户偏好。

AI 优先时，原播放 Owner 的暂停/恢复凭据绑定 source、播放请求代次和 Owner lifetime；用户停止、换源或 Owner 结束后凭据失效。不得用共享 SetVolume 模拟临时降音。所有新状态都是既有 Owner 的事实或必要的请求关联，Shell 不镜像 Provider 状态机。

## 首轮实现分工（边界提案）

全局 Agent 在此指跨页面的 Assistant 接入，复用既有 AgentManager / Provider；系统功能接口指真实 Owner 的语义 Interface 及 System 产品执行策略。两条实现线共享下面的交接契约，各自通过自己的 Interface 验证。本节是待确认的实施分工，不表示新增 ABI 或 firmware 已接通。

| 责任 | 全局 Assistant 实现线 | 系统功能接口实现线 |
|---|---|---|
| 系统装配 | 复用 AgentManager / Provider Service，管理产品侧启停绑定与跨页访问 | 在 System 装配白名单能力、产品策略和 Owner Adapter |
| 会话与身份来源 | 关联本地会话、当前用户输入、交互和连接代次；提供由 System 可信入口建立的调用关联 | 验证关联仍有效；根据可信目标/Grant、具体参数和 Owner 事实决定是否执行 |
| 页面与输入输出 | AI 键/QS、Chat attach/detach、底部反馈、会话控制；Shell 负责呈现 | 业务确认使用 Core Dialog 身份，System 关联精确操作，Shell 呈现产品生成的摘要 |
| 音频与历史 | 经真实音频 Owner 申请/释放/有条件恢复音频；保留最近 10 个有界会话，继续历史不恢复授权 | 不保存另一份对话；只提供获准的操作结果事实 |
| 协议边缘 | 锁定一个实际 Provider；在有损转换前严格校验原始参数；映射获准 schema、call ID、异步进度和五态结果 | 保持类型化输入输出，再次检查业务范围；不依赖 MCP/OpenAI 对权限或参数作保证 |
| 授权与确认 | 提供来源事实和用户交互通道，不从模型输出生成 Permission | System 评估直接执行/确认/拒绝/不可用；持有待决操作、期限及单次确认消费关联 |
| 副作用与完成事实 | 转交请求并保真呈现结果；停止语音不改写 Action 结果 | Owner 提交序列重查、排序撤销与取消、执行、观察、返回终态；提交后未知不自动重试 |

其中 System 的会话装配和产品执行策略属于同一产品 System 的不同职责，不因此建立第二套 manager、状态 registry 或权限库。Settings 是一个实际 UI caller；能力状态和最终约束仍由其真实 Owner 持有。AI 与 UI 可以共用 Owner Interface，但分别核实实际 caller，不将 UI 伪装成 Assistant，也不把模型调用伪装成 Shell。

### 两条实现线的最小交接

首轮只落实亮度所需的具体类型和行为，不预建通用 JSON 执行引擎或所有能力的公共基类。方法名和 C++ 布局留给该样本实现，下面的语义必须先固定：

| 交接内容 | 来源、接收者与保证 |
|---|---|
| 可信调用关联 | System 的会话接入建立，功能执行路径校验；覆盖本地 session/交互/连接代次、用户目标的可信来源和有效期限。模型参数不能构造该关联；持有关联不自动表示已获准 |
| 类型化亮度请求 | Provider seam 严格验证原始 `percent` 后转换；Owner 再验证范围/目标。Caller、confirmed、Grant 和执行方式均不属于模型业务输入 |
| 协议与操作映射 | Provider 维护 call ID 到 System 操作关联的有界映射；设备操作身份由可信执行路径分配。同一次协议重复交付复用关联，新 call ID 不自动继承旧授权；不能只按相同 percent 去重 |
| 受理与进度 | 功能执行路径返回受理或明确拒绝；需确认/执行中的进度异步交付。受理不是最终成功；不得同步阻塞 GUI、输入或协议处理来等待触屏 |
| 最终结果 | Owner 提供五态、稳定 reason 和 requested/observed 等事实；Assistant 保真转译并回到仍有读取资格的会话。操作记录由执行路径负责，聊天历史只是其结果投影 |
| 取消与失效 | Assistant 发出结束会话或取消意图，System 将关联失效送入功能执行的提交同步边界；不能只先停 Provider 或设置一个异步标志就宣称撤销完成。提交前阻止，提交后按 Owner 结果处理 |
| 交付生命周期 | 页面解除订阅不取消系统会话或已提交操作；会话/连接失效后的迟到回调不得附到新代次，终态不能当普通状态更新静默丢弃或覆盖 |

会话关闭、连接重建和打开控制是不同操作。连接失效使旧连接的未消费调用关联失效；本地文本会话可以保留。系统功能执行路径仍跟踪已提交操作；没有有效读取资格时，不向失效 caller 继续交付内容，也不据此声称副作用已取消。

### 生命周期交接验收

| 情况 | Assistant 必须做到 | 功能执行路径必须做到 |
|---|---|---|
| 离开 Chat，打开 Settings/Home | 解除原 view 绑定，会话和有效结果通道继续 | 不因页面退出自动取消；目标 App lifetime 仍单独检查 |
| 打开会话控制 | 停止收音/播报，按真实释放事实显示暂停 | 已提交操作继续核实；不能将暂停语音解释为操作回滚 |
| PWR 息屏 | 停止语音，保留可用会话，唤醒不自动开麦 | 不延长确认/操作期限；有取消意图时沿提交边界处理 |
| 明确结束会话 | 先完成可信关联失效的交接，再释放会话资源；历史只保留允许的事实 | 未提交操作失效；已提交操作保留身份完成观察，禁止补执行或向新会话移交旧授权 |
| 重连/切换 Provider | 建立新连接代次，隔离旧回调，重新核查工具映射 | 旧待决确认/关联不能复活；已有提交不因传输重试再次执行 |
| 写后断线/超时 | 不编造成功或 Cancelled，不重新发起同一副作用 | 保留提交事实和结果；无法核实则 Uncertain |

### 开发顺序与完成界线

1. 先固定上述交接行为和亮度输入/结果 fixture；普通/极端参数阈值、确认期限和资源上限未确定的路径继续拒绝。物理 AI 键需先核实接线；真实 Provider 需选择并进入 lock。这些具体前置分别约束相关路径，不阻止其他部分的离线实现。
2. Assistant 实现线可先用能力替身验证跨页、暂停/继续、会话结束和异步结果交付；系统功能接口实现线可先用可信测试入口验证亮度的参数化准入、真实 Dialog 关联、重复/过期及提交排序。替身结果不作为真实接入证据。
3. 第一条真实联调用例是：用户提出亮度目标 → 同一系统会话关联 → 严格参数转换 → System 准入/必要时本机确认 → Brightness/Display 提交与观察 → 原会话收到真实五态结果。同时覆盖断线、重复、撤销竞争和 Uncertain，不从这条成功路径推导其他能力完成。
4. 首轮功能执行只以现有亮度闭环；既有设备状态、屏幕、导航、非联网设置、声音和个性化范围继续保留，按真实 Owner 分批接入。出现第二个真实 Adapter 后才提取已有重复；最近 10 个会话等已接受功能可分阶段交付，但未验收时不把全局 Assistant 整体标为完成。

现有实施票按职责复用：009/03 持有本地入口与 Shell 交互，009/08 持有系统会话、真实 Provider、音频和历史接入；009/04 持有授权、确认及亮度的执行关联，009/05 持有取消、提交及结果验证。当前 `04 → 03`、`08 → 05` 的整票依赖尚未因此自动解除；边界接受后应改为具体交接契约与分项验收依赖，让两条实现线独立推进，在真实亮度联调处汇合，不另起一套实施票。

## 资源、版本与首批接入

输入/输出、发现条目、列表分页、在途调用、确认及去重记录都必须有界，耗尽时明确返回 `busy` / `resource_exhausted`，不无限排队。具体字节和数量按 [资源契约](resource-budget-contract.md) 及真实设备预算确定；超限不得静默截断为合法操作。耗时执行与存储 IO 离开 GUI/输入线程，PWR 持续可用。

第一步扩展亮度所需的可信关联与参数化准入，在现有类型化 `Brightness` Interface 验证 prepare/evaluate/commit 行为；加入音量作为第二个真实 Adapter 后，再提取确实共同的准备/结果结构。C++ 内部保持强类型，JSON/schema 仅在 Provider seam；不预建通用 `execute(name, json)` 业务引擎、事务框架或 RPC 总线。

现有亮度契约允许请求 80、Owner 量化后观察到 79 仍为 Succeeded；升级时保持其已声明语义并补 requested/effective 等事实，不静默改为“精确目标达成”。`BrightnessChanged` 只证明本次调用前后观察到差异，不独自证明全部变化的因果。新增字段和接口先审查现有 UI caller 与 host contract；需要更强的精确写入承诺时单独定义 Owner 支持及版本兼容。

Exposure Decision：契约类型、调用关联、确认和会话控制设施自身不暴露为 AI 能力。具体业务操作只按 System 已选择的白名单投影，手动操作仅提供受控 `settings.open_page` 导航。协议重连或 schema 升级须重新核查描述、目标和有效调用关联，不能从旧工具列表恢复授权。

## 关联

- [现有语义类型](../../firmware/components/espocket_semantics/include/espocket/semantic_contract.hpp)
- [现有亮度 Interface](../../firmware/components/espocket_semantics/include/espocket/brightness.hpp)
- [系统能力兼容 seam](system-capability-seams.md)
- [ADR-0006](../adr/0006-ai-semantic-access-stays-with-real-owners.md)、[ADR-0007](../adr/0007-ai-authority-comes-from-user-goals.md)、[ADR-0008](../adr/0008-app-ai-capabilities-follow-the-running-instance.md)
