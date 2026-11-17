# AI Native foundation

Sequence: 009

Status: active
Blocked by: 无全局实施顺序阻塞；各 ticket 保留自身前置。

Implementation order: 用户于 2026-10-03 授权先启动 009；008/03 的剩余真机验收保持独立，不再阻塞 009/01–02。

## Problem Statement

ESPocket 需要让 AI access 成为产品与架构设计的一部分，同时不创建第二套 state、authorization 或 lifecycle 系统。

## Solution

要求每个系统设计记录 Exposure Decision；通过真实 Owner 与 Brookesia 公开 seam 建立 brightness tracer bullet；再把已验证语义扩展到 App 与 Service capability。

## User Stories

1. 作为用户，我希望 Assistant action 代表我已经确认的目标。
2. 作为系统 Owner，我希望继续持有状态与副作用。
3. 作为 App author，我希望 semantic capability 具有明确 lifetime 与 permission。
4. 作为产品设计者，我希望每个新 capability 同时考虑 human 与 AI access。
5. 作为安全 reviewer，我希望 caller、grant、risk 与 framework admission 一起评估。
6. 作为 maintainer，我希望特定 Brookesia 版本细节封装在聚焦 Adapter 后。

## Implementation Decisions

- AI Native 是底层设计维度，不是 App type 或 manager layer。
- Context、Action 与 Event 在真实 Owner 边界注册。
- 必须具有 User Intent 或 Scoped Grant；App/Agent request 不构成 authority。
- App capability registration 属于一个 Running Instance。
- Brightness 是第一个 capability seam；抽象等待第二个真实 capability。

## Testing Decisions

- 从产品 UI 与 Assistant 调用同一 brightness semantic Action，并分别验证 caller authorization。
- 覆盖 read、set、Event、denied、canceled-before-submit、uncertain-after-submit 与 Owner failure 结果。
- 证明不存在重复 brightness state 或直接 HAL access。
- 第一条 seam 可信后，再增加 Native 与 Runtime lifecycle 测试。

## Out of Scope

01–07 主干不承担语音 Provider 选型和接入，AgentManager / XiaoZhi 专项由 08 单独持有；ESP-Claw 集成、第二套全局 AI Manager、GUI automation，以及 package trust 与 Runtime isolation 票关闭前的 remote Runtime AI capability exposure 仍排除。

## Tickets

- [01 — 定义 Semantic Registration 契约](issues/01-define-semantic-registration-contract.md)
- [02 — 构建 brightness semantic Adapter](issues/02-build-display-brightness-adapter.md)
- [03 — 增加本地 Assistant 入口](issues/03-add-local-assistant-entry.md)
- [04 — 执行 user-goal authorization](issues/04-enforce-user-goal-authorization.md)
- [05 — 验证 cancellation 与 result 语义](issues/05-verify-cancellation-and-result-semantics.md)
- [06 — 注册一个 Native App capability](issues/06-register-native-app-capability.md)
- [07 — 注册一个 Runtime App capability](issues/07-register-runtime-app-capability.md)
- [08 — 单列 Agent Manager 与 XiaoZhi 接入](issues/08-connect-a-voice-provider.md)
- [09 — 接通已接受的系统能力](issues/09-connect-accepted-system-capabilities.md)

## Further Notes

架构见 [AI Native](../../docs/design/architecture/07-ai-native.md)，决策见 [ADR index](../../docs/adr/README.md)。

官方 0.8 examples 的源码范围、迁移价值与兼容限制见 [2026-10-04 examples 核查](records/2026-10-04-brookesia-examples-review.md)；该调查不表示已接受迁移或升级依赖。

原 A0–A5 顺序保留为 ticket group：A0 = 01、A1 = 02、A2 = 03–05、A3 = 06、A4 = 07、A5 = 08。A1 → A2 是最小 mainline；A3–A5 在各自依赖可用时分支推进。

## Comments

2026-10-04：用户要求 Agent Manager / XiaoZhi 单列，由 08 独立持有；Files、手机配网和开发诊断的产品计划由 [019](../019-system-shell-remediation/spec.md)继续访谈，不重复分配 HTTP/Store/Wi-Fi 基础服务。

2026-10-18：用户要求先确定全局 Agent 与系统功能接口的实现边界。职责与最小交接提案见[调用契约](../../docs/development/ai-capability-contract.md#首轮实现分工边界提案)：03/08 承担全局 Assistant，04/05 承担系统功能执行，首轮以亮度真实联调汇合。两条线可分别通过替身或可信测试入口验证；当前整票 blocker 尚未细化，分工提案不表示已经开放 AI 写入或启动 firmware 实施。

### 2026-11-02 用户暂缓决定

记录：[用户决定](records/2026-11-02-user-defer-decision.md)。

### 2026-11-09 用户恢复决定

用户明确恢复 009 AI Native。恢复从当前未完成 tickets 重新分诊，不重做已完成的 01/02；`needs-triage` 与 `needs-info` 票仍需先满足各自准入，不因恢复决定自动派工。范围与边界见[恢复决定](records/2026-11-09-user-resume-decision.md)。

### 2026-11-09 Native capability 后置决定

用户确认本轮只推进 03–05；06 Native App capability 与 07 Runtime App capability 暂停，后续可恢复但不取消。Settings Native App 不在本轮注册 Assistant capability。详见[Native capability 暂缓决定](records/2026-11-09-native-capability-defer-decision.md)。

### 2026-11-09 亮度契约决定

本轮 Assistant 只提供查询亮度和设置绝对亮度两个操作；整数百分比、Owner 范围、失败不读缓存、设置后读回和 `Uncertain` 规则见[亮度契约决定](records/2026-11-09-brightness-contract-decisions.md)。

2026-11-09：[恢复前沿收件](records/2026-11-09-resume-frontier.md)记录本轮用户恢复授权、固定develop状态及只读核对范围，不重做01/02，不跳过07/08needs-info。

[assigned分诊栅栏](records/2026-11-09-assigned-triage-fence.md)保留活动03–06needs-triage；旧develop ready不作为越过分诊的许可。

[当前入口源码分诊](records/2026-11-09-current-entry-source-audit.md)核对已有实现和剩余门槛，不改变活动票授权或勾选。

### 2026-11-09 当前回合范围更新

按 [009/03–05 范围更新](records/2026-11-09-scope-03-05-only.md)，本轮只推进 03→04→05；06/07 暂停且不新建派工或分诊。下一实际动作是 03 的离线 trusted-entry contract/BOOT source triage；本轮不操作设备、不选择 voice Provider、不开放 remote write。

### 2026-11-09 03–05 brightness contract

The [Assistant brightness contract](records/2026-11-09-brightness-contract.md) is the mandatory implementation and review boundary for 03–05. Display Service remains the sole Owner; 06/07 remain paused.

The [009/03 offline triage](records/2026-11-09-03-offline-triage.md) identifies the current semantic seam evidence and the contract gaps that must be resolved before implementation; it does not authorize code changes or device work.

The [trusted entry and BOOT source triage](records/2026-11-09-03-trusted-entry-boot-source-triage.md) narrows the remaining 03 source evidence: the current brightness seam is not yet the integer/requested-effective-observed contract, and product BOOT mapping remains unverified.

The [unified Owner semantics decision](records/2026-11-10-unified-owner-semantics-decision.md) is now the governing 03–05 implementation boundary: Display Service is the sole brightness Owner; System supplies admission and one-time request association; supersession and `requested/effective/observed` result semantics are required. It does not authorize Native/Runtime capability, Provider, device, or remote-write work.
