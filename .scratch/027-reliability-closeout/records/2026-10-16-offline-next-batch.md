# 2026-10-16 — Offline follow-up batch 1–5

## Reliability and startup

The existing Core/Shell host harnesses cover partial initialization, GUI
dispatch rejection, delayed phased startup, cancellation, late completion,
stop failure, repeated start/stop, overlay invalidation and GUI lock retry.
The full firmware check reran these paths after the Chat transcript coalescing
change. The remaining 250 ms requirement is a measurement of a real
Native/Runtime phase and remains device-only.

## Loading and diagnostics

Loading keeps separate startup and App-wait ownership, is non-clickable, and
is removed only after both owners clear. Existing overlay scenarios exercise
creation failure, wrong owner, GUI-lock retry and stop cleanup. Profiler work is
limited to the existing opt-in M2/M6/render/timer probes and Developer Mode
USB snapshot protocol; no second Console reader or always-on sampler was added.

## Language and font contract

`test_i18n_contract.py` now checks that the Chat App's `en` and `zh_CN`
catalogues have identical keys and placeholder sets, and that lifecycle
translation keys are declared. The existing product font asset test validates
the locked CJK repertoire and decoder rendering. Full Shell/Settings/Files
visual and heap budget checks remain device-dependent.

## Files path boundary

`FileAccessPolicy` is a product-owned seam for the future official Files
adapter. It permits browsing only inside the selected absolute volume and
rejects mutation of the volume root, protected package/private subtrees,
escape paths, source-descendant renames and symbolic-link components. Storage
still owns the actual I/O; this policy does not add a second filesystem owner.
Its host fixture covers traversal, protected ancestors, rename destinations,
symlinks and non-existent rename targets. Official Files dependency and UI
integration remain deferred until its locked component/API is available.
