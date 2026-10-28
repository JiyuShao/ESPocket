# 06 — Production 候选组合验证

**Status:** needs-info
**Blocked by:** [02 隔离交接](02-isolated-integration.md)；需要为首轮试运行选定真实业务交付、配置、profile 和数据前置条件。

## Scope

持有本机制首轮真实业务组合的完整 production 构建验收。02 持有交接、复验、冻结与构建编排代码；本票持有实际完整构建条件，05 持有真实业务并行、设备独占及物理恢复条件。验收责任拆分不降低原门槛。

## Acceptance Criteria

- [ ] 原业务票、固定交付、独立复验和精确组合均可追溯，组合 Host 检查实际通过。
- [ ] 冻结配置、测试／profile、数据、迁移与回退条件，使用不存在的全新 workspace 运行 production 完整构建。
- [ ] 核验 Build Candidate 的输入 fingerprint、manifest、产物 hash 与分区预算，失败保留独立 attempt。
- [ ] 将候选引用交给 [05 统一验收试运行](05-unified-acceptance-pilot.md)，不将构建结果写成部署或物理通过。

## Resolution

需要选定真实业务和候选输入；尚未执行 production 完整构建。离线替身只验证编排失败路径。

## Comments

- 2026-10-19：用户授权实施 Agent。将原 02 的“实际 production 完整构建验证”移到本票，原条件保持；02 持有工具实现，05 继续持有物理验收，避免离线代码完成阻塞其他工具实施或被误写成硬件通过。

- [2026-10-24 production candidate configuration blocker](../records/2026-10-24-production-candidate-config-blocker.md)
