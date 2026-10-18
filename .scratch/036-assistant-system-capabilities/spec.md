# AI 系统能力与执行策略方案

Sequence: 036

Status: resolved
Blocked by: 无；功能基线已确认，调用契约提案已交付；firmware 实施沿用 009 对应 ticket 的前置。

## Problem Statement

用户准备接入 AI，需要先确定系统能力范围，以及“直接应用、二次确认、跳转设置手动操作”由谁管理。直接导出 Settings callback 或让模型自行选择执行方式，会混淆能力所有权、产品授权和页面呈现，也无法准确表达保存但未生效、跳转已受理但未到达等结果。

## Solution

形成以真实 Owner 为中心的能力方案：Owner 声明和实现语义，ESPocket System 装配产品执行策略，Core 保持 Dialog 请求生命周期，Shell 呈现确认，Assistant 提出请求。Settings 是产品 UI caller，不成为系统能力的统一 Owner。

本文是目标方案，不表示能力已对 Assistant 开放。首轮 Q1、Q2、Q4、Q5 已接受；Q3 已确定改为跨页面系统 Assistant；Q6d 已接受运行时 BOOT 作 AI 键、PWR 保留原职责，替代 Q6a 顶端按住方案。Q10–Q12 控制、输入仲裁和自动息屏规则已接受，设计树产品选择与整体共同理解已确认。后续增加只读兼容性与执行正确性审计，以现有亮度为唯一完整样本；不实施 firmware。

## Scope

| 主题 | 已明确的方向 |
|---|---|
| 包含 | 设备状态、屏幕控制、应用发现与导航、非联网设置、声音、个性化 |
| 排除 | 模拟点击、滑动、控件探查等 GUI automation |
| 会话 | Assistant 是跨页面系统能力，导航与前台 App 停止不结束会话 |
| 不自动扩大 | Settings 有页面不等于可供 AI 写入；Service 有方法不等于整体导出 |
| 本轮交付 | 能力矩阵、所有权、执行准入和确认流程、调用契约提案、现有缺口、落地顺序 |

## Architecture Proposal

### 责任分配

| 角色 | 应持有的责任 | 约束 |
|---|---|---|
| 真实 Owner / 聚焦 Adapter | 权威状态、参数与目标校验、可用性、影响事实、提交边界、持久化、执行和结果观察 | Owner 可拒绝请求；产品放行不能覆盖设备或框架限制 |
| ESPocket System | 产品 Exposure Decision、Assistant 执行策略、受信 User Intent / Scoped Grant 的关联、待确认请求编排 | 沿用既有装配与授权路径；不建立第二套全局 AI Manager、状态 registry 或权限数据库 |
| Core | Dialog request ID、队列、完成和失效事实；App 生命周期 | Dialog 是交互设施，本身不等于授权 |
| Shell | Overlay 仲裁、确认内容呈现、采集用户选择、系统结果提示 | 不根据音量等业务参数决定是否需要确认 |
| Settings App | 呈现设置页面、接收用户输入、调用 Owner、提供稳定页面导航入口 | 不让 Assistant 调用 UI callback 或私有 Flow 名称 |
| Assistant / Provider Adapter | 发现获准能力、把目标转换为请求、关联原始交互、解释真实结果 | 不生成 Permission，不提交 `authorized=true` / `confirmed=true` 作为证明 |
| 既有 AgentManager / Provider Service | 维持 Agent 执行、协议会话与音频资源生命周期 | 由 System 装配产品启停边界；不随 Chat view 退出而 Stop，不复制 Conversation Owner |

因此，“执行方式属于谁管理”的建议答案是：**Owner 注册时声明能力和约束，System 根据产品规则及本次请求作准入决定，真实 Owner 在提交前复核并执行。** AI 可以选择提出哪个能力请求，不能选择绕过确认。

System 的策略实现应保持小边界：输入受信 caller、用户目标或 Grant、能力身份、经 Owner 校验的具体参数与影响事实；输出允许、需要确认、拒绝或当前不可用及原因。策略不执行设备操作，不维护亮度等影子状态。具体业务约束留在 Owner；只有多个真实能力需要时才提取共同代码。

### 注册声明与每次判断

| 维度 | 声明或判断的位置 | 例子 |
|---|---|---|
| Exposure Decision | 产品设计决定，System 装配时落实 | 注册音量 Action；Wi-Fi 写入暂不注册 |
| 能力契约 | Owner 的 Semantic Registration / Adapter | 参数范围、稳定 target、风险基础信息、生命周期、取消和结果 |
| 本次影响与可执行性 | Owner 按参数、当前状态核实 | 当前音量、请求目标、输出是否可用、是否需要重启 |
| 本次产品准入 | System 结合受信授权和影响事实判断 | 调到普通音量直接；进入高音量区先确认 |
| 最终 Permission | 产品授权、Owner admission、framework admission 求交 | 任一方不允许则不提交 |

“只读”是操作性质；“直接／确认”是一次请求的准入结果；“手动操作”是能力不开放写入时的产品路径。三者不应放进同一个 `ExecutionMode` 枚举。现有 `ActionRisk` 保留风险含义，不能简单等同于是否弹窗。

