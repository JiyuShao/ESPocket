# 2026-10-25 — Mechanism recovery closure

## Authority and ownership

The user approved the Tech Lead repair plan after the retrospective: diagnose the
real Stop boundary, distinguish execution from verified recovery, escalate repeated
recovery into mechanism diagnosis, and deliver fixed revisions through independent
review and PR. This extends the existing 039/12 authority. Orchestrator remains the
only writer of active tickets, Spec, execution journal, integration and device work.

Tech Lead declared ownership of supervision.py, stop_hook.py and their tests to
the bound Orchestrator under handoff `mechanism-closure-20261025-01`. Changes were
developed in independent worktrees. Main-checkout activation checked the original
four file hashes before copying; backups are in the task-local temporary directory
`/tmp/espocket-mechanism-closure-backup-20261025`.

## Fixed repairs and checks

- `42b2f96`: based on Orchestrator's `7dea22d`, preserves durable supervision APIs,
  recognizes native `latestTurn`, keeps active turns under observation, prevents
  unrelated external waits from hiding actionable work, and preserves per-fault
  deduplication across restarts. Worker progress/completion requires verification;
  it does not mark recovery successful. At the existing project threshold of three
  unsuccessful recoveries the next action becomes `diagnose_mechanism`.
- `e5f5eaa`: based on `517536a`, adds a minimal Stop invocation record. Entry,
  adapter failure and continuation decision are now separate evidence. The record
  excludes assistant message contents and preserves the continuation memo on
  planner failure. The trusted hook definition was unchanged.
- Supervision: 24 tests passed. Its fixed 7dea22d-based Agent workflow combination:
  91 tests passed, 15 skipped. Current-checkout Stop: 17 tests passed. Red tests
  reproduced the repaired classifier, recovery-state and invocation-record defects
  before the changes. These are scoped checks, not full product acceptance.
- An earlier 517536a-based test combination had one unrelated offline-device CLI
  assertion failure, preserved in the actual tool result rather than converted
  into acceptance. The final
  7dea22d-based run passed. Different combinations retain separate conclusions.

## Real observation and host gap

At 2026-10-25 16:37 Shanghai, a fresh native observation showed Orchestrator turn
`01a17230-6fdf-7c73-b12e-8f86a7800629` completed. The existing planner's read-only
projection still contained six actions. The new CLI replayed that observation with
the existing failure memo and returned exit 3, `diagnose_mechanism`, attempts 15,
and `recovery_verified=false`. It preserved fault
`premature-finish-action-required-20261024-01` and its backoff. Inputs and output
are saved under the existing ignored `.agent-runtime/supervision/`.

The hook has previously been precisely trusted. Fresh-binary hook discovery and
isolated tests do not establish invocation by the current loaded Desktop session.
The current Desktop and direct Codex child began on October 22; the child's Unix
socket inventory exposes no named official proxy socket. No supported live hook
reload interface is available through this task's tools. No process was killed,
competing server started, hook trust bypassed, or private host channel used.
Whether refreshing the loaded host resolves invocation remains unverified.

## Supervision procedure

1. Use start-agent-team as Tech Lead; follow the project role and ownership
   contracts. Obtain a fresh native snapshot of the bound Orchestrator. Use
   read_thread when project cwd or concrete tool outcomes need verification;
   wait_threads supplies compact ongoing status. Save the actual observation time
   and native result, retaining latestTurn or turns without fabricating fields.
2. Obtain planner facts with stop_hook.readonly_plan against the existing binding.
   This opens the execution journal read-only and discards planner bookkeeping in
   memory. Put expected_thread_id and, when verified by the native snapshot,
   expected_cwd in those facts. Keep inputs under .agent-runtime/supervision/.
3. Run `python3 -B scripts/agents/supervision.py --observation <fresh-envelope>
   --facts <fresh-facts> --recovery-memo <existing-fault-memo>`. All three inputs
   are read-only. Exit 3 requests recovery or diagnosis; exit 2 means invalid
   evidence requiring reconciliation. Exit 0 describes observation/wait work, not
   permission for Orchestrator to ignore its own unfinished actions. Use --at only
   for explicitly labelled offline replay, never to make stale live evidence fresh.
4. Execute the reported supervision action: follow active work, preserve cooldown,
   reconcile unknown outcomes, or diagnose the concrete mechanism boundary. At
   diagnose_mechanism, inspect actual failure/host evidence and repair the declared
   mechanism scope or hand off a fixed diagnosis task to the existing owner. Keep
   the original fault identity and attempts. A receipt or new dispatch remains
   intermediate progress; verify the resulting fixed check and successor.
5. Inspect stop-invocation-<session>-<generation>.json separately from
   stop-hook-<session>-<generation>.json. The former proves adapter entry or error;
   the latter records the bounded continuation decision. Require native subsequent
   execution to establish a real continuation. Missing records alone do not locate
   the host failure. Unchanged healthy/waiting observations remain quiet.

## Delivery and remaining acceptance

Orchestrator reported business combination `b852f519` and PR 5, separately from
supervision combination `7dea22d`. The latter lacks control.py, Stop files and
the project team/control protocols. It is a component delivery, not a complete
portable runtime. Orchestrator must combine the fixed dependencies, retain prior
binding/ready-admission repairs, independently review the current complete commit,
and create or update the actual PR. Main-checkout untracked presence is not proof
of that delivery. Device recovery remains untouched.

Before changing automation, the native saved configuration showed Tech Lead
PAUSED and Orchestrator ACTIVE. The user's existing instruction to keep both
enabled governs restoration through the native automation interface; retain the
30-minute and 10-minute fallback schedules and existing target chats.

