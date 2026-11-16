# PR 交付登记阻塞

2026-11-10，Orchestrator `codex-01a153ef` / generation 2 按当前控制计划核对 PR 交付动作。对 `JiyuShao/ESPocket-Private#20` 执行只读观察：

```text
python3 scripts/agents/pr_checks.py observe --owner JiyuShao --repo ESPocket-Private --pr 20
exit 2
{"read_only": true, "state": "invalid_evidence", "error": "GitHub DNS lookup failed"}
```

同样的 DNS 失败出现在 `scripts/github_api.py` 的 PR 列表入口。当前没有新鲜远端 PR 身份、head/base SHA 或检查结果，因此不能创建、复用、登记或合并 PR；保留 PR 交付动作和用户人工 merge 边界。恢复条件是 GitHub API DNS 可用后重新读取当前 PR 身份，再为固定 integration commit 登记真实证据。云 CI 仍保持 `user_disabled / ci_passed=false`，未触发任何收费检查。
