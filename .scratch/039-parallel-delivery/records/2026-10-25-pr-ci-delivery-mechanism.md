# PR CI delivery mechanism: 2026-10-25

The user observed failed GitHub checks and explicitly required a mechanism repair,
not a single-check fix. Tech Lead declared pr_checks.py, its tests/policy and this
new protocol reference; Orchestrator retains control.py, active tickets, execution
journal, integration and device work. The adapter adds no scheduler or runtime store.

## Fixed adapter evidence

The new read-only observation/plan/failure-evidence seam rejects stale or mismatched
heads, incomplete evidence and missing required checks. It preserves distinct
check suites with the same name, selects only the latest attempt within each suite,
and returns explicit follow/diagnose/refresh/readiness actions. A green draft still
requires a readiness action. CI satisfaction does not establish independent review,
product acceptance, branch protection or human merge.

Targeted tests: 18 passed. Existing Agent workflow combination: Ran 192, OK with
15 skips (177 executed passes). The initial isolated Markdown run failed because
ignored managed component link targets were absent; it remains a failed invocation.
Ignored dependencies were subsequently materialized from the existing workspace
before the documented rerun. No firmware source or device was changed.

## Real remote observations

The actual adapter observed PR 5 head
b852f519d8283b507f9ee0241292d15d36b9757f and PR 6 head
a9d0d1b1ff1b8cdbb370baaa6e1c867a9dc3283d. The real plan calls returned exit 3:
PR 5 inspect_failed_ci, PR 6 follow_pr_ci. Original raw inputs and outputs remain
in task-local espocket-pr5-ci-observation.json/espocket-pr5-ci-plan.json and
espocket-pr6-ci-observation.json/espocket-pr6-ci-plan.json, rather than substituted
fixture results.

At 10:12 UTC a refreshed PR 6 observation had one validate success and three
in-progress checks across distinct suites. It was not CI-green. PR 5 check
121084628192 failure evidence matched its Actions job and head. Dependency
preparation succeeded; Run the shared host entry point failed. Annotations only
report exit 1, so steps/annotations alone do not identify the underlying test cause.
The original job log still needs diagnosis by the execution owner.

## Installed reusable skill changes

Only the two existing references were amended, after exact input hash checks.
Both skill validators passed. Project IDs, check names and periods remain in project
configuration. No skill instruction authorizes a remote write or human merge.

- `start-agent-team/references/coordination.md`: before `0ce757833a8cad4470c54fa5b9d77f3ac3c8f1a87a553efa99027d8868c29488`, after `f6e9f557e7b4d97b3f079f3b549ed51e850a9a24abed60f3deb1af86fcf2e3bf`.

```diff
--- a/start-agent-team/references/coordination.md
+++ b/start-agent-team/references/coordination.md
@@ -113,6 +113,16 @@
 ran. Check delivery obligations such as PR publication even when the planner does
 not enumerate them. Recompute the frontier after every material outcome.

+When PR delivery is selected, follow CI for the current remote head through the
+same execution cycle and finish check. A created PR is still pending delivery.
+Missing, stale or empty check evidence is not success; separate same-named checks
+from distinct workflows/events so one green result cannot hide another failure.
+Read failed evidence, repair within the existing owner, update the same PR and
+verify the new fixed head. Head changes invalidate prior CI and affected review.
+Keep drafts until the project's required CI/review is satisfied; preserve the
+human merge boundary. Map these duties to the existing backend rather than adding
+a second queue or timer.
+
 ## Recovery and handover

 Read local status and inspect live native agents, worktrees, reservations, instruction
```

- `setup-agent-team/references/project-contract.md`: before `f4d1ffdc76528e59f7eb35b5e31ae3011c1d1398b5f0f85ce4dc27381c63e799`, after `b557e97a75a8a72203ee53733b0294b47450f34d97415ebdc75b387c0a33910e`.

```diff
--- a/setup-agent-team/references/project-contract.md
+++ b/setup-agent-team/references/project-contract.md
@@ -72,6 +72,7 @@
 | Fixed delivery | Required checks and independent review | Serial integration |
 | Failed check | Inspect log; scoped repair; new fixed input/check | Review or concrete blocker |
 | Integrated revision | Combined checks and selected publication contract | PR delivery/acceptance |
+| PR pending/failed or head changed | Current-head CI evidence; follow, diagnose/repair and recheck | Same PR update, required review, draft readiness |
 | Action required at finish | Perform the indicated action; preserve exit status | Recompute frontier |
 | Permission/dependency wait | Evidence, affected scope, exact unblock action | Continue independent work |
 | All work delivered/paused/externally waiting | Durable checkpoint and truthful report | Selected resume/wake |
@@ -82,6 +83,11 @@
 mechanism diagnosis, verification evidence and human boundary>.
 Recovery outcomes distinguish receipt, dispatch, progress, repair and verification;
 completed workers or newly started checks remain intermediate results.
+For PR delivery, configure required checks and path applicability, evidence
+freshness, same-PR updates, draft readiness and the human merge boundary. Compose
+these obligations into the existing plan/finish and recovery paths, including when
+no business ticket remains actionable. New heads require new CI evidence; missing
+or stale results and same-named checks from distinct suites must not become green.
 The procedure must also cover pending PRs or other obligations absent from the
 backend's plan. Reporting a plan or refreshing status does not execute its actions.

```

