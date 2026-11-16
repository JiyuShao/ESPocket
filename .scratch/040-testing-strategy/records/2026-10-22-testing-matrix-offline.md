# 040/01 Testing Matrix Offline Evidence — 2026-10-22

- **Worktree:** `/private/tmp/espocket-040-01-testing-matrix`
- **Branch:** `feature/040-01-testing-matrix`
- **Baseline:** `f9546491e2f932138e43126d3109a3c2f527b07f`
- **Claim:** `claim-22cdfa25b28b4b3da8953aff1be3bffe` (worker-testing-matrix, generation 1)
- **Device:** unavailable; no flash, serial, origin, main or PR operation.

## Commands and actual results

| Command | Result | Evidence boundary |
| --- | --- | --- |
| `python3 scripts/docs/check.py --markdown` | **FAIL**: baseline documentation check reports many pre-existing missing managed_components targets; the matrix’s own Status/acceptance format was corrected and no new missing target remains | Markdown/link constraints only. |
| `python3 scripts/check.py` | **FAIL**: `scripts/check.py` completed; Agent workflow 64 tests passed, but aggregate failed in espocket_hid (locked source inventory), navigation/system/shell/host (missing Boost/LVGL/managed components); final summary: Markdown, espocket_hid, espocket_navigation, espocket_system, shell_circular, firmware/test/host | No aggregate Host or firmware pass claim until command exits 0. |
| `python3 scripts/check.py --diagrams` | **NOT_RUN**; Node/Chrome diagram runtime is outside this ticket | No diagram claim. |
| `python3 scripts/agents/run.py claim ...` | **PASS**: claim recorded above after coordinator authorization | Admission evidence only; does not prove tests. |

The matrix is source-backed against CI YAML, runner CLI, Adapter tests and the recovery audit. Device rows remain `NOT_RUN`/`BLOCKED`; no synthetic result is promoted to physical evidence.
