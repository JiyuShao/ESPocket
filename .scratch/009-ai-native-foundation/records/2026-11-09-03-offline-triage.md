# 2026-11-09 009/03 offline triage

The current `espocket_semantics::Brightness` seam was read against the newly confirmed 03–05 contract.

Confirmed in source and focused Host tests:

- Display Service is the registered Owner (`brookesia.display`) and the adapter performs a fresh Owner read before and after an acknowledged write.
- No brightness cache is used; failed post-submit observation returns `Uncertain` and no retry is attempted.
- Existing Host coverage passes for serialization and semantic event delivery.
- Existing semantic tests cover 0–100 validation, normalization, cancellation, admission withdrawal and uncertain write/observation paths.

Open 03–05 boundary gaps:

- The internal API currently accepts `double`; the new contract requires integer percentages at the Assistant boundary. No code change is authorized in this triage record.
- The current adapter README explicitly says Assistant/App remain denied until user-goal admission is implemented; no Assistant entry is wired.
- Existing `BrightnessResult` exposes only an observed context, not a distinct requested/effective/observed triplet required by the new contract. This requires a scoped design/code decision before implementation.
- BOOT runtime input remains a documented board/source verification prerequisite; this round forbids device operations, so no hardware claim is made.

Next action: resolve the 03 trusted-entry contract and source-only BOOT mapping evidence, then prepare a bounded 04/05 implementation contract. Do not register Settings capability, touch devices, select a voice Provider, or open remote writes.
