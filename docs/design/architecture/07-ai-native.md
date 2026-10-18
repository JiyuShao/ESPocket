# 07 — AI Native 架构

## 目的

定义 AI Native 如何横向连接 System、Shell、Brookesia Service 与 App 的稳定产品语义，同时保持真实 Owner、实际调用者、授权和生命周期。

## 支撑的产品要求

- [OVR-004、OVR-007–OVR-010](../product/01-overview.md)
- [AIN-001–AIN-027](../product/02-ai-native.md)
- [APP-011–APP-015](../product/04-app-contract.md)
- [TRU-011–TRU-014](../product/05-runtime-package-trust.md)
- [DSC-011–DSC-014](../product/06-application-discovery.md)

## 结构

![ESPocket AI Native 架构](assets/ai-native-architecture.svg)

```text
User Intent / Scoped Grant  (policy facts)
              ↓
          Assistant
              ↓
           Session
              ↓
         Invocation
              ↓
         Capability
              ↓
System | Shell | Service | App  (real Owners)
              ↓
   Brookesia public seams / HAL adapters
```

每项 Capability 包含稳定 identity、Owner、Context / Action / Event 等契约属性、Permission 与 Action Risk 等策略输入、生命周期、取消边界以及结果语义。`Context`、`Action`、`Event` 是 Capability 的契约属性，不是 Assistant 的额外运行时对象。

## 架构不变量

| ID | Invariant |
|---|---|
| AIA-001 | Assistant 组合用户目标，但不拥有目标状态、副作用、资源或生命周期。 |
| AIA-002 | Capability 位于真实 Owner Seam，不集中到第二套全局 AI Manager；旧称 Semantic Registration 不作为独立运行时对象。 |
| AIA-003 | 每次访问都绑定实际调用者，并依次应用 User Intent、Scoped Grant、风险规则和 Owner admission。 |
| AIA-004 | Context、Action 与 Event 只表达稳定产品语义，不暴露 GUI 控件、任意方法、HAL handle 或对象转储。 |
| AIA-005 | Action 结果来自 Owner 可观察事实；未知结果不得报告为成功或自动重试副作用。 |
| AIA-006 | 取消只阻止尚未越过提交边界的工作；提交后的结果遵守 Owner 契约。 |
| AIA-007 | App registration 绑定单次 Running Instance；跨 App 生命周期能力由 Brookesia Service 拥有。 |
| AIA-008 | Capability Discovery 只描述可用能力，不授予 Context 读取或 Action 执行权限。 |
| AIA-009 | Assistant Session 的承载独立于前台 App Running Instance；页面绑定和解绑不停止会话。协议会话与音频继续由既有 AgentManager / Provider Service 链路持有，System 装配产品授权和生命周期策略。 |

## 跨页面会话

Assistant Session 属于系统能力的生命周期，Chat App 与 Shell 呈现均为访问端。Chat 停止时解除自己的订阅和 UI 资源；结束 Assistant Session、停止 Provider 与撤销授权走明确的产品会话边界，不能由任意页面的 `on_stop` 隐式触发。

复用既有 AgentManager / Provider 的协议会话，不新增第二个 Conversation Owner。System 关联本地用户交互、会话代次、User Intent / Scoped Grant 与执行请求；这些产品授权关系不能代替 Provider 协议会话，亦不形成另一套能力 registry。前台页面只读取获准的会话呈现投影，不持有权限证明。

跨页面不会使原目标 App 的能力永久有效。每次 Action 仍核实目标 Running Instance、Owner 和 framework admission；会话继续而目标已停止时，应明确告知目标能力失效。新的页面也不能自动成为旧确认的目标。

会话的全局入口、Overlay 呈现、息屏与音频冲突遵循[产品契约](../product/02-ai-native.md)，不从跨页面范围推导常开麦克风或无限期联网。

Board/输入 Adapter 由单一 Owner 采集 AI 键的去抖与时间事实，System 将其解释为打开 Assistant 或已有会话控制的产品意图；Quick Settings 备用按钮汇合到同一系统请求，由既有 Service binding 接入有效会话。当前板以正常运行时复用 BOOT 为目标，板级接线与启动恢复行为须验证；PWR 继续承担导航、显示与硬件关机职责。App、Settings 与 Provider 不并行监听 GPIO，实体键不直接绑定某个 Agent callback。

