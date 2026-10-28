# 039/11 Offline Protocol Reproduction — 2026-10-24

Device Lab completed the offline protocol investigation without serial access, device attempts, product code changes, or lease release/recovery.

- Immutable report: `.agent-runtime/device-lab/offline-protocol-039-11-20261024-01/report.md`, SHA256 `9f36325d909b7f9e4561f437dd655bd8676f92c3cd3e53cfcc30e4a03b7f86cf`.
- Full artifact/hash index: `.agent-runtime/device-lab/offline-protocol-039-11-20261024-01/offline-protocol-result.json`.
- Exact TX/RX fixture and source-log hash: `.agent-runtime/device-lab/offline-protocol-039-11-20261024-01/wire-fixture.json`.
- Deterministic replay: `replay_client.py --case captured` exits 1 as expected; `verify_offline.py` passes six verdicts in about 0.4 seconds.

The real C++ adapter `handle_line`/`unsigned_field`/`send_error` and BoostJSON/TestProtocol accept the captured 64-byte frame, request ID `161708161499137`, generated large IDs, and `UINT64_MAX`; the ten-case parser matrix matches expectations. Valid Python client → C++ adapter hello round-trip passes. Artificially truncated JSON or two JSON documents concatenated on one line reproduces the observed `request_id: 0`/`bad_request` and client timeout. `root_cause_confirmed=false`: the device's actual received bytes are unknown, so no truncation, concatenation, or overflow is asserted.

The client first filters by request ID, so an ID-0 parser error is ignored and manifests as timeout; matching the error ID yields an immediate `hello:bad_request`, while a matching success response passes. Recommendations: retain strict correlation, include unmatched parser errors in timeout diagnostics, add real wire-boundary regression, and fix the device-source/version identity before any further hardware run. Do not narrow IDs or mask errors with a longer timeout.

The device lease remains recovery with both failed attempts retained; no physical acceptance is claimed.

Artifact hashes: `offline-protocol-result.json` SHA256 `f32c93edc47d5f07c4fa585f12e7b4e995a23f27d2bc5dbb4c74b9455b54f875`; `wire-fixture.json` SHA256 `857a65cea43275d00c240c16261c2cbff4ce5701c19556d194d9d61fda86a6e2`.

Later authorized deployment and a distinct startup failure are recorded in [实际刷写与启动失败](2026-10-24-device-deploy-startup-failure.md). The earlier offline parser findings above remain historical evidence for the old device trace.
