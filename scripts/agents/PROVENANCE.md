# Security monitor provenance baseline

This directory is a provenance baseline imported from the recorded immutable successor snapshot, not a mechanism-only patch.

- Source snapshot: `/private/tmp/espocket-single-stub-backup-20261107-f31185aa/final-successor-snapshot-20261108/`
- Task scope SHA: `f31185aab0a61ad21e4386b487d7dc8c530da80060be144a21f61059357fad37`
- Device source SHA-256: `464e1047e58e2e381c285adac8076c90cfb47eaf0c495f24571ef170454ceebf`
- Runner source SHA-256: `0a6fa87d7cd3b00db6eafcdb271c2741c152778a7824b760eaf354709ade5d5c`
- Scope: the six source modules and seven tests copied under `scripts/agents/` from that snapshot.
- Prior fixes represented by this baseline: security-stage split, monitor-only query/close contract, fixed runner hash pin, fake transport test boundary, managed report/identity propagation, and cleanup/retention checks documented by the snapshot report.

The following commit will contain the current worktree successor delta (including fresh-observation admission and explicit port/Python handling). That later commit must not be described as a pure mechanism-only change; this baseline records the inherited predecessor scope explicitly.

The authoritative snapshot is the final-successor directory above. Its historical manifest was internally stale for three file entries; `provenance-manifest.json` is the corrected immutable binding used by the baseline and records the actual imported file hashes.
