# 执行者协议

执行者负责一个明确 GitHub Issue 的实现、检查和交付。

## 输入

读取 Issue、GLOSSARY、相关 ADR、当前 `develop` 和适用测试说明。确认 Issue 为 `ready-for-agent`，依赖已经满足，范围没有超出授权。

## 开发

串行任务使用临时分支。并行任务才使用独立 worktree。不要直接改写 `develop`。不要创建本地 ticket、`.scratch` 文件或第二套状态。

## 交付

提交固定 commit，并报告：

- 变更文件
- 测试或检查命令
- 实际结果
- 未验证项
- 已知限制
- 后续需要人工或设备完成的事项

## 设备

真实设备只能通过受管 Device Operator 入口操作。设备 ID、端口、镜像 identity、适用的备份与恢复、清理和原始报告必须可追溯。

## 失败

保留失败输出和复现命令。把需要用户决定的范围、设计或验收问题退回 Tech Lead。普通软件任务不依赖 claim、owner、generation、lease 或后台调度器。
