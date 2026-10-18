# ADR-0024: 固定 Assistant 的核心术语

- Status: `accepted`
- Recorded: 2026-10-18
- Origin: AI 能力调用契约与跨页面 Assistant 设计收敛

ESPocket 将 AI 领域的稳定模型固定为六个 System 核心概念：`Assistant`、`Session`、`Capability`、`Owner`、`Confirmation` 和 `Invocation`。`Confirmation` 是 `Invocation` 的阶段，结果也是 `Invocation` 的一部分；不再把 `AssistantRuntime`、`AgentManager`、Scope、generation、权限库或底层 Service 提升为新的产品概念。

应用只看到三个概念：`Assistant Session`、`Assistant Control` 和 `Assistant Snapshot`，对应绑定、解除、开始、暂停、恢复、结束和快照读取。`Context`、`Action`、`Event`、`Permission`、`User Intent`、`Scoped Grant`、`Action Risk` 和 `Capability Discovery` 保留为 Capability 契约属性或 System 策略输入，不作为额外的 Assistant 生命周期对象。新文档不得重新引入 `Semantic Registration`、`Capability Registration`、`InvocationContext`、`AdmissionDecision` 或 `ExecutionMode` 作为公共概念。

这样可以让协议字段、实现部件和授权事实落在已有六个概念之下，避免每次讨论接口或生命周期时产生新的同义词。既有历史 ADR 和 records 保留原始措辞；当前 glossary、架构和开发契约以本 ADR 为准。
