# 02 — 制定 ESP-Claw 裁剪与分阶段接入计划

**Status:** resolved
**Blocked by:** None.

## What to build

交付可评审的裁剪计划，面向用户已经说明的目标：一个界面中对话、控制设备和现有 App、生成和修改 App。明确首版保留范围、关闭范围、需要修改的依赖、与现有小智/Brookesia 的分工、资源约束、实施顺序和验收门槛。

本票完成计划编写。下述实施阶段尚未执行，不以本票关闭表示裁剪代码、Lua 后端或 App 生成链路已完成。

## Acceptance Criteria

- [x] 明确首版能力与可选增量，不把完整 edge_agent 作为接入基线。
- [x] 核对已有配置开关与需要修改源码的依赖，说明 core 与 router/manager/cap/skill 的关系。
- [x] 定义受控 Interface、模型/工具预算及结果、取消、App 生命周期与信任规则。
- [x] 给出按依赖推进的实施阶段、真实验收例子和资源对照方法。
- [x] 给出 Lua 后端与构建桥的未验证项，保存来源证据并通过 Markdown 检查。

## 首版目标

采用一个按需运行的 Claw 任务核心，保留多轮工具调用。用户继续从现有 Chat/小智进入；普通设备操作走现有 Assistant 与真实 Owner，复杂任务才委托 Claw。Claw 的模型凭据和 endpoint 单独配置，不假设小智服务端的模型连接可直接复用。

Claw 使用少量只读模板/技能说明及受控草稿工具。生成的 Lua App 由 Brookesia Runtime 和 System Core 管理；先验证 Brookesia Lua backend，再扩展模型生成。现有 JS Runtime App 继续需要 JS 后端，新增 Lua 的成本单独计量。

以下“关闭”表示首版不选入或不启动；不删除上游项目的相应源码。实际裁剪以编译依赖与 ELF/map 验证为准。

## 裁剪矩阵

| 能力/模块 | 首版安排 | 裁剪或替代方式 |
|---|---|---|
| `claw_core` 工具循环、请求关联、取消、结果队列 | 保留 | 单 core、单活跃任务；按需启动，完成/取消后排空和释放任务资源 |
| 模型 HTTP/TLS | 保留一种文本工具协议 | 首轮候选使用 OpenAI-compatible 后端；endpoint/model 可配置。编译只选所用后端，保留 HTTPS 证书校验 |
| `claw_utils` 必需工具 | 保留按需部分 | 由真实引用与链接结果决定，不重写通用工具库 |
| Skills | 保留少量只读知识 | 宿主按任务注入固定模板、HostBridge 用法与工具说明；首版不带动态安装、修改和持久激活的 Skill manager |
| 对话历史 | 仅任务内有界上下文 | Claw 不另存完整聊天历史；后续修改以草稿身份、当前目标和必要摘要建立上下文，任务结束释放 |
| `claw_memory`、画像、自动记忆抽取 | 关闭 | 跨会话记忆后续按独立需求评估；首版避免重复存储和额外抽取请求 |
| `claw_manager`、子 Agent、会话管理工具 | 从最小核心依赖中拆开 | 复用既有 AgentManager/Provider Service 承载 Assistant Session，Chat/Shell 作为访问端；任务身份由宿主关联；首版不创建子 Agent |
| `claw_cap` 全局工具注册与可见性管理 | 从最小核心依赖中拆开 | 使用 core 已有 `call_cap` 和 context provider Interface，工具描述来自获准的 Semantic Registration 与草稿 Owner；不复制一份产品 capability registry |
| `cap_files` 通用文件工具 | 不向 Assistant 注册 | 只提供模板读取、限定草稿读写和验证等具体操作；IO 使用已有 Storage Owner，不开放任意路径 |
| `cap_lua` 与 Claw 自带 Lua jobs、硬件/LVGL modules | 关闭 | 保留 Lua 生成目标，应用执行交给 Brookesia Lua backend；不创建另一套 App、显示、音频或 HAL 生命周期 |
| Claw 自带 IM、本地 Web IM、配置网站、CLI、`system_ui`、联网/板级启动装配 | 关闭/不引入 | 复用现有 Chat、Settings、Wi-Fi、Storage、Display、Audio 与 System 装配 |
| Claw 的 MCP client/server/mDNS | 关闭 | 保留现有小智 MCP 入口；宿主到 core、core 到 Owner 使用进程内 Interface，无需再套一层网络 MCP |
| 搜索、任意 HTTP 工具、图像理解、媒体管线 | 首版关闭 | 模型推理所需 HTTP/TLS 保留；外部业务 API 按具体 Owner 的需求再接入 |
| `claw_event_router`、router manager、scheduler | 首版拆开并延后 | core 进度与结果经宿主回调/队列交付。跨 App 自动化以后单独定义持久 Owner；普通 App timer 继续走 Brookesia |
| `http_reuse` 全局 HTTP wrap | 关闭 | 首轮关闭 `HTTP_REUSE_ENABLE`；证明 core 无直接依赖后从最小构建移出该组件，使用普通 IDF HTTP client |

