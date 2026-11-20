# Agent Team 项目配置

## 当前模式

ESPocket 使用手动 Matt + GitHub Issue + Pull Request 流程。

- GitHub Issue 是需求、依赖、验收条件和状态的唯一业务权威。
- Pull Request 保存代码交付、审查和合并事实。
- `develop` 是当前集成基线。
- 用户负责最终审核和合并 PR。
- 旧 Workflow Engine、事件派工入口和项目 Stop hook 已删除。项目由用户发起工作回合。
- `.scratch`、本地 ticket、records 和执行账本不再承载业务状态。

旧账本仅用于历史兼容和现有设备、候选工具。

## 日常流程

1. 用户在 GitHub Issue 中提出需求或修改范围。
2. Matt 补齐标题、依赖、验收条件和一个状态标签。
3. Tech Lead 读取 Issue，确认范围、优先级、授权和依赖。
4. `ready-for-agent` 的 Issue 进入执行。这个标签是授权信号，执行仍由当前回合明确触发。
5. Agent 在临时分支开发。并行任务才使用独立 worktree。
6. Agent 运行适用检查并提交固定 commit。
7. 创建 PR，进行 Review，必要时生成构建候选和设备验收证据。
8. 用户审核并将 PR 合入 `develop`。完成 Issue 的其余验收条件后，将 Issue 更新为 `resolved`。

## 状态标签

标签定义见 [Issue tracker 指南](issue-tracker.md) 和 [triage labels](triage-labels.md)。状态标签只表达 Matt 业务状态。设备占用、运行进程和临时执行信息属于执行事实。

## 角色

Tech Lead 负责需求、分诊和用户决策。开发 Agent 负责代码和本地检查。PR reviewer 负责审查。Device Operator 只在需要真实设备时按需启动。现有会话可在用户发起时协助协调和审查。

## 设备边界

设备任务使用 [设备协议](device-lab.md) 和 [执行者协议](executor.md) 中的受管入口。设备 ID、端口、镜像 identity、适用的备份与恢复、清理和原始报告必须与任务关联。设备安全门禁属于物理操作要求，不能由 Issue 状态或 Host 测试代替。

## 相关文档

- [Tech Lead 协议](tech-lead.md)
- [执行者协议](executor.md)
- [Issue tracker](issue-tracker.md)
- [PR 检查](pr-checks.md)
- [领域文档](domain.md)
- [执行循环](execution-cycle.md)
- [工作区约定](workspace-lifecycle.md)
- [旧控制接口与保留边界](control.md)
