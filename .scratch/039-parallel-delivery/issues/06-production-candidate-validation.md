# 06 — Production 候选组合验证

**Status:** resolved
**Blocked by:** None.

## Scope

持有本机制首轮真实业务组合的完整 production 构建验收。02 持有交接、复验、冻结与构建编排代码；本票持有实际完整构建条件，05 持有真实业务并行、设备独占及物理恢复条件。验收责任拆分不降低原门槛。

## Acceptance Criteria

- [x] 原业务票、固定交付、独立复验和精确组合均可追溯，组合 Host 检查实际通过。
- [x] 冻结配置、测试／profile、数据、迁移与回退条件，使用不存在的全新 workspace 运行 production 完整构建。
- [x] 核验 Build Candidate 的输入 fingerprint、manifest、产物 hash 与分区预算，失败保留独立 attempt。
- [x] 将候选引用交给 [05 统一验收试运行](05-unified-acceptance-pilot.md)，不将构建结果写成部署或物理通过。

## Resolution

首轮真实业务组合与 production 候选已固定：integration `27483b24767828234e7ebec9768dbbcdbce63763`，candidate `build-e5a7b5ab0b914dbba43d40b9d4564058`，batch `batch-79bcbe84de754070b2f862fe5feeca9b`。候选 manifest、输入 fingerprint、profile、资源预算与构建日志已保存，四条 production 构建验收条件满足；候选已交给 05，部署和物理责任仍由 05 持有。

## Comments

- 2026-10-19：用户授权实施 Agent。将原 02 的“实际 production 完整构建验证”移到本票，原条件保持；02 持有工具实现，05 继续持有物理验收，避免离线代码完成阻塞其他工具实施或被误写成硬件通过。

- [2026-10-24 production candidate configuration blocker](../records/2026-10-24-production-candidate-config-blocker.md)
- [2026-11-01 hello diagnostic and recovery result](../records/2026-11-01-device-hello-diagnostic.md)

- [2026-11-01 fresh baseline and managed candidate validation](../records/2026-11-01-fresh-baseline-managed-validation.md)：后继候选 batch `batch-a017deab6823460e8864d52ffa7a1be0` / build `build-a0f1b27c7a45467482d731aecef2d485` 的设备阶段由 05 持有；不将 preflight 或构建通过提升为物理通过。收费云 CI 为用户禁用，`ci_passed=false`。