## 需要真正修改的地方

### 1. 独立装配核心

不引入 `application/edge_agent` 或 `app_claw`。首轮隔离工程只发现所需组件目录，锁定上游 commit、输入源码和裁剪补丁。不能把 `APP_CLAW_CAP_*` 设为 n 就视作独立 core 已完成；这些开关属于上游完整装配，部分基础依赖仍无条件存在。

修改以小型、可重放的上游差异维护，记录源码与 patch hash、适用 commit、工作票及移除条件；构建在独立副本准确应用。不直接编辑 `managed_components`，也不把散落复制的 Agent loop 变成新的产品实现。框架修复继续遵守 [ADR-0016](../../../docs/adr/0016-maintained-upstream-fixes.md)；Claw 的裁剪差异独立记录，不借此改动 Brookesia Core 职责。

### 2. 拆开 core 的事件发布依赖

当前 core 通过 `claw_core_events.c` 引用 router，形成 core → router → cap/manager → skill 的组件依赖。建议把面向 router 的事件发布移动为可选 Adapter；为宿主提供有界进度通知的 seam。保留原有结果队列和完成通知能力，最小构建只使用宿主交付。

对应编译选项和宿主进度 sink **需要新增**，不是已有配置。取消 router 路径后，同时修改 CMake 依赖、include 与符号引用；不得用假 `claw_event_router_publish` 函数掩盖依赖，也不得让请求了未编入功能的调用静默成功。

完成后检查 build component graph、ELF/map 与启动任务：router、manager、cap、skill 不应因为最小 core 继续进入有效依赖或运行实例。其他测试/产品能力若确实引用它们，应分别归因。

### 3. 选择模型协议并移出媒体

首个候选只编译一种文本+工具后端。当前 backend 注册表同时引用 OpenAI-compatible 与 Anthropic；只改变运行时配置不能保证裁掉后者。需要同时修改源码选择和 backend 注册。

当前文本后端的 vtable 还引用图像推理和 media pipeline。移除媒体要同步调整声明、vtable、实现和编译列表；调用未启用的媒体能力应明确返回不支持。保留工具调用格式和错误处理，不以简化协议破坏多轮执行。

### 4. 约束任务内存

已有的轮数和队列参数先收紧；新增宿主输入预算和 transport 接收预算。当前 HTTP buffer 会翻倍扩容，需要在追加/分配前检查上限和整数溢出。工具参数、结果和累计上下文也要在复制或追加前准入。

少量模板通过已有 context provider 注入，不必引入完整 Skill 目录、注册和激活系统。工具执行通过已有 `call_cap` 回调进入真实 Owner；`request_gate` 只能控制任务入口，不能取代逐工具授权与提交前检查。

### 5. 释放空闲资源

按需创建/启动唯一 core；任务结束后消费并释放所有 response，再停止、销毁 core。取消期间先阻止新工具提交，并等待在途工作退出；不能强制删任务后假定网络或 Owner 副作用已撤销。

