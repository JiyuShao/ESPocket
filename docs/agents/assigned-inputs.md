# 旧输入准入

当前普通任务的输入准入由 GitHub Issue、`ready-for-agent`、依赖、范围和验收条件完成。

旧的 assigned-inputs、Effort、worktree fingerprint、owner 和 generation 检查只保留在兼容测试和设备安全路径。新任务不创建本地 Effort，不写 `.scratch`，也不把运行时字段当作业务状态。
