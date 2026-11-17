# 2026-11-09 PR registration DNS failure

The user authorized registration of draft pull requests for the three already
integrated commits. The protected local GitHub API was invoked with the fixed
`develop` base SHA and each exact integration head:

| Integration | Head | Branch |
| --- | --- | --- |
| `integration-178d3ae957d542b9892871416f6583f2` | `f0fcfc26a4c94b49f647953d646cd0e26a391c8e` | `feature/integration-035-provenance-20261108` |
| `integration-82c567e04a024896810a4e14b4bea8dd` | `c84b59a46df18aaeaf029f4e2737b587deeac633` | `feature/035-current-develop-integration-20261109` |
| `integration-e8443e9b6e1c42909d11b08d08f8eee4` | `6728af1cd6cfc43e723bc44c4e8219259f6ba91f` | `feature/040-workflow-integration-20261109` |

All three protected `--write --draft` attempts failed before any GitHub mutation
with `error[dns]: GitHub DNS lookup failed`. The complete attempt evidence is
stored at `/private/tmp/espocket-pr-registration-20261109.json` (each raw
failure has SHA256 `c37311a1dc3c2c85c8a5df457beff91fe62b0b06047ad80278c426b452acadd6`).

No PR number or URL was obtained. These integrations remain **integrated,
awaiting PR creation/registration**, not awaiting merge. Recovery requires a
fresh GitHub DNS/API observation; then reuse the prepared PR bodies and rerun
the protected command with the same fixed SHAs.
