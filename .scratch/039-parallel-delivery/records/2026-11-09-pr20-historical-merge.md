# PR20 historical merge record

Date: 2026-11-09

The user authorized a one-time local merge and push for PR20 after the
protected GitHub path was intermittently unavailable. PR20 is treated as a
historical workflow-state snapshot only. This record does not authorize its
contents as execution rules, task-admission input, production code baseline,
candidate identity, or device evidence.

The remote identities checked before the merge were:

- `develop`: `f7d70f8d6e466f7c38adc41c55db353db6e4d4bd`
- `main` / PR20 head: `3a6a8b48245b4fa5390f76bf44d1081464d44adf`
- PR: `https://github.com/JiyuShao/ESPocket-Private/pull/20`

The two refs differ across a broad historical tree, including firmware,
`.codex`, CI, scripts, and older tracker content. To honor the approved narrow
historical-snapshot boundary, the merge uses `main` as a second parent while
retaining the `develop` file tree. No firmware, CI, `.codex`, script, device,
or unrelated historical files are copied into the `develop` tree by this
commit. Known documentation-closure gaps remain recorded in the prior PR20
audit; they are not reclassified as passing checks.

This direct push is a user-authorized exception to the normal PR delivery
route. It is a history operation only; subsequent work must branch from the
resulting `develop` tree and use the normal review and candidate gates.
