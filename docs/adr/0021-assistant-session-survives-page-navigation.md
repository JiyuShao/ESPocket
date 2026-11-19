# ADR-0021: Assistant Session 独立于前台页面生命周期

- Status: `accepted`
- Recorded: 2026-10-18
- Origin: 036 方案首轮访谈，用户明确要求 Q3 做成跨页面的系统能力；其余 Q1、Q2、Q4、Q5 接受推荐

## Context

当前 Chat App 停止会停止 Agent 并清除页面历史。如果系统能力执行和会话跟随 Chat Running Instance，Assistant 打开设置或其他 App 就可能失去对话与操作结果的反馈通道。让 Chat 常驻或复制一个后台 Conversation Owner 则会造成资源和生命周期冲突。

## Decision

Assistant 是跨页面的系统能力，Assistant Session 不随前台页面或 App 切换而结束。Chat App 和 Shell 作为呈现、输入访问端，页面解绑与用户结束会话分开。

跨 App 的承载沿用既有 Brookesia Service 边界。协议会话与音频复用既有 AgentManager / Provider 链路，System 装配产品生命周期及授权关联；不创建第二个 Conversation Owner，也不把其他能力 Owner 的状态移入 Assistant。

目标 App 注册仍绑定其 Running Instance；会话跨页面存续不能使已停止 App 的 capability 或旧授权复活。

## Consequences

- 当前 Chat 的 `on_stop` 需要解除 view 绑定，不再作为整个系统会话的 Stop 入口；操作结果由系统会话通道接收。
- 明确结束会话、Provider 失效、授权撤销与页面变化必须分开处理；具体交互策略由产品契约继续收敛。
- 全局入口、息屏收音、音频抢占、会话保留时长和历史策略尚未由本决策确定。
- 这是目标架构选择，不能视为已有跨页面实现或 Provider 已具备可信 turn 关联。

## Alternatives rejected

- 跨 App 导航结束本次聊天：无法满足用户要求的跨页面系统能力。
- 为保持会话让 Chat App 永久运行：把系统能力错误绑定到页面执行模型。
- 新增并行 AI Manager 和后台会话：重复既有 Service、协议会话与授权职责。

参见 [产品要求](../design/product/02-ai-native.md)、[架构视图](../design/architecture/07-ai-native.md)和 [036 方案](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F036-assistant-system-capabilities%2F%22)。
