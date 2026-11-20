# 执行与集成协议

本文件描述当前手动流程中的最小执行约定。旧的永久 Goal、claim、owner、generation、lease、control plan 和后台唤醒属于停用的兼容实现，不是普通任务的准入条件。

## 执行

开发 Agent 从一个 `ready-for-agent` Issue 开始，读取 Issue、GLOSSARY、相关 ADR 和当前 `develop`。串行任务使用临时开发分支。需要并行时才创建独立 worktree。交付必须包含完整 commit、变更文件、运行命令、结果、未验证项和限制。

## 分支与集成位置

`develop` 是唯一集成基线。开发 Agent 不直接改写 `develop`。PR 以固定 head 提交，集成前检查 base/head、文本合并状态、变更范围和本地验证结果。用户完成最终合并。

产品发布单独执行。按 [ADR-0026](../adr/0026-development-integration-and-verified-release-promotion.md) 从固定的 `develop` 提交制作 `release/<batch>`，完成适用验收后由用户合并晋升 `main` 的 PR。证据随候选和验收条件保存。

## Review

普通代码通过 PR review。固件、架构、候选构建和设备任务需要独立复核。Review 记录具体发现、测试命令、证据和遗留风险。Review 通过不等于设备验收完成。

## 交接批次和设备

设备任务按需启动 Device Operator。执行前核对设备 ID、端口、镜像 identity、profile、适用的备份与恢复条件和单串口占用。设备命令必须走受管入口，保存原始报告，并在结束后完成清理或明确保留恢复状态。

## 停止和恢复

停止通过当前回合和 PR/Issue 记录。恢复时重新读取 Issue、当前分支、未完成交付和设备占用。历史运行数据库、records、heartbeat 和 Stop hook 不构成恢复授权。
