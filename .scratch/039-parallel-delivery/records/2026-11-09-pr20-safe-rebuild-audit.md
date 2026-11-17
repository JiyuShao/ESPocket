# 2026-11-09 PR20 safe rebuild audit

User authorized the safe rebuild path: preserve `develop`, extract only necessary workflow-state changes, then rebuild PR20.

The first candidate scope was the 13 files added on 2026-11-09 under the active 035/039/040/042 efforts. A clean tree archived from `origin/develop` was populated with those files and the 042 effort tree. The documentation checker then found that this is not a coherent deliverable: 042 needs its ADR links; 035 records reference the current Settings ticket absent from develop; several records are unreachable; the baseline itself has missing managed-component targets and an unindexed 041 effort. This candidate therefore was not committed or pushed.

The original head commit `3a6a8b4` contains 366 changed paths relative to its parent, including firmware resources, source files, scripts, workflow files, and historical tracker state. Those product/source changes cannot be silently included as “workflow state.”

Current safe-rebuild gate: before updating PR20, define a reviewed file manifest that includes the required effort/spec/index/ADR closure for selected records and explicitly excludes unrelated firmware/source/script changes. The candidate must pass the applicable documentation checks on a clean develop-based tree. No remote branch, PR base/head, or main branch was modified during this audit.

## Narrow manifest execution (2026-11-09)

The user selected the narrow scope: current-turn workflow records plus only the required Spec/index/ADR closure. A clean `origin/develop` snapshot was assembled in `/private/tmp/pr20-candidate`; its temporary audit snapshot is identified as `4632d5cf90c89d308e051195dc10d7415b1160c0` (not a pushed develop-based branch). The candidate contains workflow records for 035/039/040/042, the directly required ticket/index documents, the 042 execution-status closure, and a manifest linked from the 039 Spec. It contains no firmware, native-app source, generated resources, scripts, CI configuration, or device image.

The documentation check was run on the candidate. The develop baseline already reports 78 pre-existing documentation errors; the narrow candidate adds 13 closure errors (unresolved historical links and the 042 effort index/ADR reachability). Because the applicable check is not clean, this candidate is not eligible for PR update or merge. No remote mutation was attempted: the protected GitHub API read path currently fails DNS lookup (`error[dns]: GitHub DNS lookup failed`), and PR20 remains unchanged with base `develop` and head `main`.

Resume conditions: repair the 13 candidate-only closure errors without expanding beyond the approved manifest, rerun the documentation check, then obtain fresh remote PR20 base/head identity and push/update a develop-based branch. Until those conditions are true, retain PR20 and do not merge.

## Narrow closure repair attempt (2026-11-09 continuation)

A second offline pass added the directly referenced 039 historical records, the 042 append-only decision, ADR-0029, and index links from the 035/040/042 Specs. The candidate-only diagnostics changed but did not reach zero: the required 039 historical record itself links additional 019/028/039 records, while ADR-0029 links ADR-0027/0028 and the ADR index. The checker also still reports the pre-existing unindexed 041 effort. Completing these links would expand the candidate into the historical document closure that the user explicitly excluded from the narrow manifest. No source, firmware, device, or remote state was changed. The narrow PR20 candidate remains unmergeable until the scope is either expanded or the current records are accepted with their documented closure limitations.
