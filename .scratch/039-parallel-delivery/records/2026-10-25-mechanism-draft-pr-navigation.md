# 2026-10-25 mechanism closure follow-up

本轮在机制候选 `feature/039-mechanism-closure-20261025` 上补齐启动可发现性与草稿 PR 交付前置：根 `AGENTS.md` 现在链接项目启动配置和 Tech Lead 协议，并明确 `ready-for-agent` 授权语义；Markdown 门禁在已配置 `docs/agents/team.md` 时检查根入口存在真实链接；`scripts/github_api.py pr` 支持 `--draft`，创建与更新请求均显式传递 `draft`，默认保持 `false`。

## Verification

- `python3 -m unittest discover -s scripts/agents/tests`: 173 passed, 15 skipped。
- GitHub API 与导航定向测试：12 passed。
- `python3 scripts/docs/check.py --markdown`: 597 Markdown files passed。
- `python3 -m py_compile scripts/github_api.py scripts/docs/check.py` and `git diff --check`: passed。
- Base `develop` and `main` both resolve to `6937a6a0e452ebcf8685fa837d734b305897b52a`；目标 head 为本候选提交。

## Delivery state

目标远端分支尚不存在，受保护的精确 `git push` 被自动审查拒绝：private repository code sensitive egress，当前对话缺少对该精确仓库与分支的可信明确授权。候选与 PR body 已准备，但在用户批准该精确外发动作前不执行绕过或间接推送。真实宿主 Stop/after-turn/heartbeat 仍未验收；设备 recovery lease 保持不变。