不保留空闲 HTTP pool，不常驻完整 Claw manager。不预先缩小上游 8 KiB 任务栈；先测 high-water mark，再决定是否调整。若反复创建/销毁有可测的代价或碎片化，再比较保留一个空闲 core 的方案，结果单独记录。

## 宿主 Interface 与准入

产品对任务执行模块只需要提交、取消和接收带身份的进度/结果。启动、停止、context providers、模型配置、Claw 类型和工具回调留在 Implementation 内。模块由 ESPocket System 装配；本计划不要求新增一个通用 manager，也不把尚不存在的 `ClawService` 当成上游依赖。

- 提交输入绑定真实 task/conversation identity、明确目标、已获准工具范围与期限；这些来自宿主，模型不能改写 caller 或 grant。
- core 的 `request_id` 与宿主任务身份和 Assistant Session 关联；完成与进度交付既有系统会话通道，再向当前有效视图发布，旧连接或旧 Running Instance 的回调不更新新界面。
- 按 [ADR-0021](../../../docs/adr/0021-assistant-session-survives-page-navigation.md)，Chat 页面解绑不结束会话或隐式取消任务。明确取消、结束会话、授权失效或期限到达时沿可信取消路径处理；会话存续不延长目标 App capability 的 lifetime，不要求 Claw 或音频常驻。
- 工具逐项注册明确的 Owner Action，保留五类语义结果。core 的 OK/ERROR 和模型最终文字都不能覆盖 Owner 对实际副作用的结果判断。
- 取消保持协作式；已提交的副作用可能已发生，结果未知时停止自动重试并如实呈现。
- 有修改副作用的生成仅写草稿；构建冻结 Build Candidate identity 后，由 Core 的既有安装边界处理安装/更新及用户确认。确认 UI 不阻塞 Claw worker 或 GUI 线程等待人答复；任务返回候选后，由下一次受控操作提交。

这些约束沿用 [ADR-0006](../../../docs/adr/0006-ai-semantic-access-stays-with-real-owners.md)、[ADR-0007](../../../docs/adr/0007-ai-authority-comes-from-user-goals.md)、[ADR-0008](../../../docs/adr/0008-app-ai-capabilities-follow-the-running-instance.md) 与 [Runtime package trust](../../../docs/design/product/05-runtime-package-trust.md)。

## 首轮运行配额

以下是首个候选的**计划起始值**，不是上游默认值、现成开关或已测得资源占用。需要按阶段 P0/P1 的实际结果调整，调整记录原因与回归结果。

| 项目 | 起始值与行为 |
|---|---|
| 执行并发 | 1 core、1 活跃任务；宿主不积压后续任务，忙时立即返回 busy；core request/response queue 各 1 |
| 模型循环 | 最多 6 轮工具循环；单次回复最多 4 个工具调用，逐个执行并重新检查取消/准入 |
| 时间 | HTTP 单次 30 秒，任务总时限 180 秒；每个本地工具另有期限；超时停止后续提交 |
| 模型输出 | `max_tokens` 起始 4096；不能把 token 配额当作字节或堆内存上限 |
| 输入上下文 | 发给模型的序列化请求最多 32 KiB；在 provider、工具历史追加与最终请求构建处约束，包含提示词、工具说明和消息 |
| HTTP 响应 | 原始响应最多 64 KiB；检查 Content-Length 和实际接收量，chunked 响应同样受限 |
| 工具输出 | 单次结果正文最多 4 KiB；源文件按块读取，长日志返回摘要与受管引用 |
| 源码修改 | 单次草稿写入/patch 数据最多 8 KiB，路径和版本检查独立执行；模板按小 App 设计 |
| 历史与记忆 | 仅当前任务上下文；不启用长期 memory、自动抽取或 Claw 会话历史持久化 |

超预算明确报错或分页/分块，不静默截断 JSON、tool call 或代码；取消与大小检查在工具真正提交前再次执行。上述缓冲可能同时存在多份 JSON/字符串副本，32/64 KiB 不等于整个任务的 RAM 峰值。

## 拟实施顺序与阶段验收

### P0 — 固定输入并建立对照

