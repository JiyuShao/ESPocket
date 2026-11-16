# 2026-10-20 保留现有工具与 Matt 的 Agent 协作复用研究

## 结论

在本次核对的方案中，最符合用户约束的是复用 Matt 自己的可组合技能与当前工具的原生 Agent 能力。Matt 已有选路、讨论落盘、Spec、依赖票、并行实现、集成和交接方法；本机也已有相应技能文件。无需为了这些职责另换研发平台。[S1][S2][S3]

`chief-of-staff` 是接近用户所说“与人交互入口”的现成参考：保持与用户对话，将具体工作放到独立上下文，通过文档指针交接。但它同时承担调度，上游位于 `in-progress`，并非已按本项目决定拆成两个持久角色的完整方案。推荐借用保护交互上下文、稀疏交接与可追溯记忆的方法，不原样启用全部规则。[S4]

项目需要衔接的是已确认的交互／协调职责边界，以及已有的授权、资源、固定交付、设备与发布门槛；不是另建一条 idea-to-ship 流程。核对的上游技能未提供不经适配即可覆盖 ESPocket 跨批次持续调度、单设备与已验 release 晋升的完整实现。[S2][S3][S4][P1][P2]

## 用户约束与研究边界

- 保留现有工具与 Matt 基础工作流，继续使用本仓库 Markdown tracker、既有 triage roles、CONTEXT、ADR 和 records。[P1]
- 交互 Agent 接收讨论、查询和明确控制指令；后台执行协调者保持唯一调度责任；普通讨论不自动扩大执行授权。已确认决定见[交互入口职责记录](2026-10-20-interaction-agent-and-existing-systems.md)。
- 本次直接读取本机文件、上游作者仓库和官方文档。没有安装或更新技能，没有创建 Agent／会话，没有联系现有执行者，没有操作分支、调度库、自动化或设备。
- 上游声明、源码阅读与本项目实跑结果分别对待。本次不声称验证了当前主聊天的活动或这些组合的实际吞吐。

## 原始来源