只允许手动处理的设置不注册底层写入 Action。另提供受控的 `settings.open_page(page_id)` 导航 Action；它只承诺页面到达，不承诺用户已经修改设置。

Q4 已接受：首版采用随固件发布的固定产品策略，Owner 可增加限制；不增加用户自定义免确认规则。长期 Scoped Grant 保留既有概念，但首批普通设置优先使用当次可信 User Intent，避免把长期授权管理混入第一条能力链路。

### 普通调用流程

1. 从可信交互入口关联当次用户目标与实际 caller。Provider 只传工具参数时，不能据此认定存在 User Intent；无法可靠关联时，由本机呈现具体目标供用户确认。
2. 定位当前有效的 Owner registration；严格校验参数、稳定目标、Owner / Running Instance。只做读取的 Context 不启动服务、不扫描、不切换连接。
3. Owner 给出当前可用性及影响事实，System 评估产品准入。拒绝或不可用立即返回原因；需要确认进入下述流程。
4. 获准后，Owner 在提交前再次核实授权、参数、状态和生命周期。提交与失效之间的并发顺序在 Owner 原有执行机制内处理，不能把弱 lifetime handle 当锁。
5. Owner 执行，并读取权威结果；Assistant 依据观察事实作答。已有幂等设置优先采用绝对目标，如 `volume.set(30)`，避免不确定结果后重复执行 `volume.increase()`。

## Capability Proposal

以下名称为说明语义的候选名，不是已发布 API；精确 schema 和阈值随对应 Owner Adapter 定义。

| 能力 | 真实 Owner / 入口方向 | 建议首版体验 | 关键限制 |
|---|---|---|---|
| 设备、系统版本、电量与充电状态 | System 聚合 Device / SystemInfo 的获准字段 | 按需只读 | 返回有效性与采样时间；不把缺失值当 0，不默认携带 MAC、IP 或设备唯一标识 |
| 当前亮度、声音、超时、偏好状态 | 各设置的真实 Owner Context | 按需只读 | 查询不依赖 Settings 已启动，不解析页面文案 |
| 连接状态 | 连接 Owner 的被动快照 | 建议只读连接是否可用 | 不读取密码、配对材料，不隐式启动 Endpoint 或扫描 |
| 亮度 | Display Service 及现有 Brightness Adapter | 普通范围明确目标直接执行；可能影响可用性的极端值确认 | 复用现有 seam；阈值未定的参数路径保持不开放 |
| 点亮／熄灭屏幕 | System Display State 操作 | 明确要求时直接执行 | 息屏停止语音，唤醒不自动开麦；不承诺息屏时语音请求可达 |
| 自动息屏 | System 产品设置 | 有限档位直接；“永不”建议确认 | 支持档位 15/30/60/120/300 秒；0 表示永不，不静默取最近值 |
| 音量／静音 | AudioPlayback Owner Adapter | 普通范围、静音直接；进入高音量区确认 | 明确是播放音量；不能假设覆盖所有音频链路；回读真实结果 |
| 本地设备名称 | System 产品设置 | 明确名称直接执行 | 声明仅本地名称；UTF-8 和长度严格校验，不静默截断，不声称改变广播名 |
| 时区 | SNTP Owner Adapter | 明确受支持时区直接执行 | 不允许任意环境变量或脚本；失败不能用 UI 刷新成功代替 |
| 主题／语言 | GUI Runtime 偏好 Owner 的语义入口 | 保存偏好直接；重启另行确认 | 分别报告当前生效值和已保存值，明确待重启 |
| 应用发现、当前页面 | System / Core 的最小导航与应用投影 | 只读 | 使用稳定 App ID；隐藏、不可用目标遵守产品可见性；不读取任意 App 内容 |
| 打开 App、Home、合法 Back | System 导航 + App 页面 Owner | 明确目标直接；歧义先列候选 | Home 结束当前导航任务；App 自有未保存工作由原有离开规则处理；受理不等于到达 |
| 打开设置页 | System 导航 + Settings 页面 Owner | 明确目标直接跳转，会话继续 | 稳定白名单 page ID；用户手动执行后续操作；结果回到系统会话 |
| 表盘选择 | Shell Watch Face Owner | 已纳入个性化：明确 ID 直接 | 新增 list/current/select(id) 语义；不靠 step 或触摸模拟；保存失败保留原值 |
| Card 配置 | System Card configuration Owner | 已纳入个性化：明确变更直接 | 校验配置并持久化后发布；含 App 停止等影响时遵守原有生命周期约束 |
| 系统重启 | System 正式 Action | 必须本机确认 | 提交与重启完成分开；不能因调用即将断开而提前报告重启成功 |
| 恢复出厂 | System / Settings 现有人工流程 | 仅打开电源设置，由用户操作 | 首先定义真实清除范围及部分失败；不注册 AI reset Action |
| Wi-Fi、BLE 连接与配对变更 | 连接 Owner / Settings | 首版仅打开对应页面 | Q1 已接受连接排除范围覆盖 BLE；不批量导出服务方法 |
| Developer mode、Debug、充电器参数 | 各实际 Owner / Settings | 维持人工处理；部分只展示状态 | 不因 Settings 可用就注册 AI 写入；危险或诊断入口保持明确 Exposure Decision |
| 固定精灵、喂养等 | 尚无对应稳定产品契约 | 延后 | 不从“个性化”推导出新宠物玩法 |

