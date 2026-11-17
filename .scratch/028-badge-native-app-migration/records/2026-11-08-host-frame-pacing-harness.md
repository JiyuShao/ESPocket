# 028/11 Host frame-pacing harness — 2026-11-08

## Claim

`host-successor-028-frame-pacing-harness-20261108` is limited to deterministic
Host evidence for 028/11. It does not open serial ports, use a device, change
firmware scope, or claim physical performance acceptance.

## Delivery

`firmware/test/host/frame_pacing_harness.py` measures completed-frame
timestamps from a frozen trace and reports completed FPS, maximum and p95
intervals, and missed target periods. Empty windows explicitly report zero
completed FPS so stale adapter counters cannot be mistaken for current output.
`test_frame_pacing_harness.py` covers a fixed 60 Hz trace with one missed
period, an empty window, and the CLI path consuming a frozen JSON trace.

## Verification

```text
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=firmware/test/host \
python3 -m unittest firmware.test.host.test_frame_pacing_harness -v
3 tests passed
git diff --check
```

The existing `test_nes_frame_pacing` suite remains unavailable in this managed
worktree because the historical `firmware/managed_components` source snapshot
is absent; this harness does not fabricate that dependency or a device result.