Still required: real host Stop invocation and continuation, an automatically
completed repair/check/successor chain, independent complete-combination review,
actual PR delivery, and a real after-turn Tech Lead wake using the new procedure.
The mechanism is not declared repaired until those conditions have evidence.

## Installed generic skill correction

Only the two existing reference files changed. The workflow entry points, host
bindings and project periods remain separate. Both skill quick validators passed
using the existing validator environment; the system Python lacked PyYAML.
The installed reference patch is retained here for portable review:

```diff
--- a/start-agent-team/references/coordination.md
+++ b/start-agent-team/references/coordination.md
@@ -182,6 +182,12 @@
 progress; retries retain identity and follow project backoff and budget limits.
 Respect active work and uncertain reservations when recovering.

+At the project's unsuccessful-recovery threshold, diagnose the mechanism boundary
+and produce a fixed repair and regression result within declared ownership. Preserve
+the original fault and backoff; repeating the same recovery message is not diagnosis.
+Record receipt, dispatch, progress, repair and verified recovery separately. Verify
+the repaired outcome and its concrete successor before marking recovery successful.
+
 If the user authorizes direct mechanism repair, Tech Lead can repair workflow and
 skill defects within a declared scope and applicable permissions. Coordinate file
 ownership, keep project bindings and timing in the project contract, and verify
--- a/setup-agent-team/references/project-contract.md
+++ b/setup-agent-team/references/project-contract.md
@@ -78,7 +78,10 @@

 Delivery completion: <fixed revision, required checks/review, actual PR URL and
 state if PR delivery is selected, and the tracker closure rule>.
-Retry/escalation: <existing fault identity, bounded retry/backoff and human boundary>.
+Retry/escalation: <existing fault identity, bounded retry/backoff, threshold for
+mechanism diagnosis, verification evidence and human boundary>.
+Recovery outcomes distinguish receipt, dispatch, progress, repair and verification;
+completed workers or newly started checks remain intermediate results.
 The procedure must also cover pending PRs or other obligations absent from the
 backend's plan. Reporting a plan or refreshing status does not execute its actions.

```

- `start-agent-team/references/coordination.md`: SHA-256 `0ce757833a8cad4470c54fa5b9d77f3ac3c8f1a87a553efa99027d8868c29488`.
- `setup-agent-team/references/project-contract.md`: SHA-256 `f4d1ffdc76528e59f7eb35b5e31ae3011c1d1398b5f0f85ce4dc27381c63e799`.

## Activation update

The native automation interface restored Tech Lead ACTIVE at its existing
30-minute cadence and target, with a shorter prompt routing to this procedure.
Read-back confirmed the saved status and new procedure. Orchestrator remains ACTIVE
at ten minutes. This is configuration evidence, not an after-turn wake claim.

The Orchestrator started native independent reviewer
`01a1723a-446a-7f10-b481-85a4f142826b` during turn
`01a17239-97b5-74c0-a887-64bac1b5ef8c`. Review and integration remain in progress.
The Stop work copy is a separate Git repository, not a linked worktree; its
`e5f5eaaabf858eaffb20feb7180bdb2731d1ff08` and prerequisites must be fetched
from `/private/tmp/espocket-stop-hook-repair` before integration. The supervision
commit is `42b2f964f82ccaf8e877f46c8c55ff49d9a00aac`.

The delivery object import is complete: refs/remotes/tech-lead/stop-invocation-evidence
now exposes e5f5eaa, 517536a and 38e6214 in the primary shared object store. This
changed only delivery objects/references; integration remains the Orchestrator
responsibility. The original Stop work copy was returned to its committed state
by removing only the Tech Lead's temporary supervision edits.

## Network verification

The existing REST PR read failed as network in the default sandbox and succeeded
through the authorized elevated path, using the existing credentials without
printing them. PR 5 is open at head b852f519d8283b507f9ee0241292d15d36b9757f
against develop. Its actual validate and build checks both concluded failure;
network availability does not mean CI passed. Outputs remain in the task-local
temporary files espocket-mechanism-pr-read.json and espocket-mechanism-pr5-checks.json.
The disabled Codex GitHub connector was not used.

The [official hook contract](https://learn.chatgpt.com/docs/hooks) was fetched
during diagnosis. It documents synchronous Stop decision:block continuation and
separate project-layer and exact-definition trust. Both trusts are present here;
current-session invocation remains unverified.

## Final candidate closure

Follow-up verification and draft PR delivery gate: [2026-10-25 mechanism draft PR navigation](2026-10-25-mechanism-draft-pr-navigation.md).

- Combined candidate: `79ef625c6c6c4451a227bacad938e893b069f0e6` in `/private/tmp/espocket-mechanism-final`.
- Fixed inputs: supervision `42b2f964f82ccaf8e877f46c8c55ff49d9a00aac`, Stop observability `e5f5eaaabf858eaffb20feb7180bdb2731d1ff08`, ready/binding control fixes from the `38e6214` line.
- Complete startup closure explicitly includes `.codex/hooks.json`, `.codex/agent-team-stop.json`, `docs/agents/{team,tech-lead,execution-cycle,device-lab}.md`, `scripts/github_api.py`, ADR/testing references, and 039/040 evidence links. `git cat-file -e` passed for all mechanism entrypoints.
- Validation on the fixed candidate: supervision 24/24, Stop 17/17, control 55/55, full Agent suite 160 passed with 15 permission skips, Python compilation and diff check passed, Markdown check passed with 597 files after materializing the existing generated `firmware/managed_components` inputs as untracked test dependencies.
- First push used the candidate clone's local origin only. GitHub remote branch is absent; the exact GitHub push was blocked by automatic approval review as sensitive egress. No remote branch or PR was created and no merge was attempted.
- Real host Stop/after-turn invocation remains unverified and is called out in the PR scope.