表盘和 Card 当前不在 Settings 页面中。Q5 已接受将这两项纳入个性化；其余 Owner 归属不会因入口放在哪个 App 而改变。

## Confirmation Proposal

高影响确认沿用 Core Dialog 基础设施。System 的授权 pending 记录只关联已存在的操作与 Dialog，不复制 Core 的请求身份、队列和完成状态。

- 绑定实际 caller、交互目标、能力与版本、target、经校验参数、Owner / Running Instance、策略版本及有效期。Shell 使用产品生成的操作摘要，不使用模型任意编写的授权文案。
- 用户选择只对该请求生效。改变参数、Owner 重启、caller 结束、授权撤销、超时或状态变化使原授权不再适用；参数或影响改变时重新判定并按需确认。
- Q2 已接受：首版仅接受绑定请求的本机触屏确认；普通 App click、模型复述“用户已同意”、未绑定请求的“好的”均不能替代。
- 确认后执行前重查，确认只能消费一次。拒绝、取消、超时、失效分别给出原因。息屏只暂停呈现计时，不延长授权和操作期限。
- 若请求可排队，队列不得使过期请求恢复有效；由原有操作和 Core 生命周期维护所需记录，首版避免新增通用任务持久化系统。

策略阈值和有效期尚未确定，不作为实现者可自行放宽的默认值。确认渠道已确定；确认在息屏期间仍按原期限失效；音量／亮度阈值须先取得实际音频通路与设备可用性证据，不把百分比直接当作声压或可读性保证。

## Navigation And Result Semantics

### 系统会话与页面解耦

Q3 已确定：Assistant 是跨页面的系统能力。打开设置、切换 App、Home 仅改变导航，不终结 Assistant Session。系统设置操作的结果回到同一有效会话；前台 App 退出只解除它的呈现与订阅。

当前 AgentManager 已是 Service singleton，持有唯一 active agent；Provider 本身为 Service，XiaoZhi 持有真实 chat handle 和 MCP engine。沿用这条会话执行链路，System 持有产品 service binding 与启停策略，Chat / Shell 挂载会话呈现。无需另起 Conversation Owner 或让 Chat 常驻。

| 层次 | 目标职责 | 失效或退出含义 |
|---|---|---|
| System 产品会话接入 | 关联本地会话代次、实际 caller、可信目标、授权和结果；组合已有接口 | 明确结束、系统停止、Provider 失效等边界撤销对应未消费授权 |
| AgentManager / 当前 Provider | 唯一 Agent 执行、协议会话、音频资源和 Provider 状态机 | 沿既有 Service 生命周期启停，不镜像第二份运行状态机 |
| Chat App | 完整对话视图和输入访问端 | stop 解除 view 绑定；不 Stop 系统 Agent 或独占其 service binding |
| Shell | 全局入口、必要状态和确认呈现 | 收起面板与结束会话分开；具体规则见会话控制章节 |
| 目标能力 Owner | 实际业务状态、提交与完成 | 目标 App 结束仍撤销其 registration，系统会话继续也不例外 |

迁移须覆盖 Chat 的 service start/stop、Activate/Start/Stop、内部设置页 Suspend/Resume、历史与事件订阅，不是只删 `on_stop` 中一行。App capability 的实际 caller 不能改写成系统身份；系统 Assistant 调用应绑定真实系统会话来源，不能用前台 App 身份代替。

导航受理、Running、目标页到达仍由 System/Core 和页面 Owner 核实。跨页后，绑定当前页的 Back、App target、确认和查询须重新核实身份与状态；全局设备设置不会仅因前台切换而自动改写目标。旧页面的未完成输入不能附着新页面继续提交。

会话、轮次和工具调用关联属于接入缺口：AgentManager 当前公开文本事件只有 Text；MCP callback 只有参数与静态 context，没有可信当前 session/turn/call identity。Provider 内部 session 字段不等于已向产品公开的授权证据。必须由真实 Owner seam 公开并关联；无法可靠关联的写入继续采用设备上的具体目标确认，不接受模型自填 ID。

当前历史只在 Chat JS 中，Manager 不提供 replay。用户已要求保留最近若干个会话及历史：本地归档由系统会话接入边界持有，Chat/Shell 按会话代次和归档 ID 读取，不再各自持有权威历史。它不复制 Provider 的远端协议状态或作为权限来源。默认数量、跨重启持久性与继续会话体验见 Q8a/Q8b。

全局可用、会话保留、当前监听、当前播报和面板可见是不同状态。现有 Start 可能直接开启音频；Service 已启动不能被当作系统正在收音的证明。资源准入继续使用现有 capture / playback DataFlow，不新增音频 Manager；全局入口、收起、息屏及冲突策略见 Q6–Q12。

建议场景：用户在表盘唤起 Assistant，说“打开显示设置”，到达后继续说“亮度设成 40%”；系统会话身份不变，Settings 只是前台页面，亮度请求仍交 Display Owner。若用户随后打开的 App 已停止，其自有 Action 应返回不可用，不因 Assistant 仍在线而复活。