| 标记 | 实际阅读的来源 | 能支持的事实 |
|---|---|---|
| S1 | [Matt 官方 README](https://github.com/mattpocock/skills) | 技能定位为小型、可修改、可组合；支持配置既有 tracker；区分用户触发与模型触发的技能 |
| S2 | [ask-matt](https://github.com/mattpocock/skills/blob/main/skills/engineering/ask-matt/SKILL.md) | idea-to-ship 主链、设计与实现的阶段分工、复杂决策的 wayfinder 入口、上下文切换原则 |
| S3 | [implement-spec](https://github.com/mattpocock/skills/blob/main/skills/engineering/implement-spec/SKILL.md) | 就绪依赖图、后台实现子任务、每票独立 worktree／分支、集成执行者、交付后继续补位和组合审查 |
| S4 | [chief-of-staff 固定版本](https://github.com/mattpocock/skills/blob/5beb35b040e3de97e54fa9e386d7e42d15c295c2/skills/in-progress/chief-of-staff/SKILL.md) | 长期目标、保持对话、子任务隔离、文档指针和带日期／提交引用的历史记忆；位置为 in-progress |
| S5 | [OpenAI 官方 Subagents 文档](https://learn.chatgpt.com/docs/agent-configuration/subagents) | 原生分派、跟进、结果汇总、自定义角色 TOML、上下文噪声、权限继承和原生并发名额口径 |
| S6 | [Superpowers 作者仓库 README](https://github.com/obra/superpowers) | 提供独立子任务及两阶段审查，也定义自己的自动触发与强制开发流程 |
| S7 | [Skills 目录](https://skills.sh/) | 技能分发与 Matt 技能条目确实存在；目录热度不作为本项目兼容性或正确性证明 |
| P1 | [仓库工作流入口](../../../AGENTS.md)、[tracker](../../../docs/agents/issue-tracker.md)、[分诊角色](../../../docs/agents/triage-labels.md) | 当前项目使用的 Matt 落地约定 |
| P2 | [协调者协议](../../../docs/agents/coordinator.md)、[执行者协议](../../../docs/agents/executor.md)、[ADR-0026](../../../docs/adr/0026-development-integration-and-verified-release-promotion.md) | 当前执行契约与已确认的 develop／release／main 目标；不表示迁移已经实施 |

上游 `chief-of-staff` 页面显示最近修改为 `mattpocock/skills@5beb35b040e3de97e54fa9e386d7e42d15c295c2`，修改说明涉及带日期、提交引用的 wiki。其他链接按本日实际阅读的主分支页面记录，不把可变链接作为已冻结交付。

## 可以复用的现成能力

以下技能在本机 `/Users/jiyu/.agents/skills/<name>/SKILL.md` 均有文件，且本次完整读取。文件存在不代表已经被本会话启用、能被后台自动选择，或已配置为持久角色。

| 用户需要的职责 | 现成能力 | 建议用法及限制 |
|---|---|---|
| 判断现在该走哪个阶段 | `ask-matt` | 复用技能选路与阶段说明；它不是后台执行服务，也不是所有阶段的自动调用器。[S2] |
| 澄清目标并记住用户决定 | `grill-with-docs`／`grilling`、`domain-modeling` | 留在交互会话沿用现有流程，术语进入 CONTEXT，长期理由与日期证据分别进入既有权威位置。[S2][P1] |
| 把已讨论内容变成可执行工作 | `to-spec`、`to-tickets` | 保持原来的 Spec、纵向切片、blocking edges 和验收条件，不另设看板。[S2][P1] |
| 消化外部未整理的请求 | `triage` | 使用现有五种角色；已由 to-tickets 产出的就绪票不再强制走一遍 triage。[S2][P1] |
| 用户保持对话、具体工作隔离 | `chief-of-staff` | 借用对话、上下文保护与指针交接方法；其调度职责应交给本项目唯一执行协调者，不能形成两个派工入口。[S4][P2] |
| 按依赖持续并行实现 | `implement-spec` | 以其 frontier、独立 worktree、完成后补位、集成与复验方法为基础；实际准入和版本证据走现有项目协议。[S3][P2] |
| 跨会话或侧任务交接 | `handoff` | 引用原票、决定与版本，保留必要背景；该技能产物位于系统临时目录，不能替代仓库长期决定或验收证据。[S2] |
| 超出单会话的大型未知设计 | `wayfinder` | 按需使用决策地图；不是普通已就绪开发票的额外前置。其 tracker 操作需要先映射到本仓库格式。[S2] |
| 设计重复工作流 | `loop-me` | 本机正文只要求产出 workflow specs，不执行开发循环；上游目录也将其放在 in-progress，不能把名字当作自动运行能力。 |

`implement`、`implement-spec`、`ask-matt` 等本机文件包含 `disable-model-invocation: true`。Matt README 明确区分用户触发的编排技能与模型可调用的通用方法；角色映射不能据此宣称所有阶段都会自动触发。显式执行授权与项目准入继续按原有约定处理，不为已授权常规工作新增重复审批。[S1][P2]

## 必须保留的项目适配

### 交互入口不能照搬整个 chief-of-staff

上游让同一角色对长期目标负责、协调子任务并持续改进环境。用户已选择交互会话与执行协调者分离：交互侧读取状态、讨论、形成决定并转交明确指令，后台协调者独占领取、资源和在途执行管理。查询、解释和文档整理不需要为了套用“所有工作必须子任务化”而新增派工。[S4][P2]

上游新增 wiki 用于保存历史、日期与提交引用。本项目已有 CONTEXT、ADR、原票、records 和只读概览；可借用引用与过期核查原则，将记忆链接到这些位置，不需要再建立同一事实的第二权威副本。[S4][P1]

本次本机 `chief-of-staff` 文件未包含上游新增 Wiki 小节，说明本机文本与本日上游文本有差异。这不是更新或覆盖本机文件的授权。

### implement-spec 的方法不能覆盖已确认门槛

上游正文要求必要时将执行 worktree 重置到集成分支、交付前并入最新集成版本，最终解决 tickets 并清理 worktrees。本项目需作如下衔接：[S3][P2]

1. 保留已有未提交字节和固定基线；不把通用的 reset 指示用于覆盖已有工作。
2. 在已授权的票集合内计算 frontier；Spec 内全部工作或全仓 ready 集合不因此自动获得执行授权。
3. 执行者交付固定 commit，基线与组合发生变化时重新核对适用证据；集成写入保持唯一。
4. PR 目标与完成条件遵守 ADR-0026。develop 离线集成不能自动关闭仍持有真机条件的原票，不能按上游一般收尾步骤宣称设备或发布通过。
5. worktree 在交付可核验、现有执行安全停止且需要的产物被保存后，按本项目归档规则处理。

### 原生角色、技能与持久会话是不同对象

官方文档中，技能保存工作方法，自定义 Agent TOML 定义被分派角色；原生工具处理创建、跟进与结果收敛。创建角色文件本身不会建立一个供用户长期使用的独立会话，也不会自动把现有主聊天改成新的职责。[S5]

本次读取的项目 `.codex/agents/` 有 coordinator、worker、reviewer、integrator、device 五个配置，coordinator 的描述仍合并需求／设计与执行。用户确认的交互／协调拆分目前保存在决定记录中，不能报告为已启用的运行方式。[P2]

原生 `agents.max_concurrent_threads_per_session` 统计被派生的会话，排除 primary；项目 `scripts/agents/run.py` 的 `runtime_limit` 则包含协调者。两种预算需要显式换算，不能把同一数值直接当作同一口径。本次项目配置的原生上限为 3；这不改变用户已确认的起步预算，也不授权扩大并发。[S5]

### 当前需核对的接口缺口

- 活动原票由执行协调者单写；交互侧只交接已确认变化及引用。回执至少说明收到何种动作、对应范围与版本、是否已应用及等待原因，不用“已发消息”冒充“已生效”。该分工已由用户确认，仍需进入角色操作说明。
- `scripts/agents/run.py` 本次阅读的 `claim` 按 Effort 目录检查授权。若用户只授权某 Effort 的部分票，协调者仍需严格按原授权选择；未来如要求机器强制检查精确票集合，应在原协议接口上补齐，而不是另建 tracker。
- [039/08](../issues/08-continuous-loop-scheduling.md) 已持有持续调度与补位的待实施范围。Matt 的 implement-spec 提供一次 Spec 内的执行方法，不能单独证明跨轮唤醒、恢复和全局资源预算已接通。
- `wayfinder` 原文要求单独的 decision 标签与 tracker 的 Wayfinding operations；本仓库现有五种 triage roles 和 tracker 文档尚未定义这一映射。普通任务无须引入它，确需大型决策地图时再形成兼容适配。

以上是源码／文档阅读发现，不是对运行中协调者的行为结论；本次没有读取或变更其实际领取。

## 外部方案比较

Superpowers 确实提供独立子任务、并行分派与“先 Spec 符合性、再代码质量”的两阶段审查，但也定义自动触发的 brainstorming、planning、TDD 与收尾流程，并称这些流程为 mandatory。把整套流程叠加到 Matt 会产生阶段与权威的重叠。建议仅在某个具体缺口出现时参考相应提示或检查方法，不作为当前整体启用方案。[S6]

BMAD 等完整工作流与 OpenHands／LangGraph 平台的初查事实保留在[前一记录](2026-10-20-interaction-agent-and-existing-systems.md)。依用户最新约束，不继续以换平台或更换基础流程作为研究方向。Matt README 本身明确选择小型可组合技能，而不是接管整条流程，这与当前需求相符。[S1]

## 推荐衔接顺序

1. 继续使用现有工具。交互会话沿 Matt 的 ask-matt、讨论落盘、Spec 和 tickets 路线工作，执行协调者沿 implement-spec 的方法处理已授权工作。
2. 优先补一份简短的项目交互职责说明，并引用既有协调／执行协议与已确认决定；把转交、回执、单写和状态核查说清楚。避免再写一套通用研发流程。
3. 后续实施先用一个小范围任务验证“交互讨论 → 明确授权 → 协调回执 → 固定交付 → 可核查状态”，再验证暂停与恢复；这些是后续验收建议，本次未执行。
4. 持续调度继续由 039/08 衔接原生能力与项目执行保障，分支和发布晋升继续由 039/07 与原票负责。已有代码复用与精简的取舍以实测为依据。

这些是研究建议，未额外创建实施票或把任何未授权 backlog 纳入执行。

## 本机阅读样本身份

研究时主 checkout HEAD 为 `f9546491e2f932138e43126d3109a3c2f527b07f`，工作区存在多项既有未提交变更。以下 SHA-256 标识实际阅读文本，不能用该 HEAD 冒充未提交文本的版本。

| 样本 | SHA-256 |
|---|---|
| 本机 `chief-of-staff/SKILL.md` | `6cc6e47ab5022f3e45e5be0fedbb0f6e645f4f0190d6b0c51c7cd60c2d7c1d98` |
| 本机 `ask-matt/SKILL.md` | `1371f5ce005de0992a44b137748bfb960a56948aa9871b405fe9d90b24332e3c` |
| 本机 `implement-spec/SKILL.md` | `7a22dd2e60b8fcece478ced9d2533582adf3520d695acd3ab715341535c9e56d` |
| 项目 `docs/agents/coordinator.md` | `3dcb26b92cf0b810ae9395bdfb934efb04f08f652b6ad5619dd64a028c76eae1` |
| 项目 `.codex/agents/espocket_coordinator.toml` | `d4960ec4e53e03dfa7c9ef652749286a6c8dd531bd594f21bedbae7903961244` |
| 项目 `scripts/agents/run.py` | `2ff9bf1b03ca886605c84a6c7b663db66d184885c42a0811432c6f6c07349841` |
