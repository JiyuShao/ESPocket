# 2026-10-20 开发分支、发布晋升与持续 loop 决策

## 来源与授权

用户在侧聊 01a15811-003b-7e02-93c3-977aed7a5432 通过 grill-me / grill-with-docs 明确确认本记录中的设计，随后要求“帮我落盘”。当前授权为文档、术语、ADR 和任务票落盘；未在本侧聊授权操作主聊天的执行者、分支、PR、CI 配置、调度库或 heartbeat。

## 已确认决定

- 无设备期间优先交付基础，持续并行开发与离线测试；不以“最多新增一个待真机批次”限制开发。
- feature 经 PR 进入 develop；从固定 develop 版本创建 release/<batch>。release 验收期间 develop 可继续接收其他交付。
- 验收版本 A 时 develop 推进 B/C，本次只晋升 A。release 修复回流 develop；版本及组合变化需重新核验受影响证据。
- release 完成规定的一次验收后，同一固定内容和候选身份通过受保护 PR 自动进入 main，无第二次人工产品审批。物理体验的首次必要判断仍按原票执行。
- 当前首批 PR #1 也迁移到 develop 流程；该操作属于后续实施，本文不声称远端状态已经改变。
- 沿用已接受的 040 六层体系，不重新选型。先做 01 矩阵；02/04/05 对齐接口后按独立范围并行；03 依赖 02，06 汇合。无设备推进前四层及候选构建，后两层保留未验。
- 任务先通过授权、依赖、写入冲突和资源准入，再按失败/安全/构建与 CI 阻塞、公共前置、用户产品优先级、同级等待时间和任务序号选择。优先消化复验与集成交付，避免只开新任务。
- 主 Agent 加最多两个子 Agent 起步，开发/研究/测试/审查动态分配名额，全部 medium、模型继承；受实际更低硬上限和主机预算限制。集成写入串行，完整构建初始并发一。
- 活动期间持续调度、完成后补位；heartbeat 负责再次唤醒与恢复。单项等待设备不阻塞其他独立离线工作；无可执行授权工作或必须用户决定时保存现场并说明等待。

## 权威位置与后续

长期理由见 [ADR-0026](../../../docs/adr/0026-development-integration-and-verified-release-promotion.md)，操作规则见[主 Agent 协议](../../../docs/agents/coordinator.md)，测试分层继续由[测试策略](../../../docs/development/testing-strategy.md)持有。词汇使用根 CONTEXT，不另建 glossary。

新增 [039/07 分支流程迁移](../issues/07-development-release-promotion.md)与 [039/08 持续调度](../issues/08-continuous-loop-scheduling.md)，均保留未完成清单。主协调实施前核对最新 PR/远端状态和现有执行，再安排领取；不从本记录推断当前全部 backlog 已被授权。

本次没有创建 Git 分支、修改 PR、提交代码、启动 Agent、改变自动化或访问设备。历史 records 保留旧方案当时的事实，当前分支政策以 ADR-0026 与主 Agent 协议为准。

后续独立讨论确认了[交互入口职责边界](2026-10-20-interaction-agent-and-existing-systems.md)，并开始核对现成 Agent 体系。该记录不表示运行中的协调者已拆分或工具迁移已执行。
