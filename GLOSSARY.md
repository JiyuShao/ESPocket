# ESPocket glossary

本词汇表定义 ESPocket 的产品、开发和验收语言。任务需求、状态与验收结果以 GitHub Issue 和 Pull Request 为准；仓库不提供本地任务看板、后台调度器或自动派工入口。

## Development vocabulary

**GitHub Issue**：需求、范围、依赖、验收条件和任务状态的权威记录。

**Pull Request**：代码交付、审查、检查结果和合并事实的权威记录。

**Manual execution**：用户发起一个工作回合，执行者在明确分支或 worktree 中完成 Issue，运行适用检查并交付固定 commit。

**Device Operation**：在明确授权和单设备边界内执行的一次设备操作，包含备份、测试、恢复和原始证据；它不是独立任务看板。

## ESPocket product vocabulary

ESPocket 是基于 ESP-Brookesia、面向 ESP 系列轻量智能设备的应用平台。本词汇表规定产品、应用、交互和 AI Native 的统一语言。

## 平台边界

**ESPocket**：
基于 ESP-Brookesia 组织 System、Shell、App 与 Service 的产品平台；它不等同于目标设备或某一种 Shell。
_Avoid_: ESPocket OS、PocketOS、PocketPet、Circular Shell

**ESP-Brookesia**：
ESPocket 使用的上游基础应用框架，包含 System Core、GUI、Runtime、Service 与 HAL 等能力。
_Avoid_: ESPocket Framework、vendored Brookesia

**ESPocket System**：
将 Brookesia 能力、产品策略和当前 Shell 组成一个可启动产品的系统装配与生命周期边界。
_Avoid_: ESPocket Platform、ESPocket Framework

**Shell**：
系统拥有的主要交互环境，包含系统 Surface、导航和 Overlay；它是产品角色，不是应用执行模型。

**Circular Shell**：
ESPocket 面向圆形触摸设备的首个 Shell 实现。
_Avoid_: ESPocket、通用 Shell Framework

## 应用模型

**Native App**：
编译进固件并由 Brookesia System Core 管理的应用执行模型。

**Runtime App**：
从受支持的软件包加载并由 Brookesia System Core 管理的应用执行模型。
_Avoid_: Plugin

**System App**：
由系统提供或预装的应用产品角色，其执行模型仍是 Native App 或 Runtime App。

**Reference App**：
随产品可见交付、用于持续验证共同 App contract 的 App；其执行模型仍是 Native App 或 Runtime App。
_Avoid_: hidden test app、长期隐藏样例

**Shell App**：
以隐藏 Native App 承载 Shell 生命周期的框架角色；它不属于普通 Launcher 应用集合。

**Running Instance**：
App 从一次成功启动到停止、崩溃或回收之间的单次运行身份。
_Avoid_: App installation、persistent app identity

**Foreground Restoration Projection（前台恢复投影）**：
依据当前 Running Instance 的有效性选择页面呈现和显示来源的恢复目标；不重新启动 App，不延长 Running Instance 生命周期。

**Build Candidate（构建候选）**：
基于确定输入生成、等待后续验收的交付产物；候选身份与已通过的验收证据分别记录。

## 测试与证据

**Product Candidate（产品候选）**：
使用完整产品输入生成、供最终产品验收的固件产物；它与包含额外诊断或故障注入能力的 Test Image 分别标识。

**Release Batch（发布验收批次）**：
由固定交付、Product Candidate 及其规定验收条件组成的一组发布内容；其证据绑定该组内容，后续交付属于其他批次。
_Avoid_: 最新开发版本、release 名称即验收通过

**Host Business Flow（Host 业务链路）**：
在受控硬件替身上运行真实产品代码，验证多个 Owner 串联后的软件状态和生命周期结果。
_Avoid_: 真机通过、模拟器整机

**Test Image（测试镜像）**：
为诊断、故障注入或异常时序构建的测试固件；它用于验证软件边界，不能作为 Product Candidate 的发布证据。
_Avoid_: 发布固件、候选镜像

**Physical Acceptance（物理验收）**：
在真实设备、真实输入和真实输出条件下，对触摸、显示、音频、传感器、连接、功耗或性能作出的硬件结论。
_Avoid_: 合成输入通过、截图通过

**Evidence Attempt（证据尝试）**：
一次绑定了输入、环境、命令、结果和限制的不可变测试记录；重试必须创建新的 Attempt，不能覆盖旧失败。
_Avoid_: 最终测试结果、最新报告

**Delivery Stage（交付阶段）**：
面向用户的一条交付主轴：待开发、执行中、待合并、待生成候选、待验收、验收中和完成；已暂停与已取消是控制／终态。
_Avoid_: 把阻塞、待用户、stale 或失败当作第二套主状态

**Execution Observation（执行观察）**：
后台对交付阶段的事实解释，包括 planned、ready、running、blocked、stale、succeeded、failed 和等待对象、证据有效性与下一动作。
_Avoid_: 用观察结果替换 Delivery Stage，或把计划消息当成 running

## Shell 交互

**Watch Face**：
Circular Shell 的系统主界面，也是 Home 的固定目标和 Home Space 的中心锚点。
_Avoid_: Home page、Launcher

**Home Space**：
以 Watch Face 为中心，包含上方 Quick Settings、下方 Launcher 和左右内容 Card 的系统一级交互空间。

**Card**：
Home Space 左右序列中的一级页面位置，可由 Shell 内容或 App 占据；它描述在 Home Space 中的呈现角色，不改变 App 的安装身份。
_Avoid_: generic UI card

