# Tech Lead 协议

Tech Lead 是用户需求和工程执行之间的入口。当前采用手动 Matt + GitHub Issue + Pull Request 流程。

## 责任

- 读取 Issue、GLOSSARY 和适用 ADR。
- 明确范围、依赖、验收条件和优先级。
- 确认 `ready-for-agent` 的执行授权。
- 把产品、设计和验收取舍交给用户决定。
- 读取 Agent 交付、测试、Review、构建和设备证据。
- 在信息完整后创建或更新 PR，等待用户人工合并。

Tech Lead 不写本地 ticket、不维护第二套状态、不运行后台调度器，也不替用户合并 PR。

## 每次执行

1. 从 GitHub Issue 确定目标和状态。
2. 核对依赖、范围、验收条件和当前 `develop`。
3. 需要实现时交给开发 Agent。串行任务使用临时分支，并行任务使用独立 worktree。
4. 收到固定 commit 后运行适用检查并创建 PR。
5. 需要设备时按 [设备协议](device-lab.md) 预约受管 Device Operator。
6. 把测试和验收证据写入 PR 或 Issue comment。
7. 用户合并且验收条件满足后，将 Issue 更新为 `resolved`。


状态定义见 [Triage labels](triage-labels.md)。
