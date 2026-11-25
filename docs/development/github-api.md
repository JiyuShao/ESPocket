# Local GitHub REST API

ESPocket's repository automation uses `scripts/github_api.py` with Python's
standard-library `urllib` and the existing `GITHUB_API_TOKEN` environment
variable. The Codex GitHub integration remains disabled. Commands print JSON
results and never print the token or authorization headers.

Read-only examples:

```sh
python3 scripts/github_api.py --owner JiyuShao --repo ESPocket-Private repo
python3 scripts/github_api.py --owner JiyuShao --repo ESPocket-Private ref main
python3 scripts/github_api.py --owner JiyuShao --repo ESPocket-Private checks <full-commit-sha>
python3 scripts/github_api.py --owner JiyuShao --repo ESPocket-Private prs --state all
```

The protected PR entry requires the full expected base and head SHA, branch
names, a batch identifier, and a body file. It resolves both refs, rejects
version drift, rejects ambiguous or conflicting duplicate PRs, and rechecks
the refs immediately before a create/update request. An existing PR is reused
only when its batch marker, repository identity, branch refs and SHAs all
match. Use `--write` only when a separately authorized batch has passed its
local checks:

```sh
python3 scripts/github_api.py --owner JiyuShao --repo ESPocket-Private pr \
  --base develop --head feature/example \
  --base-sha <40-char-sha> --head-sha <40-char-sha> \
  --batch 2026-10-23-example --title 'Example' \
  --body-file /path/to/pr-body.md --write
```

The module has no merge or ruleset bypass operation. HTTP 401/403/404/409,
429, server, DNS, timeout, permission, transport, invalid JSON and ref drift
are reported as separate categories. Network cause details remain in the
exception chain for local auditing, while user-facing errors never include
URLs, headers, tokens, proxy settings or complete exception text. Protection
and ruleset endpoints may return HTTP 403 for private
repositories on plans that do not provide those features; that is recorded as
a package limitation and must not be worked around by changing visibility or
repository settings. Listing and check-run reads fail closed if pagination
cannot be completed.


Issue 任务映射和迁移门槛见[GitHub Issue 迁移观察器](github-issue-migration.md)。