`settings.open_page` 必须由 Settings Owner 新增明确的稳定页入口；System 负责启动与转交目标，Settings 负责到达事实，沿用现有页面事实源。当前 adapter 只有快照与 Back，不能把私有 Flow 操作导出给 AI；新增深链需显式更新 [ADR-0012](../../docs/adr/0012-official-settings-keeps-its-navigation-owner.md)的适配范围，不扩成通用 push/pop。

### 结果必须与目标对齐

沿用 `Succeeded / NotExecuted / Failed / Cancelled / Uncertain` 五类最终结果。“等待确认”“已受理”“执行中”是进度，不扩充或冒用最终状态。

| 场景 | 应报告的事实 |
|---|---|
| 主题保存成功，尚未重启 | 保存动作成功；当前主题仍为旧值，偏好待生效；“立即切换”这个整体目标尚未完成 |
| 用户拒绝重启 | 重启未执行；此前保存的偏好仍存在，不假定回滚 |
| App 启动请求被接受 | 进度为已受理；等待实际 Running / 页面到达，失败则据实终结 |
| 打开 Wi-Fi 设置 | 只报告页面到达；没有 AI 联网操作，不能报告“已联网” |
| 重启调用已提交 | 报告已提交并即将断开；无新启动证据时不报告重启完成 |
| 已提交后无法确认亮度等结果 | `Uncertain`；按 Owner 契约查询核实，不自动重复写入 |
| 一次请求修改多个设置 | 各 Action 分别记录结果；没有 Owner 支持就不承诺原子性或自动回滚 |

单次操作身份在现有调用上下文内关联，抑制重复回调或确认消费；设备断电后不能据此推导 exactly-once。结果和持久性都须由真实 Owner 提供，Settings 的临时 pending 字段不能成为权威状态。

## Design Tree

| 节点 | 状态与本轮建议 | 后续依赖分支 |
|---|---|---|
| 用户已选能力分类、排除模拟操作 | 已确定 | 本文能力清单 |
| Owner / System / Core / Shell 边界 | 受既有 ADR 约束，本文落实到方案 | Adapter 的具体接线、生命周期竞态 |
| Q1 人工操作边界 | 已接受：Wi-Fi、BLE、恢复出厂、开发者与 Debug 首版人工处理，连接状态仅被动读取 | 页面白名单、重置范围和导航副作用整改 |
| Q2 高影响确认渠道 | 已接受：首版只接受本机触屏确认 | 期限和息屏交互依赖 Q7；设备阈值仍需事实核查 |
| Q3 跨 App 后的会话 | 已确定：跨页面系统 Assistant，导航不结束会话 | Q6–Q9；Service binding、可信关联与呈现重挂载 |
| Q4 策略的产品可配置性 | 已接受：固定产品规则，首版不做用户自定义免确认 | 按 Owner 约束细化参数与影响 |
| Q5 个性化的首版范围 | 已接受：主题、语言、表盘、Card；固定精灵延后 | 稳定选择 ID、专用配置修改入口 |
| Q6a 更快的主入口 | 原顶端按住选择已由 Q6d 替代 | 历史理由见 ADR-0022，现行入口见 ADR-0023 |
| Q6b 状态呈现 | 已确定：聆听、思考、播报放在底部，类似 Loading 的紧凑效果 | 与 Loading 合并呈现，不重叠堆放；具体控件验证 |
| Q6c 收起与结束 | 入口已收敛：AI 键打开原会话控制；底部只反馈状态，不使用胶囊点击/上滑 | 控制面板内容及语音暂停行为见 Q10 |
| Q6d 实体键职责 | 已接受：正常运行时 BOOT 作 AI 键，PWR 保留原职责；QS 备用，取消 Assistant 触摸保留区 | 本板 BOOT 接线仍须核实；ADR-0023 显式替代 ADR-0022 |
| Q7 息屏行为 | 已接受：停止收音/播报，保留会话；唤醒不自动开麦，已提交结果继续核实 | 期限继续流逝，交谈期间自动息屏见 Q12；Provider 连接资源不等于逻辑会话存续 |
| Q8 会话与历史范围 | 用户已改为保留最近 x 个会话及其历史 | Q8a 数量与跨重启持久性，Q8b 继续会话方式；存储预算 |
| Q8a 保留策略 | 已接受：默认最近 10 个会话，跨重启保存文本与操作结果；允许删除 | 每会话字节上限、容量不足处理与写入验证 |
| Q8b 继续会话 | 已接受：可查看并继续旧会话，按需向 Provider 恢复有限文本上下文；不恢复旧操作与授权 | Provider 上下文导入/原会话恢复 seam，能力缺失显式阻塞 |
| Q9 音频冲突 | 已确定：优先 AI Agent，其他声音可降音或暂停；首版选择暂停路线 | 原 Owner 暂停/释放/恢复 token；跨音频通路验证，降音延后 |
| Q10 控制面板与语音 | 已接受：打开控制暂停收音/播报，保留会话；继续说话、历史、结束均显式操作 | 面板关闭不自动开麦；已有提交不因面板打开自动撤销 |
| Q11 更高输入层 | 已接受：QS、确认、键盘期间不打开 Assistant，不自动排队，给出轻提示 | 输入仲裁与请求期限保持既有 Owner 事实 |
| Q12 交谈期间自动息屏 | 已接受：实际收音/播报期间暂缓自动息屏，思考/等待仍按原超时；PWR 可随时息屏 | 收音空闲有界；具体时长由 Provider/产品参数验证，不能永久占屏 |

