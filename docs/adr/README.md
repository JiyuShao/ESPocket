# ADR 记录

ADR 记录替代方案代价显著、需要长期保持可追溯的 ESPocket 决策。实现细节和短期实验不进入 ADR；已被后续决策取代的记录保留原文，并在状态列标明替代关系。

| ADR | 状态 | 摘要 |
| --- | --- | --- |
| [0025](0025-layered-testing-and-evidence.md) | accepted | 采用六层测试模型、官方工具执行基础设施与 ESPocket 业务证据层，Product Candidate 和 Test Image 分离。 |
| [0026](0026-development-integration-and-verified-release-promotion.md) | accepted | 开发集成与已验发布批次晋升分离，固定 release 独立验收。 |
| [0027](0027-formal-vertical-slice-release-gates.md) | accepted | 闭环功能切片以形式化字段准入冻结候选，开发线与发布线并行。 |
| [0028](0028-execution-status-separate-from-matt.md) | superseded by 0029 | 历史执行状态方案；实现已删除。 |
| [0029](0029-delivery-stage-and-execution-observation.md) | accepted | 历史交付阶段方案；实现已删除。 |
| [0031](0031-shared-develop-checkout-and-child-worktrees.md) | accepted | Tech Lead 与 Orchestrator 共用 `develop` 集成 checkout；只有子任务使用独立 worktree。 |
| [0033](0033-read-only-github-issue-migration.md) | superseded by 0034 | 已完成只读迁移观察与历史归档，切换由 ADR-0034 记录。 |
| [0034](0034-github-issues-authoritative-local-tracker-retired.md) | accepted | GitHub Issue 成为唯一任务权威，退役本地 tracker 与调度引擎。 |
