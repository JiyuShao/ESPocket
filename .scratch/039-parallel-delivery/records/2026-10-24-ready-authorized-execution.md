# 2026-10-24 `ready-for-agent` 授权语义变更

## 用户决定

用户明确确认：`ready-for-agent` 状态就是用户已授权执行，不需要 Tech Lead 为每一张 ready 票重复生成票号或交接提示。

## 新的执行契约

- 本项目内，`ready-for-agent` 自动进入调度 frontier。
- `Blocked by`、依赖状态、资源预算、暂停状态、写入冲突、唯一 Owner、设备、人工和远端保护仍是独立门槛。
- `ready-for-human`、`needs-info`、`needs-triage` 与 `wontfix` 不进入编码 Agent 派工；它们仍由原票责任人处理。
- 包含 ready 票的新 Effort 由 `control sync` 自动登记到同一协调者，无需额外授权或逐票交接。
- 结构化交接 JSON 继续用于跨会话收件、去重和特殊非 ready 交接，不再作为 ready 票的逐票许可名单。

## 实现变更

`scripts/agents/control.py` 的 `control.plan` 现在从本项目中收集所有 `ready-for-agent` 票，并与显式交接票合并排序；`authorized_ticket` 允许已纳入 Effort 的 ready 票领取。测试新增 ready 兄弟票准入和派工 frontier 覆盖，并调整过期交接测试以保留 ready 状态的授权语义。

## 保留边界

本变更采用的是本项目 ready 票的执行授权，授权原票范围内的实施和既定 PR／分支流程；远端保护、设备、验收与发布门槛继续满足。主 checkout 既有未提交内容保留。现有历史记录中“ready 不等于授权”的文字是当时的旧契约，当前规则以本记录、`docs/agents/team.md`、`docs/agents/control.md` 和 `scripts/agents/control.py` 为准。

## 验证与接续

- Agent suite：`python3 -B -m unittest discover -s scripts/agents/tests`，138 项，123 通过、15 跳过，整体 OK。保留首轮因旧夹具许可名单假设导致的失败，修正夹具后完整回归通过。
- Markdown：`python3 scripts/docs/check.py --markdown`，567 文件通过；`git diff --check` 与角色 TOML 解析通过。
- 新测试覆盖无 JSON 的 ready 票、新 Effort 自动登记、ready 兄弟票、空队列、依赖／暂停、等待顺序持久化，以及 ready 交付在转人工待验后的接续与释放门槛。
- 原生 `automation_update` 已返回 `espocket-loop / update / ACTIVE`。保存提示词已按新语义更新；只读回查确认仍为同一 Orchestrator、每十分钟，并移除旧 ready 授权否定句。配置更新不代替后续真实派工证据。
- 运行时改动位于主 checkout；后续固定交付、复验与集成由唯一 Orchestrator 接续，不整体提交既有脏工作。
