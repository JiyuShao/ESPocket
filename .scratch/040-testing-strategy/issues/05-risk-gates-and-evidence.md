# 05 — 风险门禁与不可变证据

**Status:** needs-triage
**Blocked by:** [01 发布测试策略与需求矩阵](01-testing-strategy-and-matrix.md)

## Scope

实现 L0–L4 风险选择、不可变 attempt manifest、失败/阻塞/flaky 状态和发布门禁。每个结果记录可证明范围与限制。

## Acceptance Criteria

- [ ] 路径规则自动选择最低测试层，作者可声明风险提升但不能降低自动门禁。
- [ ] attempt 记录 commit、补丁、配置、资源、镜像、设备、工具、步骤、日志和限制。
- [ ] PASS、FAIL、NOT_RUN、BLOCKED、NOT_APPLICABLE、STALE 语义固定。
- [ ] 验收不自动重试；flaky 必须隔离、记录根因和责任人，不能计入发布绿色结果。
- [ ] 物理门槛、性能门槛和资源门槛不能被 Host 或合成输入结果替代。

## Resolution

尚未实施。

### 2026-11-02 用户暂缓决定

用户明确暂缓该测试平台范围。移出当前派工，未来重新启用时再做 triage。
