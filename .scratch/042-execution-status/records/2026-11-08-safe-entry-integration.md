# Execution Status 安全入口实际加载

2026-11-08 按[用户变更决定](2026-11-08-append-only-first-decision.md)，先接入只追加机制，再接入安全run／overview。执行权沿唯一owner codex-01a153ef／generation2，不新增scheduler或资源锁。

## 固定接入

- source：0a271e9302ea1aef35cac541b772a0d214e97471；delivery-43b9f0d10e054bf5b65f1ca236dd7241。
- author claim-b4edcc9ba1a94d7d891410b23e29a403／原生UUID01a1baae-ec97-7953-ace6-3ee7784acd05；review claim-bec38beb77c84081aadb609ce4c9ce90／不同UUID01a1bacd-a52c-7fb3-b253-ce1a061fa1a5。
- 独立APPROVE SHA256 2c63d856d39f43bacd50371ab516953fccd20345644c9149a3b9253057873677；正式SOURCE check-5b9b0a9b03ea4a1898bda18f9857f7e5 passed。
- integration-178d3ae957d542b9892871416f6583f2，实际worktree `/Users/jiyu/.codex/worktrees/provenance-integration-20261108/ESPocket`，完整commit `f0fcfc26a4c94b49f647953d646cd0e26a391c8e`。

## 实际验证与边界

当前组合重新执行12entrypoint＋20primitive＋15runner＋7device＋4observation，58项全通过／零skip。run和overview帮助入口均通过。两个数据损坏回归由旧source raw0误报修复为新source明确JSON error／raw2，原行／events／不可变文件／ticket保持；原30项测试无删改，state.py逐字节未变。旧失败[另行保留](2026-11-08-index-alias-review-failure.md)。

实际安全入口读取同一primary journal，overview退出0；读取前后所有对象行相同，最初保留的device与operation对象hash仍相同。输出旧execution `042-safe-entry-host-20261108`=stale、新execution `042-safe-entry-shared-fix-20261108`=succeeded，owner/generation均codex-01a153ef／2。后者只消费正式Host check的不可变证据，不表示产品验收、固件、设备或恢复通过。旧记录不回填，不迁移旧draft状态。

本固定run只提供execution-status／overview显式路由；原主checkout绝对路径后端继续负责既有协调、集成与设备，不被替换或动态导入。主目录旧完整发布阶段／execution-lock草稿未作为本次机制接入。

当前组合原始Markdown检查仍退出1：基线缺失039 Spec。主checkout权威文档检查与实际组合全gate分开；没有复制145份历史文档、弱化checker、发布candidate或宣称PR就绪。云CI保持user_disabled／ci_passed=false。无设备动作、刷机、Device Lab恢复、serial并发或UNKNOWN释放。

本地原始证据：`/private/tmp/espocket-042-final-integration-checks-20261108/report.json`、`/private/tmp/espocket-042-final-runtime-load-proof-20261108.json` 与既有runtime不可变records。证据含完整argv、原始exitcode、日志hash、worktree／commit和只读对比结果。
