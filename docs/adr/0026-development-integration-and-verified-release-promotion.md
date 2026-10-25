# ADR-0026: 开发集成与已验发布批次晋升分离

- Status: `accepted`
- Recorded: 2026-10-20
- Origin: 用户在侧聊 01a15811-003b-7e02-93c3-977aed7a5432 确认无设备并行开发、develop/release/main 分工及验收后自动晋升，并要求落盘

ESPocket 使用 `develop` 接收经离线验证的交付，从其固定版本建立 `release/<batch>`，完成该发布验收批次规定的验证后，经受保护 PR 晋升 `main`。2026-10-24 用户确认以 PR 接收交付；当前默认自动创建／更新 PR，由用户合并，替代原自动合并方式。开发分支在验收期间继续前进；进入 `main` 的仅是已验固定内容。这样设备缺席不会阻塞并行开发，`main` 又保留已验产品基线的含义。

本决定补充分层测试的 [ADR-0025](0025-layered-testing-and-evidence.md)，保留其六层模型和证据限制，将先前离线验证后可直接进入 `main` 的工作流替换为 develop 集成、release 验收、main 晋升。长期操作规则由[主 Agent 协议](../agents/coordinator.md)持有；实施由 [039/07](../../.scratch/039-parallel-delivery/issues/07-development-release-promotion.md)持有。

## Considered Options

- 离线交付直接进入 main：流程较短，但 main 同时混合待硬件验证与已验内容，难以表达当前可信产品基线。
- 所有交付等设备验收后才能集成：限制真机待验积压，却阻塞无设备期间的并行开发和组合测试。
- develop 持续集成、固定 release 独立验收：增加分支与证据关联成本，换取开发吞吐与验收版本相互独立，用户选择此方案。

## Consequences

发布验收批次的源码、配置、锁定依赖、补丁、资源、测试版本、数据条件和候选产物身份必须绑定。release 名称或源码一致本身不是验收通过；完成一次规定验收后复用已有证据，合并动作默认由用户在 PR 中完成。需要人工判断的首次物理体验仍由原票规定。

晋升优先复用已验证产物；重新构建必须核对输入及产物身份。main base、release head 或实际组合内容变化时重新核验并补齐受影响证据。远端必需规则与审批仍须满足，缺少权限或套餐能力时保留 PR，不绕过保护。

本次只记录已接受决定，不表示分支、PR、CI、heartbeat 或自动晋升已迁移。迁移和持续调度分别由 [039/07](../../.scratch/039-parallel-delivery/issues/07-development-release-promotion.md)与 [039/08](../../.scratch/039-parallel-delivery/issues/08-continuous-loop-scheduling.md)验收。

2026-10-24 修订：[自动 PR 交付决定](../../.scratch/039-parallel-delivery/records/2026-10-24-automatic-pr-delivery.md)将真实 PR 链接纳入批次交付条件，检查通过后自动提交，默认等待用户合并。2026-10-20 的自动晋升授权保留为历史；当前合并方式以本次修订及 Orchestrator 协议为准。
