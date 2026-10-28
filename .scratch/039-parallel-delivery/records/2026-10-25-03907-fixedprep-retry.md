# 2026-10-25 — 039/07 fixed dependency preparation retry

原票：`.scratch/039-parallel-delivery/issues/07-development-release-promotion.md`。
针对前次 `check-02ea2984b215409e97e755939bbfe19d` 的准备失败，使用窄 Git 元数据恢复后创建新的不可变检查 `check-ba9403a4e31141dbbd1bfe7b910c27e0`，保持 delivery `delivery-d9e894bd129b4dc6b7e802b68b5c7f3f`、commit `27b3e473edb6bf1ff4b9ecdb0e627200d9fd1ddf` 与 worktree `/private/tmp/espocket-ci-icon-resource/ESPocket` 不变。

实际结果：

- 固定准备脚本成功物化其锁定清单，命令返回 0。
- `python3 -m unittest discover -s firmware/test/host` 返回 1：`Ran 250 tests`，`33 errors, 1 failure`。剩余错误集中于 manifest 未覆盖的 managed components，另有 NES 配置断言因对应组件缺失而失败；详见 `.agent-runtime/artifacts/check-ba9403a4e31141dbbd1bfe7b910c27e0/command-3.log`。
- `python3 scripts/docs/check.py --markdown` 返回 1，报告既有记录引用的缺失 managed/generated 目录；详见 `command-4.log`。
- `py_compile` 与 `git diff --check 707e033..27b3e47` 返回 0；清理命令完成，检查 operation `operation-4b5a055ee892448db348b33fe7ae0b42` 已释放。

这次证据证明了准备入口的修复有效，并将阻塞前移到不完整的锁定依赖集合和历史文档引用；不宣称 039/07 通过、构建完成、设备验收或 PR 交付。下一步是补齐合法依赖输入或缩小经 Tech Lead 确认的检查范围，再创建新的独立 attempt；本记录保留旧失败 lineage。

后继集成也已执行：在从 delivery baseline `f9546491e2f932138e43126d3109a3c2f527b07f` 新建的 `/private/tmp/espocket-019-integrate-v3` 上，`integration-1d553b20522a4ec4bc06294af92ee352` 生成组合 commit `4dc0c99fcfecaf5af45b8d9b9327d5086bd15f5c`；旧 origin/main 目标因 ancestry 不合法已保留失败并改用正确基线。组合 `scripts/check.py` attempt `check-ba8986f16758432a99ef20d9ba15e355` 返回 1（232 tests，124 errors，1 failure），失败仍由未物化组件/历史 Markdown 引用覆盖，不能接受为完整组合通过。集成 claim 已在组合完成后释放。