已接受结论同步产品契约、架构视图、术语与 ADR-0021；原 Q6a 由 Q6d / ADR-0023 显式替代。Q10–Q12 已由用户本轮“同意”接受，产品选择 frontier 已清空；用户已确认整体共同理解。精确阈值、超时和资源参数列为实施设计与验证前置，未确定的参数路径保持不开放，不假定默认已获准。

## Assistant Entry

### Q6d 实体键职责

用户对上一轮完整推荐回复“可以，很好”：正常运行且亮屏时 BOOT 复用为 AI 键，PWR 保留原职责；取消顶端按住主入口与永久保留触区，底部只作状态反馈，Quick Settings 保留备用。这是已接受的目标设计，尚未实施 firmware。[实体键事实记录](records/2026-10-18-physical-key-options.md)区分正式源码、历史真机与待核实接线；[接受记录](records/2026-10-18-physical-key-decision.md)保存本轮范围。

| 操作 | 已接受的行为 |
|---|---|
| PWR 短按 | 原 Home/息屏/唤醒及表盘选择确认规则不变 |
| PWR 长按 | 保留 PMIC 硬件关机 |
| AI 键短按，正常亮屏 | 唤起 Assistant；已有有效会话打开原会话控制，不创建第二会话 |
| AI 键双击/长按 | 首版不增加专门动作，也不把长按降格为松手短按 |
| 开机/复位时按住 BOOT | 保留启动下载恢复用途；运行入口须先完整释放，不补发 Assistant |
| 息屏 | 仍由 PWR 唤醒，不承诺 BOOT 的睡眠/关机唤醒能力 |
| Quick Settings Assistant 按钮 | 备用入口，接入同一会话与授权路径 |

本板 BOOT 接线、电平、GPIO 冲突及运行时读取仍为实施前置；两键真机对照不等于已证明 BOOT→GPIO0。若无法满足，需要回到方案选择，不默默改成 PWR 复合手势。输入阈值与快速多次按键的去重须由单一输入 Owner 定义和验收，不在此设计通用按键框架。

Board/输入 Adapter 产生去抖和时间事实，System 解释产品意图并协调 Display、Session 与音频准入，Shell 负责呈现。App、Settings 和 Provider 不并行监听 GPIO，不直接把按键接到某个 Agent callback。按键不批准高影响 Action，不重放工具，也不因为面板出现就声称已经开麦。

[ADR-0023](../../docs/adr/0023-assistant-uses-dedicated-runtime-key.md)显式替代 ADR-0022；INT-023/035/036 撤销 Assistant 顶端保留区例外，INT-037–038 描述双键分工。ADR-0020 的导航 Release 和取消不补交原则继续有效。先前顶端触摸、PWR 双击和胶囊手势的比较保留在历史 records，不再作为并列待选入口。

## Compact Feedback And Audio Priority

### 底部状态

Q6b 已确定采用类似 Loading 的底部紧凑效果，主页面继续显示，不因 AI 说话就打开完整 Chat App。胶囊在圆屏安全区内，跟随主题，不显示长段回复；完整文本进入同一份会话历史。

| 真实状态 | 底部呈现 |
|---|---|
| 资源准备/连接中 | 简短文字与等待动画；不提前显示正在聆听 |
| 聆听中 | 麦克风图标、聆听状态；输入电平只有真实采样可用时显示 |
| 思考/工具执行中 | 等待动画与真实进度；不编造百分比 |
| 播报中 | 声音图标或简短波形效果；按真实播报状态结束 |
| 等待高影响确认 | 业务确认弹窗接管，胶囊只提供次要状态，不替代确认 |
| 暂停/失败 | 清楚表达暂停或错误，不能保持假聆听效果 |

复用底部反馈呈现位置，不让 Loading、状态提示和 Agent 胶囊相互覆盖堆叠。各自操作身份仍独立；Shell 依现有优先规则选择可见内容，不借合并呈现取消其他 Owner 的工作。Q6d 已选择实体键入口，胶囊与一般 Loading 均不截获触摸，不提供点击/上滑控制。

### Q6c 会话控制与输入规则

入口已收敛为 AI 键打开已有会话控制，不使用全局底边或可见胶囊手势。底部候选比较见[历史记录](records/2026-10-18-bottom-controls.md)。按键是系统入口，控制面板是 Shell 呈现，不进入普通 App Page 栈，也不产生另一套会话 Owner。

Q10 已接受：面板提供“继续说话”“查看历史”“结束会话”和关闭入口。打开控制时先请求真实音频 Owner 停止收音/播报并释放占用，保留会话；未确认释放前不显示已暂停。打开/关闭面板不自动取消已提交工具，收起不自动恢复麦克风；用户明确继续才重新走音频准入。首次无有效会话的唤起在 Owner 就绪后开始聆听；已有会话打开控制的路径不申请麦克风。该行为已同步长期产品契约。

