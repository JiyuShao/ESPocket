# 2026-11-09 PR registration retry

The orchestrator retried the three authorized draft PR registrations from the control plan using `scripts/github_api.py --write --draft` with fixed base `dcea769afd44bf3003c190dff3b7411abfc71f46` and the recorded heads:

- `integration-178d3ae957d542b9892871416f6583f2`: `f0fcfc26a4c94b49f647953d646cd0e26a391c8e`
- `integration-82c567e04a024896810a4e14b4bea8dd`: `c84b59a46df18aaeaf029f4e2737b587deeac633`
- `integration-e8443e9b6e1c42909d11b08d08f8eee4`: `6728af1cd6cfc43e723bc44c4e8219259f6ba91f`

All three attempts returned `error[dns]: GitHub DNS lookup failed` (exit 2). No PR URL, number, or remote mutation was produced. The three batches remain locally integrated and awaiting PR creation/registration. Cloud CI remains `user_disabled / ci_passed=false`.
