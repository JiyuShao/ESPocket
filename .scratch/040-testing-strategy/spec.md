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

## Further Notes

- [测试体系](../../docs/development/testing-strategy.md)
- [ADR-0025](../../docs/adr/0025-layered-testing-and-evidence.md)
- [交互自动化测试协议](../../docs/development/interaction-test-protocol.md)
- [Firmware README](../../firmware/README.md)
- [012 测试自动化契约](../012-test-automation-contract/spec.md)