Q11 已接受：QS、业务确认或键盘已经接管输入时，AI 键不抢占，必要时给非阻塞提示；不自动排队，在上层关闭后突然开麦。保持 ADR-0017 的原有仲裁与请求期限。入口的无副作用忽略与用户主动关闭 QS 后再用备用按钮是不同路径。该行为已同步长期产品契约。

Q12 已接受：仅真实收音/播报期间暂缓自动息屏；思考、工具等待、历史会话存在或控制面板可见不单独产生常亮资格。结束音频占用后重新开始原自动息屏间隔，PWR 手动息屏始终按 Q7 停止语音。无输入聆听须有界，空闲时释放占用；具体收音时限由接入能力和参数验证确定，不先承诺 Provider 已支持。该行为已同步长期产品契约。

用户本轮“同意”接受三项推荐，已同步 AIN-025–027、INT-039、FBK-009 与架构。确认/操作超时、风险阈值和存储上限依真实 Owner 能力定义，验收归属仍由既有实施票持有；这些工程前置不以新一轮无证据的参数投票替代。

### AI 音频优先

Q9 已确定优先 AI Agent；用户允许其他声音降音或暂停，首版采用暂停作为具体实现路线。优先权只存在于用户主动语音交互的资源占用期间，不能因历史会话仍存在就长期占用设备音频。用户静音和音量安全规则照常适用。

1. System 产品策略请求原播放 Owner 暂停普通音频，获得绑定 source/播放请求代次/Owner lifetime 的恢复凭据，确认暂停完成后再启动 Agent 音频。
2. 麦克风已被其他 Owner 使用时，通过原 Owner 的中断/释放 seam 协作让出；capture 的 pause 不一定释放独占 lease，不直接夺取 HAL 或把暂停录音报成录音完成。确实不能让出时，准确反馈失败，不伪装 AI 已开麦。
3. AI 释放资源后，由原 Owner 校验恢复资格。用户在此期间主动停止、换曲、切 App 导致 Owner 结束，或有更新播放请求时，旧恢复凭据失效；不能用一次无条件 Resume 让旧内容复活。
4. 现有全局 SetVolume 会影响共享输出且可能保存偏好，不能用于临时压低背景声。后续要做降音，只在真实 Audio Owner 提供独立 source 增益、恢复边界和跨路径协调后启用。
5. 使用现有 Audio/DataFlow 与播放 Owner 完成准入、暂停和释放；System 只持有受生命周期约束的中断关系，不建立另一套播放队列、解码器、音频状态机或全局 Audio Manager。

现有 AudioPlayback 有 Pause/Resume，但缺少可直接用于产品恢复的稳定播放身份和暂停 token；Agent decoder 与文件/URL播放走不同通路。底层 mixer 的存在不等于已有可用的产品降音策略，必须验证暂停普通播放不会一并冻结 Agent 输出、退出不会清错队列。

## Recent Session History

Q8a 已接受默认保留最近 10 个逻辑会话，跨重启可查看和删除。一个本地会话 ID 可以关联多次 Provider 连接，但它不等于 Provider 原协议 session ID。

- 系统会话接入边界持有单一归档写入口，Chat/Shell 只读其投影。归档包含标题、更新时间、角色/文本和真实操作结果；不保存原始录音、凭据、Permission 或可再次消费的工具请求。
- 归档 IO 交给现有 Storage Service，按完整消息/稳定片段批量写入，不每个 token 刷 Flash。记录、索引和保留清理需可中断恢复；写失败明确报告“未保存”，不能清空现有历史或把内存成功当持久成功。
- 除会话数量，还设每会话与总字节上限，避免 x 个无限长会话耗尽存储。先测当前 LittleFS 预算再定具体容量；优先淘汰最久未更新的非活动会话，当前会话达限时明确截断/继续存储策略，不静默破坏记录。
- 历史查看不连接模型，不批量上传其他会话。用户主动“继续此会话”才将所需的有限文本上下文交给 Provider；工具结果作为历史事实，不能重新提交工具调用。
- Q8b 已接受“可继续”的产品目标。当前公开 XiaoZhi/AgentManager API 没有通用历史导入或任意旧远端会话恢复接口；必须设计实际 Provider seam，未满足前不能把“已存文字”宣传成“完整恢复原模型上下文”。
- 继续/切换会话需要新鲜用户目标和有效 caller 关联；旧 Grant、未消费确认、未完成操作不随归档恢复。连接断开后的已提交结果保持原请求身份核实，不换到新会话补执行。

## User Stories

1. 用户说“亮度调到 40%”，系统检查本次授权和 Owner 状态后执行，并报告真实亮度。
2. 用户要求重启，看到绑定该操作的系统确认；拒绝后设备继续工作。
3. 用户说“换成深色主题”，知道偏好已保存，以及是否需要重启。
4. 用户说“帮我去配网”，可以到达对应页面并自行操作；AI 不替其改变连接。
5. 用户说“打开某 App”，收到实际到达或失败的系统反馈，不把请求受理误作启动成功。
6. 用户在任意有效页面使用同一 Assistant Session，打开显示设置后可以接着要求调节亮度，无须重启 Chat 或丢失当前会话。

## Implementation Decisions

