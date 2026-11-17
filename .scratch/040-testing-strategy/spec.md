# 分层测试体系与证据规范

Sequence: 040

Status: active
Blocked by: None.

## Problem Statement

当前测试能力分散在 Host 聚合、设备 USB 协议、真机 suite、构建脚本和历史 records 中，缺少统一的层级、证据、风险门禁和官方工具迁移规则。没有统一策略时，Host 通过容易被误认为硬件通过，失败 attempt 可能被重跑覆盖，设备不在时也无法判断哪些工作可以继续。

## Solution

建立覆盖全项目的六层测试模型和不可变证据链。采用官方工具作为执行基础设施，保留 ESPocket 的 Owner 语义、Test Adapter 和业务断言；维护 Product Candidate 与 Test Image；PR 默认运行 Host，发布按风险补齐真机和物理证据。

## User Stories

1. 开发者能用统一 profile 选择 Host、构建、设备或发布范围，并得到可追溯报告。
2. 评审者能区分软件、真机合成和物理硬件结论，不把模拟结果当成设备通过。
3. 发布者能用固定候选、配置、数据和设备身份重现一次验收。

## Implementation Decisions

- 采用静态、组件、Host 链路、协议模拟、真机合成和物理验收六层。
- 官方工具负责执行基础设施，ESPocket 保留产品语义和证据判断。
- 测试代码按 Owner 就近放置，跨 Owner 流程放在 Host/device e2e 目录。
- 测试用例固定包含前置状态、操作、可观察结果、清理和证据限制。
- Product Candidate 与 Test Image 分离；失败 attempt 不被重试覆盖。
- 按变更路径自动选测，并允许风险提升；L3/L4 发布前必须补齐硬件证据。

## 无设备阶段的实施顺序

沿用已接受的六层方案，优先交付可支撑持续并行开发的测试能力：

1. 01 先核对真实入口、覆盖和缺口，形成需求到测试与证据矩阵。
2. 02 编排、04 镜像身份、05 风险门禁先对齐输入／报告接口，再按独立写入范围并行实施；共享 schema 由唯一 Owner 整合。
3. 03 按既有依赖在 02 后接入官方工具。Host 接入与设备 fixture 可离线准备，实际烧录／复位／串口／清理能力保留待设备验证，不提前关闭整票。
4. 06 汇合既有依赖，先完成前四层与候选构建的证据流；真机合成输入与物理验收分别保留 NOT_RUN/BLOCKED。

业务开发可继续使用已有测试能力，无须等待六层全部实施完成；每条交付明确当前保障与缺证据。分支迁移、任务优先级和自动补位由 [039/07](../039-parallel-delivery/issues/07-development-release-promotion.md)与 [039/08](../039-parallel-delivery/issues/08-continuous-loop-scheduling.md)持有，本 Effort 不另建任务调度器。

上述顺序已由用户确认，本次仅记录计划；各票未完成的验收条件与现有依赖保持有效，不代表已经执行或纳入当前 heartbeat。来源见[侧聊决策记录](../039-parallel-delivery/records/2026-10-20-development-release-loop-decisions.md)。

## Testing Decisions

- Host profile 不连接设备、不刷写、不清除 NVS、不调用真实云端。
- 每个 attempt 记录输入 fingerprint、镜像 identity、命令、原始日志、结果和限制。
- 性能、资源、静音、触摸、IMU、I²C 和功耗门槛不能因 flaky 降低。

## Out of Scope

本 Effort 不直接修复 Assistant getter 超时、Store 恢复错误或 Mario 性能；这些属于后续业务 ticket。本 Effort 也不把 QEMU 当作本设备硬件模拟器。

## Tickets

- [01 — 发布测试策略与需求矩阵](issues/01-testing-strategy-and-matrix.md)
- [02 — 统一 profile 与报告编排](issues/02-test-orchestrator.md)
- [03 — 官方 C++/真机工具接入](issues/03-official-tooling-integration.md)
- [04 — Product Candidate 与 Test Image](issues/04-product-and-test-images.md)
- [05 — 风险门禁与不可变证据](issues/05-risk-gates-and-evidence.md)
- [06 — 端到端试运行](issues/06-e2e-pilot.md)

- [09 — 设备备份受管入口与证据链离线修复](issues/09-offline-device-backup-repair.md)

- [10 — PR 可合并性接入工作流门禁](issues/10-pr-mergeability-gate.md)
- [11 — Review 终态证据与来源闭包](issues/11-review-terminal-evidence-and-provenance.md)

## Further Notes

- [测试体系](../../docs/development/testing-strategy.md)
- [ADR-0025](../../docs/adr/0025-layered-testing-and-evidence.md)
- [交互自动化测试协议](../../docs/development/interaction-test-protocol.md)
- [Firmware README](../../firmware/README.md)
- [012 测试自动化契约](../012-test-automation-contract/spec.md)

### 2026-11-02 用户暂缓决定

记录：[用户决定](records/2026-11-02-user-defer-decision.md)。


## Workflow-02 独立机制后继

用户明确授权新增[07 — 042移植归属](issues/07-observation-port-attribution.md)及[08 — assigned输入/原子准入](issues/08-assigned-worktree-admission.md)，实际实施协议读取固定develop+assigned worktree；[收件记录](records/2026-11-09-workflow-02-receipt.md)。当前不创建第二调度器，设备/CI/人工merge边界保持。

[永久Goal与heartbeat恢复收件](records/2026-11-09-workflow-goal-heartbeat-receipt.md)分别记录配置、运行时与未来唤醒，不将blocked原生Goal改报active。

[当前组合 Host 失败与环境恢复](records/2026-11-09-current-combination-host-failure.md)保留失败回执与明确后继门禁。

[固定准入实际加载](records/2026-11-09-assigned-admission-runtime-receipt.md)记录正式SOURCE接受、真实原子claim与集成，以及当前完整检查的在途边界。


2026-11-10：新增09承接独立预审失败后的设备备份机制离线候选、真实CLI与证据链修复；允许候选实现和独立审查，不授予实际设备GO，不变更现有UNKNOWN租约。使用现代固定规则基线和旧实现逐文件来源，不整体合入旧provenance分支，不混入PR24。


[P0–P3执行授权](records/2026-11-10-p0-p3-execution-authorization.md)与[原协调者收件](records/2026-11-10-p0-p3-execution-receipt.md)持有当前持续推进决定；10是独立门禁票，不重开暂缓01–06，不变更04009的NO_DEVICE_GO边界。

仓库修复、历史来源与仍缺失证据见[2026-11-17 修复记录](records/2026-11-17-repository-repair.md)。