保存本次计划基于的 Claw commit、ESP-IDF 6.0.1、目标板、依赖 lock、产品配置及代码 fingerprint。在独立副本建立三个核心对照：B0 为当前语音产品；B1 为加入原始 core 的最小宿主（不启动完整示例模块）；B2 为裁剪 core 的同一宿主。后续 B3 单独加入 Brookesia Lua。

先用确定的 mock 模型和无产品副作用工具验证循环，避免把模型差异或真实操作混入裁剪对照。B1 是隔离兼容性对照，不是产品接入方案；IDF 6 编译失败先记录修复，不能改用整套旧 IDF 产品基线绕过。

退出条件：得到可重复的构建输入、component graph、产物大小与测量点；依据同板基线确定后续 RAM/PSRAM/Flash 余量门槛，不先宣称能省多少内存。

### P1 — 得到独立、有界的任务核心

实现依赖拆分、单后端文本构建、宿主工具/context 回调、进度交付与配额。先跑固定模型响应的“查询测试状态 → 修改测试状态 → 核对结果”工具循环。

退出条件：IDF 6.0.1 编译通过；core 不依赖完整 router/manager/skill；正常、工具失败、未知工具、超限响应、取消、超时与内存分配失败有明确结果；50 次 mock 任务启动/完成/取消循环无任务/连接遗留或可重复的持续内存下降。mock 通过不替代真实模型协议验证。

### P2 — 接到现有 Assistant 与统一 Chat

先选 brightness 等小型真实 Action，再接一个具备已注册语义的现有 App。普通动作直接交给 Owner，只有需要多步工具执行的任务进入 Claw。结果关联当前对话，界面呈现进度、忙碌、取消与实际结果。

依赖：[009/03](../../009-ai-native-foundation/issues/03-add-local-assistant-entry.md)、[009/04](../../009-ai-native-foundation/issues/04-enforce-user-goal-authorization.md)、[009/05](../../009-ai-native-foundation/issues/05-verify-cancellation-and-result-semantics.md) 的 Assistant/准入/结果主线及 [009/08](../../009-ai-native-foundation/issues/08-connect-a-voice-provider.md) 的可信小智请求关联。涉及 App 的调用还依赖 [009/06](../../009-ai-native-foundation/issues/06-register-native-app-capability.md) 或 [009/07](../../009-ai-native-foundation/issues/07-register-runtime-app-capability.md) 的真实注册；不因 MCP 工具请求到达就假定这些依赖已完成。

退出条件：统一界面完成一次真实多步任务；未授权操作被拒绝；Chat 退出/重进仍访问同一有效 Assistant Session 和结果，结束会话/重连后的旧结果不串入新代次；PWR/Home 和语音工作正常；已提交结果未知时不盲目重试。先测一次真实协议成功，再扩大工具数量。

### P3 — 验证 Brookesia Lua 应用执行

独立引入上游已有 Lua backend，先用手写的小型 Runtime App 验证包、GUI、timer/事件、HostBridge、Start/Stop、Home、重开及清理；此时不依赖模型生成。重点验证当前 Lua backend 对只有异步 native implementation 的限制，不把 C++ backend 存在等同于完整 App 链路可用。

退出条件：一个手写 Lua App 通过现有 Core 安装与信任规则，运行和退出符合共同 App contract；现有 JS App 回归通过；测得新增 Lua backend 的独立成本。兼容缺口由实际 Runtime Owner 修复；不能开启 Claw 自带 runner 作为绕过 Core 的临时产品路径。

### P4 — 完成一个生成与修改 App 的闭环

只选择一个小型模板，如番茄钟。受控工具读取模板、创建/修改草稿、执行验证，并请求 SDK 构建候选。首轮打包可由主机/外部构建端承担，构建桥需要实现；模型规划与多轮工具调用仍由设备侧 Claw 组织，不要求设备编译固件。候选冻结后进入现有 Core 安装/更新，用户确认对应具体候选；生成流程和后续安装分别报告事实。