Shell 负责状态和控制呈现，不为 Assistant 保留顶端按住或全局底边上滑触区。按键识别、面板可见、音频就绪和 Action Permission 分别遵守自己的 Owner 事实；入口请求不授予业务授权，也不能代替本机触屏确认。底部状态胶囊不截获触摸，Overlay 仲裁继续遵守原请求身份和期限。

QS、业务确认或键盘已接管输入时，System/Shell 拒绝当次 AI 键入口，不持有等待上层关闭的唤起队列。Quick Settings 内用户明确点击的备用按钮仍是独立的新鲜入口，须通过原 QS 收起和请求有效性检查，不回放先前按键。Assistant 控制面板复用 Shell 既有呈现边界，不持有 Core Dialog 队列或替其他请求作确认。

打开会话控制时，System 经既有 Provider/音频 Owner 停止收音和播报、释放占用；Shell 依据完成事实呈现暂停。关闭面板只解除呈现，明确继续才重新申请音频，已有提交操作保留原请求身份观察结果。释放期间的迟到音频事件须按原会话/音频操作代次处理，不能因旧回调重开麦克风；不新增会话状态机镜像或通用音频管理器。

Shell 依据有效会话与音频事实在底部胶囊呈现聆听、思考和播报，不以胶囊建立另一套会话状态机。System 装配语音交互优先于普通 App 的音频策略，暂停或临时增益由原 Audio/播放 Owner 执行；音频资源、播放进度及恢复有效性仍由原 Owner 负责，不能把设置全局音量当作临时降音。

System 将实际收音/播报事实接到现有 Display 自动息屏策略，临时抑制只绑定有效音频占用，退出后恢复原超时规则，不写入用户自动息屏偏好。思考、工具等待和页面可见均不充当音频占用证明；无输入收音通过真实 Provider/音频接入路径有界退出。PWR 手动息屏保持优先，音频失效或停止必须释放临时抑制，不能让遗留界面持续常亮。

最近会话的本地记录由系统会话接入边界持有，Chat 与 Shell 按需读取同一份记录。持久 IO 通过现有 Storage Service 执行；记录只描述已观察到的消息与操作事实，不复制 Provider 的协议状态，也不把历史目标当成新授权。归档读取与实际 Provider 恢复分别走明确的能力边界。

归档默认保留最近 10 个会话，独立于 Chat App 生命周期持久化。历史继续通过 Provider 明确的上下文接入 seam 建立新的有效交互关联，不重放操作；本地会话身份可以跨连接，原协议连接身份及授权不能由归档重建。息屏时沿原 Audio Owner 停止收音与播报，唤醒只恢复有效呈现，不自动申请新采音。

## AI Native

每个系统设计都必须作 Exposure Decision：开放稳定语义、明确不开放，或延期并保持能力不可发现。UI 可用不自动意味着 Assistant 可用，Assistant 可发现也不自动意味着获权。

能力 Adapter 是具体语义与 Owner Interface 的防腐层。它应该保持小 Interface，把授权后的调用、结果观察和生命周期绑定集中在一个 Seam；只有出现第二个真实 Adapter 后才提取共同结构。

能力定义、可信调用关联、参数化准入和确认提交的目标接口提案见[系统能力调用契约](../../development/ai-capability-contract.md)。内部执行保持类型化，Provider Adapter 在协议边缘映射 schema，不将通用 JSON 分发提升为业务 Owner。

## Code Anchors

- [system.cpp](../../../firmware/components/espocket_system/src/system.cpp)
- [circular_shell.cpp](../../../firmware/components/shell_circular/src/circular_shell.cpp)
- [Display lifecycle](../../../firmware/managed_components/espressif__brookesia_service_display/src/display_lifecycle.cpp)
- [Display backlight](../../../firmware/managed_components/espressif__brookesia_service_display/src/display_backlight.cpp)

## 相关决策

- [ADR-0006](../../adr/0006-ai-semantic-access-stays-with-real-owners.md)
- [ADR-0007](../../adr/0007-ai-authority-comes-from-user-goals.md)
- [ADR-0008](../../adr/0008-app-ai-capabilities-follow-the-running-instance.md)
- [ADR-0009](../../adr/0009-ai-native-is-a-foundational-design-dimension.md)
- [ADR-0021](../../adr/0021-assistant-session-survives-page-navigation.md)
- [ADR-0023](../../adr/0023-assistant-uses-dedicated-runtime-key.md)

## 非目标

- 指定模型、Assistant UI、语音供应商或传输协议。
- 建立第二套状态、生命周期、权限数据库或 Service plane。
- 让 App prompt、package manifest 或 Capability Discovery 自动产生用户授权。
