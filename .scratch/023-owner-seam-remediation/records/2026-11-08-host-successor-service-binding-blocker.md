# 023 Host successor — service-binding async frontier (2026-11-08)

> Superseded by [the corrected accepted-source closure](2026-11-08-restored-async-service-binding-closure.md).
> The raw managed-component snapshot below omitted accepted product patches.
> Its API/fixture blocker conclusion is withdrawn; the existing approval and
> accepted async implementation remain authoritative.

## Claim

Claim `host-successor-023-service-binding-frontier-20261108` runs under owner
`codex-01a153ef`, coordinator generation `2`, in the managed worktree
`/Users/jiyu/.codex/worktrees/provenance-integration-20261108/ESPocket`.

## Ticket and blocker

The earliest open Host input is ticket 023/04, specifically the service-binding
row in `records/2026-10-08-startup-storage.md`. `Core host_bridge::start_service`
still calls synchronous `ServiceManager::bind`; recursive dependency binding and
Starting/Stopping waits can hold the App execution chain. The record explicitly
requires an async bind design in the Host Bridge and Service Owner, including
pending-bind cancellation, late completion release, and reference-count cleanup.

This successor records the concrete frontier and does not invent a partial async
API. A safe implementation needs the current Host Bridge/Service Owner source and
an isolated regression fixture for bind cancellation and late completion before
integration can proceed.

## Release condition

Resume when a current source snapshot and a testable Host fixture are available;
then implement the narrow async bind ownership boundary, run its failure and late
completion tests, and obtain independent review. No device or serial access is
part of this claim.
