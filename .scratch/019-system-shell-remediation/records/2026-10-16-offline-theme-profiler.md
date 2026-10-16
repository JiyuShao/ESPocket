# 2026-10-16 — Theme fallback and profiler entry audit (offline)

## Theme fallback

`firmware/components/espocket_system/test/test_product_theme_restore.py`
already exercises the production `System::restore_product_theme()` path for:

- no saved preference (dark default),
- a valid light preference,
- an unknown saved id,
- light apply failure with a temporary dark fallback,
- default apply failure as a critical startup error, and
- preservation of the saved preference and restore guard calls.

The fixture compiles the real method; it does not write a preference during a
temporary fallback. The remaining visual and reboot evidence requires a device.

## Profiler / Console

The source audit found no generic Brookesia Console REPL in the product. The
existing read-only entry points are deliberately scoped diagnostics:

- `CONFIG_ESPOCKET_M2_LIFECYCLE_STRESS`: 50 native/runtime start-stop cycles
  and internal/PSRAM free/largest-block snapshots.
- `CONFIG_ESPOCKET_M6_RESOURCE_TRACE`: on-demand PWR resource samples and the
  RuntimeJsAsync stack high-water mark.
- `CONFIG_ESPOCKET_RUNTIME_RENDER_PROFILE`: Core render-probe counters and
  timer/profile logs in the existing owner tasks.
- Developer-mode interaction test adapter over the existing USB protocol for
  snapshots, synthetic input, and screenshots.

These are disabled or on-demand in production builds. They add log/heap work
only while the corresponding diagnostic is enabled; no second USB reader or
always-on thread profiler was introduced. A device is still required to
measure wall-clock overhead and verify the USB console wiring.
