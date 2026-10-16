# 2026-10-16 — Offline diagnostics design closure

The product keeps diagnostics opt-in and owner-scoped:

| Entry | Scope | Output | Constraint |
| --- | --- | --- | --- |
| M2 lifecycle stress | 50 Native/Runtime start-stop cycles | internal/PSRAM free and largest block | build-time diagnostic only |
| M6 resource trace | explicit PWR sample | heap blocks and RuntimeJsAsync stack high-water | no always-on sampler |
| Runtime render/timer profile | existing Core/render probes | decode, render, timer wake/queue/callback data | logs may be dropped or windowed |
| Developer Mode adapter | existing USB test protocol | snapshots, synthetic input, screenshots | no generic Console REPL |

The Settings → Utils → Shell debug overlay remains a separate design item:
it needs a caller lease in Utils before implementation. This batch records the
boundary and avoids claiming thread statistics or device overhead that have not
been measured.
