# 02 — 隔离交接与集成候选

**Status:** resolved
**Blocked by:** [01 任务契约](01-task-contract-and-ready-set.md)。

## Scope

依 [Spec](../spec.md)复用现有 host checks 和隔离构建，实现固定交付、单写入集成与不可变候选索引。

## Implementation Plan

1. 从任务包的精确基线准备独立 branch/worktree；按 Firmware README 物化锁定依赖，独立准备配置、可写依赖和生成目录。基线包含未提交内容时先形成完整可核验快照。
2. 固定交付格式：原票、来源版本、实际写入清单、检查命令／环境／结果、失败与未验、资源变化及迁移／恢复输入。主 Agent 核对实际 diff 是否超出领取范围。
3. 对固定交付安排复验；按主会话选择的顺序在一条集成写入线上整合。冲突涉及原实现语义时由 Owner 确认，组合版本重新运行 `python3 scripts/check.py` 及适用文档／图检查。
4. 冻结批次后调用既有 `scripts/firmware/build_patched_firmware.py`，每次使用不存在的新 workspace；保存候选身份、输入／产物 hash 和原验收票映射，继续保持部署回执与构建候选分离。

## Acceptance Criteria

- [x] 每项活动工作独立 branch/worktree、可写依赖与生成目录；交接绑定精确来源、结果、未验和迁移条件。
- [x] 精确组合重新运行统一检查；冲突解决由实现 Owner 确认，不继承分支绿灯。
- [x] 构建入口强制最终候选使用全新 workspace，核验输入／产物身份，部署结果另存回执；实际完整构建由 [06](06-production-candidate-validation.md)验收。
- [x] 批次映射原验收票、配置、测试／profile 和前置条件；输入漂移、旧缓存或缺项拒绝准入。
- [x] 完成适用 Host、文档和构建编排离线验证，保留失败；实际 production 完整构建由 [06](06-production-candidate-validation.md)持有。

## Resolution

已实现精确交付、独立快照复验、单写入集成、冻结与 production 构建编排。30 项集成离线测试通过；长 Git 合并以进程锁保护，不占用状态库长事务，进程崩溃时 Git 子进程继续持锁。完整真实构建继续由 06 持有。 结果与限制见 [实施记录](../records/2026-10-19-agent-execution-rollout.md)。

## Comments

- 2026-10-19：实施时拆分工具与真实候选验收责任，实际 production 构建条件移至 06 并由 05 依赖；完整构建门槛继续有效。