验收用例：“做一个 5 分钟番茄钟” → 草稿 → 验证/构建 → 候选确认 → 安装运行；“改成 10 分钟” → 修改候选 → 确认更新。补充无效代码、构建失败、取消、拒绝安装与更新失败保留旧版。

退出条件：同一聊天界面完成上述流程，修改绑定正确草稿版本和 App identity，确认后激活的是同一个已验证候选；没有任意文件/HAL 操作或第二套安装器。P1 成功不等于此阶段成功。

### P5 — 按真实需求逐项增加

定时/事件自动化、跨会话偏好、远端工具、视觉和多 Agent 均为可选后续工作。每项先定义真实 Owner、授权、生命周期和用户可见行为，再测增量。自动化优先复用 Brookesia 的 timer/事件基础设施；只有确有必要才评估复用 Claw 的规则实现，不建立并行产品事件或生命周期事实源。

## 资源与回归判据

对 B0/B1/B2/B3 使用同一 board、优化配置、已接受补丁和相同运行场景，报告增量 Flash、内部静态 RAM、内部 heap free/minimum/largest、PSRAM free/minimum/largest、任务栈余量、任务/连接数量与请求延迟。记录编译输入和镜像身份，不能拿不同固件配置的差值宣称裁剪收益。

至少覆盖冷启动与 Wi-Fi 可用、Chat/语音活跃、模型 HTTPS 在途、多轮工具峰值、取消、任务结束释放、App 运行/退出和 Store 下载共存。确认既有语音和 Store 资源占用后，先收紧 Claw 并发/任务准入；TLS 校验、正常网络/显示配置和既有安全栈余量保持有效。

只有 B2 和 B3 在相同真实场景满足 P0 定下的余量与交互门槛，才进入产品默认配置。若达不到，保留设备控制与草稿入口，比较把专项生成执行放到外部的方案；不继续靠盲目缩栈或关闭产品能力争取空间。

## AI Native Exposure Decision

| 能力 | 计划中的 Owner 与暴露方式 | 准入与生命周期 |
|---|---|---|
| Claw 任务提交/取消/状态 | System 持有的任务执行模块，拟接入统一 Assistant | 绑定真实用户目标、caller、任务与期限；退出清理与结果关联按本票 Interface；产品接入依赖 P2 |
| 设备与现有 App 操作 | 原始 System/Service/App Owner | 逐项使用 Semantic Registration；App handle 随 Running Instance 失效；不新增 Claw 全局产品注册事实源 |
| 模板与草稿 | 受限草稿 Owner，IO 委托 Storage | 只读模板、限定草稿与版本，修改仅影响对应草稿；能力范围不由模型扩大 |
| 安装/更新 | System Core | 具体 Build Candidate 确认，保留既有信任、事务与失败结果；实施到 P4 才可验收 |
| 原始 Lua runner、HAL、任意文件/Service、Claw 管理控制面 | 首版 unexposed | 不通过内部可达性授予 Assistant 权限 |

这些是裁剪计划中的设计要求，沿用已接受 ADR；新增产品能力尚未注册，也没有新增已验证授权。

## Resolution

已完成首版范围、依赖拆分方案、运行配额、实施阶段与验收门槛。源码依据见[裁剪依赖核查](../records/2026-10-17-esp-claw-trimming-evidence.md)。本轮只写计划和证据，没有修改 firmware、引入 Claw/Lua 依赖、构建或访问设备。

`python3 scripts/docs/check.py --markdown` 通过（401 个文件），`git diff --check` 通过。源码引用核对与未验证范围见对应证据记录。

## Comments

2026-10-18：用户追问与小智的模块差异和复用。补充[对照记录](../records/2026-10-18-xiaozhi-claw-reuse.md)：同一 Owner 的工具执行可分别通过小智 MCP 和 core call_cap 适配，先核查小智现有服务的循环能力，不将每个多步任务自动路由到 Claw。音频/会话/模型连接/任务回填的直接复用范围分别记录。根据已接受 ADR-0021 修订当前 Interface：Chat detach 不取消系统会话或任务，系统会话由既有 Service 路径承载；旧页面退出方案已被替代。本轮不实施 firmware。
