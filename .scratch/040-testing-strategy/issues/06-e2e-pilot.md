# 06 — 分层端到端试运行

**Status:** needs-triage
**Blocked by:** [02 统一 profile 与报告编排](02-test-orchestrator.md)、[03 官方 C++/真机工具接入](03-official-tooling-integration.md)、[04 Product Candidate 与 Test Image](04-product-and-test-images.md)、[05 风险门禁与不可变证据](05-risk-gates-and-evidence.md)

## Scope

选择一条跨 System、Shell、App 和 Test Adapter 的链路，演练 Host、协议、候选构建、真机合成和物理待办的完整证据流。业务验收条件仍由原业务 ticket 持有。

## Acceptance Criteria

- [ ] 同一能力从 Host 到物理验收的证据类型和限制可追溯。
- [ ] 无设备时前四层可完成，后两层明确为 NOT_RUN/BLOCKED，不伪造 PASS。
- [ ] Product Candidate 与 Test Image 各自完成适用路径，报告不混淆。
- [ ] 真机 attempt 使用固定候选、设备 identity、数据条件和 cleanup，失败保留原始证据。
- [ ] 试运行结果回填需求矩阵，并记录耗时、设备占用、返工和未解决问题。

## Resolution

尚未实施。

### 2026-11-02 用户暂缓决定

用户明确暂缓该测试平台范围。移出当前派工，未来重新启用时再做 triage。