**App Card**：
由 App 提供、占据 Card 位置的专门界面形态；与完整 App 页面属于同一 App，但在 Home Space 中受其导航规则约束。
_Avoid_: App shortcut、完整 App 页面

**App Page**：
完整 App 内的一种页面类型，由 App 声明稳定身份；同一类型的不同内容实例仍属于同一 App Page。
_Avoid_: App Card、页面实例

**App Root**：
App 导航任务的起点页面；它不提供 Back。

**Launcher**：
从 Watch Face 进入、用于查找并启动可用 App 或明确 Shell 内部目标的系统 Surface。
_Avoid_: Home

**Quick Settings**：
从 Watch Face 进入、用于快速查看或切换系统状态并进入对应 Settings 页面的系统 Surface。

**Home**：
结束当前导航任务并前往 Watch Face 的系统级导航意图。
_Avoid_: Back、Launcher、Home page

**Back**：
返回 App 当前导航任务中的上一页面的页面级导航意图；App Root 不提供 Back。
_Avoid_: Home

**Display State**：
与当前 Surface 和页面导航正交的屏幕点亮或熄灭状态。

**Shell Surface**：
任一时刻占据主要交互区域的顶层系统页面，包括 Watch Face、Card、Launcher 与 Quick Settings；这些页面共同构成 Home Space。

**Shell Overlay**：
由 Shell 覆盖当前 Surface 或 App 的系统控件或临时提示层，不属于普通 Back 栈。

## AI Native

**AI Native**：
ESPocket 的产品设计维度，使 Assistant 能在既有 Owner、授权和生命周期边界内使用产品语义。
_Avoid_: AI layer、AI App、第二套系统

System 的 AI 运行模型只保留下面六个核心概念。它们是稳定的产品词，不把 `AssistantRuntime`、generation、Scope、Owner lifetime、AgentManager 或底层 Service 名称提升为公共概念。

**Assistant**：
System 持有的全局 AI 入口和会话协调者，负责把用户交互关联到获准的 Capability，并协调调用结果。
_Avoid_: XiaoZhi、ESP-Claw、Agent Manager、AI Manager

**Session**：
一次跨页面的 Assistant 会话；它独立于 Chat 页面和其他 App 的 Running Instance，直到用户结束、系统失效或明确撤销。
_Avoid_: Chat App Running Instance、页面停留、Conversation Owner

**Capability**：
System 或真实 Owner 对外提供的一项稳定产品能力，例如 `display.brightness.set`；它包含可发现的输入、结果、风险和生命周期约束。
_Avoid_: method export、GUI automation、raw API exposure、Semantic Registration（作为独立运行时对象）

**Owner**：
对一项状态、副作用和生命周期负最终责任的 System、Shell、Service 或 App；Capability 的最终准入、提交和结果事实归 Owner。

**Confirmation**：
System/Core Dialog 为一次 Invocation 收集的本机用户确认阶段，绑定该调用的目标和参数；它不是独立的执行系统，也不是授权数据库。

**Invocation**：
一次具体 Capability 调用及其进度、确认关联和最终结果；失败、取消或结果未知都属于 Invocation 的结果语义。

六个概念的关系是：

```text
Assistant
  └─ Session
      └─ Invocation
          └─ Capability
              └─ Owner
```

`Confirmation` 是 `Invocation` 的一个阶段。`Result` 是 `Invocation` 的结果字段，不单独建立新的核心概念。

应用只看到下面三个概念：

**Assistant Session（助手会话）**：
应用绑定或解除当前 System Session 的呈现关联；绑定页面不拥有会话，也不自动开始收音。

**Assistant Control（助手控制）**：
应用请求开始、暂停、恢复或结束当前 Session 的受控入口。

**Assistant Snapshot（助手快照）**：
应用读取当前 Session 的状态和有限文本历史；快照不包含权限、Owner 身份、确认凭据或底层 Service 状态。

应用侧稳定操作为：

```text
attach() / detach()
start() / pause() / resume() / end()
snapshot()
```

当前 `espocketAssistant` 是经过 System 验证的内置 Chat App Bridge，不是普通第三方 App SDK。应用不能直接调用 AgentManager、Display Service、Audio Service 或 Storage Service，也不能提交 `confirmed`、Grant、Scope、generation、Dialog ID 或 Owner 身份。

以下词仍可出现在 Capability 契约中，但它们是 Capability 的契约属性或 System 的策略输入，不是额外的 Assistant 核心对象：

- `Context`：Owner 提供的、按授权读取的状态事实。
- `Action`：Invocation 请求执行的语义操作。
- `Event`：Owner 已观察到的事实通知。
- `Permission`：本次读取、订阅或 Invocation 的有效准入结论。
- `User Intent`：用户当次交互提出的有边界目标。
- `Scoped Grant`：限定 Capability 范围和期限的授权事实。
- `Action Risk`：本次 Capability 参数带来的影响和可逆性分类。
- `Capability Discovery`：可发现 Capability 的最小描述，不授予使用权。

新文档不要把 `Semantic Registration`、`Capability Registration`、`InvocationContext`、`AdmissionDecision` 或 `ExecutionMode` 当作新的公共概念；需要表达时，分别写成 Capability 的声明、调用关联、准入结果或具体执行策略。

**Exposure Decision**：
一项 Capability 是否开放、明确不开放或延期的产品决定；它是设计决定，不是运行时实体。

**Brookesia 防腐层**：
在选定 Capability 上转换 ESPocket 产品语义与锁定版 Brookesia 公开接口的 Adapter seam。