- 沿用 [ADR-0006](../../docs/adr/0006-ai-semantic-access-stays-with-real-owners.md)、[ADR-0007](../../docs/adr/0007-ai-authority-comes-from-user-goals.md)、[ADR-0008](../../docs/adr/0008-app-ai-capabilities-follow-the-running-instance.md) 与 [ADR-0017](../../docs/adr/0017-overlay-arbitration-preserves-request-ownership.md)，不引入并行 Owner、全局 AI Manager 或权限系统。
- 本 Effort 持有能力范围与产品策略方案；[009](../009-ai-native-foundation/spec.md)继续持有本地 Assistant、授权、取消结果和 Provider 接入实施。不得复制相同验收的实施票。
- 已接受分支同步至产品契约、架构视图和 `CONTEXT.md`；跨页面会话选择见 [ADR-0021](../../docs/adr/0021-assistant-session-survives-page-navigation.md)。会话控制与自动息屏分支已同步长期契约；实施参数和硬件事实保持明确验证前置。

### 实施归属与进入条件

| 工作 | 既有实施归属 | 必须先落实的事实或设计 |
|---|---|---|
| Semantic Registration 与亮度链路 | [009/01](../009-ai-native-foundation/issues/01-define-semantic-registration-contract.md)、[009/02](../009-ai-native-foundation/issues/02-build-display-brightness-adapter.md) | 实际 caller、Owner 约束及权威读回；普通/极端参数未定义前不扩大写入范围 |
| AI 键、本地入口与 Shell 控制 | [009/03](../009-ai-native-foundation/issues/03-add-local-assistant-entry.md) | 本板 BOOT 接线和输入可用性；单一输入归属、PWR 优先、QS/确认/键盘期间不排队 |
| 本机授权与执行策略 | [009/04](../009-ai-native-foundation/issues/04-enforce-user-goal-authorization.md) | 各 Action 的具体参数、风险阈值与确认期限；未确定路径保持拒绝或不可用，不默认放宽 |
| 取消与结果核实 | [009/05](../009-ai-native-foundation/issues/05-verify-cancellation-and-result-semantics.md) | 确认前后状态变化、提交边界、过期/重复回调、已提交结果不盲目重试 |
| 系统会话、语音、历史接入 | [009/08](../009-ai-native-foundation/issues/08-connect-a-voice-provider.md) | 可信 session/turn/call 关联、Chat 解绑、音频暂停/释放/有条件恢复、无输入退出、Display 临时抑制、文字上下文接入和存储预算 |

能力矩阵是目标范围，不代表每项 Adapter 已实现。新增非亮度 Adapter 的精确 schema、导航页白名单和保存/生效语义随原实施工作细化；可独立交付时才拆票，不复制已有入口、Provider 或结果验收。BOOT 复用若硬件不支持，或已接受产品行为在 Provider 上无法实现，明确报告缺口并重新评估方案，不以静默降级替代验收。存储预算遵守既有 [032](../032-resource-contract/spec.md) 约束。

### 建议落地顺序

1. 收敛本 Effort 的设计问题；先在 [009/08](../009-ai-native-foundation/issues/08-connect-a-voice-provider.md)确定 Service 会话 binding、Chat view 解耦和可信轮次关联。由 [009/03](../009-ai-native-foundation/issues/03-add-local-assistant-entry.md)、[009/04](../009-ai-native-foundation/issues/04-enforce-user-goal-authorization.md)、[009/05](../009-ai-native-foundation/issues/05-verify-cancellation-and-result-semantics.md)建立本地可信调用与确认结果链路；Provider 真正接通仍遵守原票实施依赖。
2. 用现有 Brightness 走通 ProductUi / Assistant 共享入口；增加第二个真实能力（建议音量）后再提炼公共策略结构。依照每项 Owner 当前约束收敛精确参数范围。
3. 增加纯状态 Context、息屏、名称、时区、声音；在已开放能力上将 Settings 与 Shell 接到同一最终 Owner 约束。先补结果与副作用契约，再注册。
4. 主题／语言补全权威保存与生效状态，重启独立确认；增加已纳入范围的表盘／Card。
5. 导航补齐稳定 deep link、异步结果与跨页面会话呈现。修复或隔离 Settings 启动恢复联网偏好、进连接页自动扫描等副作用后，再开放“仅跳转”。
6. 最后通过 [009/08](../009-ai-native-foundation/issues/08-connect-a-voice-provider.md)接入 Provider，只映射允许的语义工具；工具名称与 schema 不承载权限证明。

以上为候选实施阶段，不是本轮新增的 firmware tickets。每项基础状态与 UI 行为应结合 [035](../035-035-product-settings-app/spec.md) 的最终 Settings 验收证据，不能假设当前工作区代码均已完成真机验证。

## Testing Decisions

