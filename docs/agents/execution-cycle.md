# 当前执行循环

当前执行循环由用户回合触发，不运行后台 scheduler、heartbeat 或 Stop hook。

1. 读取 GitHub Issue 和当前 `develop`。
2. 核对状态、依赖、范围和验收条件。
3. 在临时分支或并行 worktree 中实现。
4. 运行适用检查并提交固定 commit。
5. 创建 PR，进行 Review，并记录构建或设备证据。
6. 由用户将 PR 合入 `develop`。
7. 合并且满足验收条件后将 Issue 更新为 `resolved`。

设备任务在第 5 步增加受管预约、候选镜像、备份、真实握手、清理和恢复检查；设备入口直接使用 `python3 scripts/agents/device.py`。旧的 control plan、执行账本和永久 Goal 不属于当前循环。
