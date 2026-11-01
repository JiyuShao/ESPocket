# 039/11 Recovery Monitor Result — 2026-10-24

The one explicitly authorized recovery monitor completed and failed without retry, restore, release, or data mutation.

- Attempt: `device-attempt-38a331b9cc3d4b41a7d1e2de0bb34798`.
- Immutable attempt SHA256: `097bc0e5492757d69531c955a97669be54d17a3e9651cc33d3cb20cae20c05f2`.
- Report SHA256: `b151cf5304b154a5ff01a28696c664337ede3add1f14f26d8dc53c38c2beadb8`.
- Serial log SHA256: `e733ebb0f9556ae6fb6c9c994eaee55835007f926e1ef1fb16e4d27dce310404`.
- Command: one open, 2-second passive capture, one hello, 8-second stability window, finally close. Pre/post process and lsof checks were clear; cleanup and serial close passed.
- No `ESP-ROM`, `rst`, or `USB_UART_CHIP_RESET` appeared during this monitor. Existing buffer text (Adapter ready, Developer Mode enabled, ESPocket started, SNTP timestamp) is not new reset evidence.
- TX used request_id `161708161499137`; RX returned `@ESPTEST {version:1,request_id:0,ok:false,error_code:bad_request}`. Client ignored the mismatched ID and timed out, so `hello_image` remained null. Firmware source accepts uint64 request IDs and host JSON parses correctly; root cause is unresolved. Reproducible direction is device firmware/client frame or parser compatibility.
- No reset/settings/data write command was issued. No physical or product acceptance is claimed.

Lease `espocket-s3-a0f262e30b68` remains in recovery with both failed attempts retained. Next step is offline protocol reproduction and a fixed diagnostic repair task; do not retry the device without a new evidence-based task.

- `monitor-result.json` SHA256: `d507ce856bc8f42461e2f94c83c10219e9e993128078c228be312ac63be308c3`.
- Device line's current blocker is the reproducible hello `bad_request`/timeout and recovery cleanup contract; it is no longer an absolute ban on ordinary reconnection. Both authorized attempts remain failed and cleaned, but device recovery/final release is not passed.

Next executable action is now an offline wire-contract reproduction in the existing Device Lab chat (no serial access or new device attempt): replay TX request_id `161708161499137` and RX request_id `0`/`bad_request`, compare the host framing with `firmware/components/espocket_test_adapter/src/test_protocol.cpp`, and save an immutable report. Device operation remains held because the lease is recovery; release/recover requires the existing device contract and is not inferred from cleanup alone.

Offline protocol reproduction (Device Lab, no serial access) established: captured requests and large request IDs round-trip through the real C++ parser, including `UINT64_MAX`; truncated JSON or two JSON documents concatenated on one line reproduce `request_id: 0 / bad_request` and client timeout. This explains the client timeout presentation, but does not prove the device received truncated/concatenated bytes; root cause remains unconfirmed. The next report must preserve the fixed TX/RX fixtures and exact parser comparison.