## Remaining acceptance

The fixed adapter and generic instructions are component evidence. Orchestrator
must compose registered PR obligations with the existing control plan/finish,
Stop read-only projection and supervision; preserve generation/owner fencing and
existing recovery counts. No duplicate journal is authorized. Independent review
must use the final combined commit, then update the same PR and follow actual CI.
No current-host Stop invocation or end-to-end remote recovery is claimed here.

The maintained CLI and evidence boundary are in [PR checks](../../../docs/agents/pr-checks.md).

## Supervision continuation follow-up

The new PR follow action was initially classified as pending by the existing
supervisor. A real regression failed on that classification, then passed after
follow_pr_ci was classified as an external CI wait and inspect_failed_ci as
recovery_required. A failing PR still wins over unrelated CI waits; active native
turns remain activity. All 26 supervision tests passed. The declared adapter and
supervision files were activated in the main checkout after verifying exact prior
supervision bytes; no owner CLI or execution journal writes occurred.

## Workflow/event completeness follow-up

The adapter now requests filter=all check runs and paginated workflow runs, and
rejects incomplete/duplicate pagination. The project policy requires both push
and pull_request suites for each applicable workflow, bound to GitHub Actions and
the actual PR number. A green push, another app or another PR cannot satisfy a
missing PR suite. Targeted tests: 19 passed. At 10:20:59 UTC the real PR6 a9d0
snapshot contained both required host-check suites passed and both firmware-build
suites still in progress. The actual CLI returned exit 3 / follow_pr_ci with the
new event-aware policy, not a fixture-only result.

## Stop continuation follow-up

Two regression cases failed before repair: remote CI waiting requested recursive
Stop continuation, and distinct PR heads shared one Stop evidence identity.
The adapter now excludes follow_pr_ci from executable continuation and includes
PR/head/fault identity in its bounded decision. All 19 Stop tests passed. The hook
definition and exact trust are unchanged; this is isolated adapter correctness,
not proof of current-host invocation. The supervision fault's cumulative attempts
and backoff remain untouched.

At fixed 166bdd3, the final Agent workflow run passed: Ran 194, skipped 15,
179 executed passes. Later Stop changes have their own scoped test evidence;
that earlier combination result is not transferred to a newer full combination.

## Existing control integration candidate

After multiple scope handoffs, Tech Lead inspected current claims read-only and
found no active claim covering control. The Orchestrator was still performing 019
integration and had no control edits in its clean b08 checkout. Tech Lead declared
an isolated control integration candidate; actual main-control activation, journal
writes, business integration and PR updates remain the sole Orchestrator's duty.

The candidate adds a small pr_delivery module using existing Store objects/events,
an owner-fenced pr-record command, and composition on all work-plan return paths.
No network is called by plan or Stop. Selected project policy detects unregistered
current integrations within authorized Efforts. Head/ancestry/freshness are checked;
original failed observations survive retries. Existing Owner cooldown and global
stop are preserved. A merged observation retires its delivery duty without claiming
CI, product or physical acceptance.

The exact overnight symptom was reproduced against pristine 6fc2604 control with
new original PR records: no business action remained, a failed PR existed, and the
old planner returned can_finish=true. The isolated regression failed on that exact
assertion, rather than an import or syntax error. Corrected control tests exercise
real pr-record and --finish CLI exits, restart, read-only Stop with unchanged DB,
stale evidence, draft readiness, old Owner fencing, integration registration and
ancestry, and recovery cooldown. Preliminary test-fixture errors were fixed and
are retained in task-local logs rather than counted as a red mechanism reproduction.

This is a candidate until fixed-input independent review, Owner activation, real
PR registration and remote CI repair/check continuation have evidence.

The e74b421 complete Agent combination passed: Ran 203, skipped 15 (188 executed
passes), exit 0. Control-specific tests: 63 passed. A final observation-race guard
also treats required workflow aggregate state as evidence: rerun in progress or
workflow failure cannot inherit earlier green job rows collected before that
rerun began. The 19 adapter tests cover both paths; its subsequent combined run
is recorded separately. The raw old-control reproduction and original failing
fixture logs remain separate from passing results.
