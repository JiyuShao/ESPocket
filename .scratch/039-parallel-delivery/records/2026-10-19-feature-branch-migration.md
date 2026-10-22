# 分支前缀迁移至 feature

## 用户决定与工作范围

2026-10-19，用户要求将 `codex/` 分支前缀改为 `feature/`，并进一步要求现有分支一起改名、GitHub 不保留旧名称。本次沿 [01 任务契约](../issues/01-task-contract-and-ready-set.md)更新准入、回归用例和[主 Agent 协议](../../../docs/agents/coordinator.md)。

新任务使用 `feature/<effort>-<ticket>-<slug>`。组合交付在独立 worktree 的 `feature/integration-<batch>` 上执行，完成本批统一验收后才将固定版本合入 `main`。现有分支迁移只替换前缀，保留后缀与提交身份；历史记录保留当时名称。

后续用户授权自动合入本地 `main`，上述合入时点由[首批 loop 的后续决定](2026-10-19-first-batch-loop.md#自动合入本地-main)更新；本记录保留迁移时的规则和版本事实。

## 本地迁移

迁移前共享调度库没有活动 claim、operation、构建或设备占用。以下五条分支已改名；所有六个 worktree 的 HEAD、未提交状态和分支关联已逐项核对。

| 原分支 | 当前分支 | 保留的完整 commit |
|---|---|---|
| `codex/039-agent-integration` | `feature/039-agent-integration` | `1de90f4de0d6b73d244acfb5a25b244e110a7dac` |
| `codex/039-device-ownership` | `feature/039-device-ownership` | `03298740a9d4b336c45d7d1646157de19cc550eb` |
| `codex/chat-audio-distortion-checkpoint-20261019` | `feature/chat-audio-distortion-checkpoint-20261019` | `5689e440b18753309976e5a1b30f1d0b1a3fadf0` |
| `codex/global-assistant-capabilities` | `feature/global-assistant-capabilities` | `3bd8683f91094552b082734cbffb98888009cbc4` |
| `codex/mario-assistant-integration-20261019` | `feature/mario-assistant-integration-20261019` | `f9546491e2f932138e43126d3109a3c2f527b07f` |

`main` 保持 `956f3285a005c9463141f666ac73e2ed3000441e`。本次迁移后，本地 `refs/heads/codex/` 下没有分支。既有工作区路径及源码内容保持；迁移不重建提交或候选。

## GitHub 与 loop

通过 `git ls-remote --heads origin` 实际读取 GitHub：当时唯一远端分支为 `refs/heads/main`，commit 为 `956f3285a005c9463141f666ac73e2ed3000441e`。没有旧 `codex/` 远端分支需要删除，也未因本地改名发布尚未推送的工作分支。

已更新 `espocket-loop` heartbeat，保留两张原业务票、每 10 分钟、最多两条开发线、子 Agent `medium` 和真机前暂停条件；新增分支前缀、专用集成分支及迁移记录引用。更新回执仍为 `ACTIVE`。

## 验证

新增真实 Git worktree 准入回归，覆盖 `feature/` 成功领取及 `codex/`、`main`、近似前缀拒绝；原测试夹具同步采用 `feature/`。

- 完整 Agent 离线回归：`python3 -B -m unittest discover -s scripts/agents/tests -p 'test_*.py'`，65 项全部通过，无跳过。普通沙箱首轮遇到测试夹具的 `main` 名称碰撞并跳过 15 项进程检查；修正夹具后，在允许进程检查的环境完整重跑通过。
- Markdown：`python3 scripts/docs/check.py --markdown` 通过。
- `git diff --check` 通过；本地分支及远端跟踪引用中没有 `codex/` 分支。
- 回读 heartbeat 配置确认 `ACTIVE`，原范围、周期、目标聊天和 `medium` 保留，已包含新分支规则。

不产生业务实现、完整固件构建或真机通过结论。

## 全部工作分支复核

2026-10-19，用户追问所有 worktree／origin 是否替换，以及 `codex/legacy` 的来源。重新核对全部本地分支、worktree 及 `git ls-remote --heads origin`：项目中没有 `codex/legacy`，它仅为临时测试仓库中的拒绝场景，源码已补充说明；GitHub 仍只有 `main`。

首次迁移只覆盖五条 `codex/` 分支，另外一条 `agents/ai-chatbot-non-stop-screen` 当时保留。本轮补齐为 `feature/ai-chatbot-non-stop-screen`，完整 commit 保持 `5e0e24676c564a7794e020b5dde4860ddedaabf8`，关联 worktree 与未提交状态核对不变。至此六个现有 worktree 均绑定 `feature/` 分支，本地除 `main` 外已全部统一；远端没有旧分支名。

本地 `feature/` 工作分支尚未推送；“远端没有旧名称”与“新工作分支已发布”分别记录。
