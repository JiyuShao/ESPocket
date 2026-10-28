# 2026-10-25 supervision CLI contract fix

The Tech Lead reported `supervision-cli-contract-20261025-01` after testing the first adapter with a real snapshot. The following fixes were applied within 039/12:

- `control supervision-report` now handles the read-only branch before constructing `state.Store`; running it with an empty guard root created no SQLite journal or directory.
- `classify` normalizes real `read_thread` snapshots from `turns[]`, selects the newest turn, and returns `unknown_observation` when no turn exists. `supervision_report` validates expected native thread and project cwd when supplied.
- Recovery actions take precedence over unrelated external waits or unknown occupancy, so independent repair work is not hidden by a separate wait.
- RecoveryTracker now exposes an explicit retry gate and stable handoff IDs independent of reason prose. Durable cross-turn persistence remains an open integration requirement.

Fresh evidence: `.agent-runtime/supervision/20261025-receipt-native.json` observed at `2026-10-24T16:13:55Z`, with active Orchestrator turn `01a16ea5-b90d-7f21-8416-81a5d6eb1d40`. The actual CLI run returned `recovery_required` for `resolve_failed_check` while retaining an unrelated external wait, and no Store journal was created under `/tmp/supervision-readonly-guard`.

Validation: 68 control/supervision tests passed; Markdown check and `git diff --check` passed. Full 039/12 acceptance remains open for durable recovery persistence and PR delivery.

Orchestrator reconciled the completed 039/12 worker: native thread was confirmed idle/completed and the partial claim was released as `failed` with `--confirmed-stopped`, preserving the partial commit and freeing one worker slot. This was necessary to avoid treating an incomplete supervision delivery as a live unknown worker.

A new 039/07 host-check retry was admitted after running locked dependency preparation successfully in `/private/tmp/espocket-ci-icon-resource/ESPocket`. The retry then failed before commands because the independent snapshot could not create `.git/worktrees` (`Operation not permitted`), recorded as check `check-57c6f1107f1845ce9ebf40ba3ce8f74f`; the operation remains follow-up, and no test result is claimed.

## 2026-10-25 supervision follow-up observation

The delegated host-check operation was rechecked against the durable journal. `operation-b9a99b2a786a444c9727638e089159a7` is finished and released with result `check-02ea2984b215409e97e755939bbfe19d` status `failed`; it is not an active runner and was not treated as an external wait. The runner did execute the locked dependency preparation successfully, then host tests and Markdown checks ran in the created snapshot and failed on absent managed/generated dependencies and locked source inventory; py_compile and diff-check passed. The earlier snapshot creation failure remains preserved as `check-57c6f1107f1845ce9ebf40ba3ce8f74f`.

The current executable follow-up is therefore failure resolution, not a repeated operation poll. A fresh 039/12 continuation was admitted as claim `claim-3beeca6351414ee6aedd6d35586f2500` on the existing supervision worktree and fixed input (`a6b674a469188f289184bc1667b6cdcff0310a3a`), with no device or remote operations. Native execution and binding remain pending until a fresh active-turn snapshot is observed.

Independent review of continuation commit `1b4b619` completed in `/private/tmp/espocket-039-12-independent-supervision` at fixed branch `feature/039-12-independent-supervision`: 9 supervision tests passed, `py_compile` and `git diff --check a6b674a..1b4b619` passed, and the worktree is clean. The commit persists supervision state through the existing Store object/event path and adds no schema, scheduler, device, or remote operation. Native active-turn evidence and `control bind` are still required before this delivery can be registered; no synthetic binding was created.

The Tech Lead's third recovery handoff identified a contract conflict: commit `1b4b619` writes supervision state through the execution SQLite Store and therefore cannot be accepted as the final 039/12 delivery. An integration delivery attempt was intentionally not recorded after the interface rejected the short SHA and then the worktree was found dirty with the in-progress boundary repair. The existing claim remains active for the corrected file-backed memo implementation; no bind or release was fabricated.

## 2026-10-25 file-backed supervision delivery

- Corrected commit: `5af73f35a3090a0fdaa9eeaae3c31c19f4f8cdda` (source fix `a7b85d7b2556767f7416fcaed0bbe6bf62314d95`, replayed in a clean delivery worktree).
- Delivery: `delivery-f950d87cf1e94505bbb3e17adff34608`, claim `claim-7ecdb7868b0d42bd86307e744fb8dd2f`; submitted then released delivered with confirmed stopped executor.
- Supervision persistence is now atomic JSON under `.agent-runtime/supervision`, with bounded thread IDs, corruption/path rejection, retry/seen-turn/handoff state, and no SQLite Store writes. 10 supervision tests, py_compile, diff-check and Markdown check passed.
- Remaining 039/12 acceptance is explicitly open for actual cross-turn heartbeat evidence and PR delivery; no device operation was performed.

Independent review attempt `check-ec3fba2e058b4f8094b739b226f1adcb` for `delivery-f950d87cf1e94505bbb3e17adff34608` was admitted but failed before commands because the snapshot worktree could not create `.git/worktrees` (`Operation not permitted`). The fixed delivery itself remains clean and its scoped worker checks passed; no review PASS is claimed until a controlled snapshot permission path is available.

## 2026-10-25 path-hardening delivery and elevated review

- New commit `7dea22d96396a2ee81323c04de36aabc2dfa0a14` hardens root normalization, rejects root/runtime/supervision/target symlinks and outside traversal, validates memo schema/corruption, and preserves turns[], 10/20/30 retry and stable handoff behavior. Focused tests: 11/11; py_compile and diff-check passed.
- Delivery `delivery-966514b7acfc41e091c6ff4c0e46f43a` was submitted and released delivered. Elevated exact-input review `check-77e93f2426b04f4c91c52c251686b7bf` passed; review `review-e677dcdc443b4413a6553253e083fa99` accepted.
- The earlier default-sandbox permission failure remains historical; the controlled elevated path verified the exact fixed delivery. Full cross-turn heartbeat and PR delivery remain open.

Serial integration `integration-15397494d61547eabf9f8fc4e477b947` succeeded through the controlled elevated Git path after the normal attempt hit ORIG_HEAD lock permission. The accepted path-hardening delivery was integrated in `/private/tmp/espocket-039-12-supervision-integration` and the integration claim was released delivered. No primary checkout, device, or remote PR write was performed.

Current-combination check for integrated supervision delivery was attempted through the elevated worktree path. The first invocation correctly rejected missing `scripts/check.py`; the corrected invocation was then blocked by the existing runtime capacity fence (`workers 2 + 1 > 2`) before creating a new check. No combined PASS is claimed; the scoped elevated review `check-77e93f2426b04f4c91c52c251686b7bf` remains passed.

Current-combination unified check `check-d6068a9bd23b4677806aaac8eab91abd` ran through the elevated snapshot path. The supervision/agent portions passed, but `scripts/check.py` failed on repository baseline inputs: many missing managed_components/generated targets, locked source inventory mismatch, and missing boost/json.hpp. The failure is retained as a real environment/input blocker; no supervision PASS is inflated from the scoped review.

本轮依赖准备修复与组合重试见[2026-10-25 host dependency preparation repair](2026-10-25-supervision-host-dependency-repair.md)。
