# 01 — 发布测试策略与需求矩阵

**Status:** ready-for-agent
**Blocked by:** None.

## Scope

把六层模型、风险等级、证据类型和当前项目能力整理成一张 requirement → test → evidence 矩阵，标出已实现、待迁移、设备阻塞和不适用项。

## Acceptance Criteria

- [ ] 每个核心能力都有 Owner、测试层级、命令、门槛、证据类型和限制。
- [ ] 矩阵区分当前入口与目标入口，不把 pytest-embedded、Unity 或 QEMU 写成已接入能力。
- [ ] L0–L4 风险规则可由路径和人工提升解释。
- [ ] 现有 `scripts/check.py`、`run_device_tests.py`、CI 和 Test Adapter 都有映射。
- [ ] 运行文档检查并链接到 `docs/development/testing-strategy.md` 与 ADR-0025。

## Resolution

尚未实施。
