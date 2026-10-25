# 01 — 发布测试策略与需求矩阵

**Status:** resolved
**Blocked by:** None.

## Scope

把六层模型、风险等级、证据类型和当前项目能力整理成一张 requirement → test → evidence 矩阵，标出已实现、待迁移、设备阻塞和不适用项。

## Acceptance Criteria

- [x] 每个核心能力都有 Owner、测试层级、命令、门槛、证据类型和限制。
- [x] 矩阵区分当前入口与目标入口，不把 pytest-embedded、Unity 或 QEMU 写成已接入能力。
- [x] L0–L4 风险规则可由路径和人工提升解释。
- [x] 现有 `scripts/check.py`、`run_device_tests.py`、CI 和 Test Adapter 都有映射。
- [x] 运行文档检查并链接到 `docs/development/testing-strategy.md` 与 ADR-0025。

## Resolution

2026-10-22 已在 `feature/040-01-testing-matrix` 固定离线矩阵交付 `a2b1a0843e27d9f157cf45c48c9466c3a1d62d5f`，worktree `/private/tmp/espocket-040-01-testing-matrix`。矩阵覆盖 20 项能力的 Owner、当前/目标入口、L0–L4 风险、命令、门槛、证据与限制，并明确 Unity、pytest、pytest-embedded、QEMU 尚未作为统一入口接入；物理行保持 `NOT_RUN/BLOCKED`。

实际检查：Agent workflow 64 项通过；完整 `scripts/check.py` 受基线缺失的锁定源码、Boost/LVGL/managed components 依赖影响失败；Markdown 检查同样暴露既有 managed components 链接缺失。未操作设备、origin、main 或 PR。原生 worker `01a1623a-9580-78e0-ab29-5f255680e81e` 的 read_thread 证据证明其 command cwd 曾实际落在该 worktree，并生成上述固定交付；该 worker 已结束，未伪造 active 绑定。

当前控制账本保留 claim `claim-22cdfa25b28b4b3da8953aff1be3bffe` 的 delivered 事实，但历史回合未登记 integration delivery；v2 `control.plan --finish` 因此返回 `3/reconcile_missing_delivery`，不得重派该票。待补齐正式 delivery/review 链后再更新为可关闭状态。

2026-10-22 07:15 UTC 对账尝试：使用既有 claim/token 登记固定提交时，`integration deliver` 明确拒绝 inactive/fenced claim；当前 CLI 没有已释放 claim 的 reconciliation 入口。独立复验尝试生成 `check-abbcadea9e5645eebce0d73fb9dbe2cd`，但快照 worktree 创建因 Git `Operation not permitted` 失败，未产生检查结果。保持 `reconcile_missing_delivery` 阻塞，不重派开发 claim。

2026-10-22 07:38 UTC 独立复验已通过受控权限在固定 worktree 重试，生成不可变 attempt `check-1b621d1b191547e98b41bdeca15ed47b`，提交树与 delivery 一致（`2c8a04aacb118209f4f14d9566f12649300bcc13`）。`python3 scripts/docs/check.py --markdown` 仍以 exit 1 暴露基线 `managed_components` 链接缺失；`python3 scripts/check.py` 在 120 秒内超时，未取得通过证据。因复验未通过，`integration accept` 按协议拒绝，未创建 review；当前状态保持阻塞，不能进入集成或关闭票。下一步是补齐基线依赖/检查环境后重新生成独立复验，或由 Tech Lead 明确调整验收条件；不重派开发 claim、不操作设备、origin、main 或 PR。

2026-10-22 09:32 UTC 自动修复复验：在新独立快照中先用 IDF 6.0.1 Python 环境物化 `managed_components` 与 `components/gen_bmgr_codes`，并对锁中已存在组件逐项校验 hash；该步骤通过，随后 `scripts/docs/check.py --markdown` 通过（533 files）。直接运行 host suite 通过 255 tests、2 skips；但将统一 `scripts/check.py` 作为完整串行入口运行时，在 host suite 后段 10 分钟达到检查超时（`check-b2fb6d3920ba49379266dc098ce0c6ed`，exit -15），日志停在 host 测试中，未取得统一入口通过证据。前一轮合并运行曾出现 `[Errno 1] Operation not permitted`（`check-99110167f2034a7d8803a199626041a8`）。因此锁定依赖与 Markdown 阻塞已修复，但 040/01 的统一 `scripts/check.py` 门槛仍未满足；不宣称票完成，不操作设备、origin、main 或 PR。下一步需在稳定的统一检查环境中定位 host suite 的串行超时／权限异常，并产生新完整通过 attempt。

2026-10-22 10:30 UTC 自动修复复验：在快照中先物化锁定组件、链接主 checkout 已存在的只读 `firmware/build`、`sdkconfig` 与 `sdkconfig.old`，逐项校验 lock hash；执行 `scripts/check.py` 完整通过（Agent workflow 94 tests/15 skips、全部组件/native/runtime、host 255 tests/2 skips），总耗时约 659 秒；随后清理生成输入，快照保持 clean。不可变 attempt：`check-9fec0b2b397f4a4f8a885f1b815da8d4`，status passed。受控权限下尝试把同一命令组附着到既有 delivery 时，自动审批/快照收尾出现权限错误，未生成新的 delivery review；该 attempt 本身的命令结果与日志完整保留，不能伪造为已完成 review。当前统一检查技术门槛已有通过证据，独立 review/本地集成与 039/07 PR 仍未完成。

2026-10-22 11:54 UTC：delivery 关联的独立必需检查 `check-43aa07c328174f42a2fd42ef1ffd1e49` 实际通过，绑定 `a2b1a0843e27d9f157cf45c48c9466c3a1d62d5f` / tree `2c8a04aacb118209f4f14d9566f12649300bcc13`；原声明 Markdown 与统一 scripts/check.py 均完整执行，随后清理成功。原始日志为 Agent 64 tests、Host 255 tests（含 2 skips）；更正此前文字 94 的误记。共享 build/sdkconfig 符号链接未强制只读的限制保留；不提升为设备证据。恢复 ready-for-agent 仅供独立审查与后续集成，不关闭票。


2026-10-22 13:32 UTC 验收完成：固定源交付 `a2b1a0843e27d9f157cf45c48c9466c3a1d62d5f` 经 delivery `delivery-f8a5238ed0e244d088e73c947de1ab4c`、独立 check `check-43aa07c328174f42a2fd42ef1ffd1e49`、独立报告 `9a7c7e84c43a7491d468b28da161ec416a7633fb` 与 accepted review `review-ea428bf2f52649e69855903a8d70beca` 完成复验及20行矩阵审查。实际 integration `integration-89dd90b46da64a09acaef84e4ecbf5bd` 后，最终累计组合 `e162d53e0a3247187be5d5193411ddd8e75a1cee` 的独立 attempt `check-43db2e34ee154dd0ba4d25ef498b0419` 完整通过：Markdown563、Agent117、Host255（2 skips），组件/native/runtime与清理通过。

本票要求的矩阵、当前/目标能力区分、风险规则、入口映射及文档检查均有证据，故关闭本票；040其他票没有由此获实施授权。共享生成输入可变、无设备结果、无本修复PR等限制保持；`--profile` 当前有默认值的非阻塞措辞差异已由独立报告明确。此前文中“只读”链接未强制只读，更正为共享可变链接；所有失败attempt保留。完整过程与最终版本见[039日期证据](../../039-parallel-delivery/records/2026-10-22-progress-repair-continuation.md)。
