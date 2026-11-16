# 2026-11-09 Assistant brightness contract

Tech Lead confirmed the implementation and review boundary for the current 009/03–05 round:

- Assistant exposes only brightness query and absolute-brightness set.
- Values are integer percentages; out-of-range values are rejected.
- A query failure returns `Unavailable` and never reads a cached value.
- After a set, the implementation reads back `requested`, `effective`, and `observed`; if confirmation is impossible, it returns `Uncertain`.
- Display Service remains the sole brightness Owner; Assistant does not create state or access HAL directly.
- 009/06 and 009/07 remain paused. This round does not register a Settings capability, choose a voice Provider, operate a device, or open remote writes.

## Offline source/Host triage

The existing Display Owner seam was checked with the focused Host modules:

```text
python3 -B -m unittest firmware.test.host.test_display_io_serialization firmware.test.host.test_core_keyboard_delivery
```

Three tests passed. This confirms current Display I/O serialization and semantic event delivery fixtures; it does not claim that the Assistant entry, authorization, cancellation, or 03–05 product integration is implemented.