- 设计阶段只执行 Markdown 检查和文档变更检查；新增只读审计复用语义 host 测试，并在临时目录验证亮度和 MCP SDK 边界，不代替后续实现的具体验收。
- 必须覆盖：App 已停止、确认过期或重复回调、确认后参数变化、Owner 失效、框架拒绝、保存失败、提交后结果不确定、导航失败和部分成功。
- 直接执行路径须证明有可信用户目标；模型提供 `confirmed=true`、App 自报 caller 身份、单纯发现能力均不能放行。
- Context 查询和“仅跳转”须验证没有隐式联网、扫描或启动 Endpoint；主题、语言须验证保存与当前生效值区分。
- UI 与 AI 共享最终 Owner 约束，但各自保留真实 caller。用户直接操作 UI 的普通设置无须被伪装成 Assistant 请求。
- 跨页必须覆盖：Chat detach 后 Provider 不停止、同一会话在表盘/Settings/其他 App 重挂载、目标 App 失效、Provider 切换后旧事件与确认失效、音频 busy 与息屏；不从“Session 仍在”推导持续收音或授权仍有效。
- 音频优先必须验证原 Owner 暂停成功后 AI 可发声/采音、用户停止或换曲后不误恢复、AI 异常退出释放资源、全局音量/静音偏好不被临时策略覆盖。
- 历史验证覆盖跨页重挂载、数量及字节预算、持久写失败、断电恢复、用户删除、旧确认不复活；原协议会话恢复和历史文本继续需分别验证。
- 控制与显示验证覆盖：打开控制实际停止收音/播报并释放资源，关闭不自动开麦，迟到事件不重开；QS/确认/键盘期间按键不抢占且不排队；真实语音暂缓自动息屏，无输入退出和音频异常释放抑制，思考等待不永久常亮，PWR 手动息屏优先。

## Out of Scope

本轮不修改 firmware、不接入模型或 Provider、不运行设备操作；不增加 GUI automation、任意 Service 方法导出、自动联网、宠物玩法、常驻 Chat App、通用任务数据库或用户策略编辑器。跨页面系统会话已纳入设计；息屏常开收音、语音自动唤醒及长期记忆尚未纳入。

## Tickets

- [01 — 收敛 AI 系统能力与执行策略设计](issues/01-capability-policy-design.md)
- [02 — 设计系统能力调用契约](issues/02-design-invocation-contract.md)
- [03 — 审计亮度调用契约的兼容性与执行正确性](issues/03-audit-brightness-invocation.md)

## Further Notes

- [源码事实、缺口和首轮问题记录](records/2026-10-18-capability-design-baseline.md)。
- [跨页面会话决定、Service 与音频核查及第二轮问题](records/2026-10-18-system-assistant-session.md)。
- [快捷唤起候选的按键、手势和语音事实](records/2026-10-18-assistant-shortcut-options.md)。
- [底部反馈、AI 音频优先与最近会话历史的决定及缺口](records/2026-10-18-feedback-audio-history.md)。
- [Q6c 底部控制入口比较及 Q7/Q8a/Q8b 接受记录](records/2026-10-18-bottom-controls.md)。
- [Q6d 实体键候选与 PMIC/BOOT 事实边界](records/2026-10-18-physical-key-options.md)。
- [Q6d 双键分工接受、入口替代及当时下一轮 frontier](records/2026-10-18-physical-key-decision.md)。
- [Q10–Q12 接受与设计收敛核对](records/2026-10-18-session-controls-accepted.md)。
- [功能基线确认与调用契约事实核查](records/2026-10-18-invocation-contract-baseline.md)。
- [MCP/tool calling 映射与权限、风险声明核查](records/2026-10-18-tool-protocol-mapping.md)。
- [亮度调用契约的证据审计、复现及最小建议](records/2026-10-18-brightness-invocation-audit.md)。
- [系统能力调用契约提案](../../docs/development/ai-capability-contract.md)。
- 既有权威：[AI Native 产品要求](../../docs/design/product/02-ai-native.md)、[架构视图](../../docs/design/architecture/07-ai-native.md)、[系统能力接缝](../../docs/development/system-capability-seams.md)。


## Resolution

2026-10-18：用户确认整体功能基线后要求进一步设计调用契约。01 已完成产品访谈与权威文档同步，02 已交付基于现有 espocket_semantics 的目标契约提案；功能决定已接受，新增接口细节保持提案身份，不视为已发布 ABI。本 Effort 的设计交付完成，后续具体实现及硬件/Provider/资源验证继续由 009 等对应实施工作持有。

本轮只更新文档。范围空白检查无误；全仓 Markdown 检查的并行任务格式阻塞及本范围结果见 [核查记录](records/2026-10-18-invocation-contract-baseline.md)，不以外部错误推导本轮固件或契约实现完成。

2026-10-18 后续只读审计：[03](issues/03-audit-brightness-invocation.md) 已交付源码、规范、最小报文与执行探针的证据审计。确认产品亮度仍拒绝 Assistant、MCP 依赖链未进入当前 lock，且原始参数校验、可信操作关联、确认消费与提交排序尚未接通；保留 Owner/System/Provider 分工，不增加能力或框架。测试与文档检查的实际结果见该票及审计报告；本 Effort 继续表示设计和审计交付完成，不表示 AI 接入已完成。

2026-10-18 后续分工提案：用户希望先确定边界，再分别实现全局 Agent 与系统功能接口。已在[调用契约的首轮实现分工](../../docs/development/ai-capability-contract.md#首轮实现分工边界提案)补充两条实现线的责任、可信调用关联、类型化亮度交接、异步结果、取消失效与联合验收。复用 009/03、08 和 04、05；整票串行依赖的细化仍待边界接受，不自动标为已获接受或已开始 firmware 实施。首轮真实功能闭环继续只用亮度，其余已接受范围保持分阶段接入。
