# 2026-11-01 Device Operator hello diagnostic

## Scope and authorization

This round resumed the existing Orchestrator (`codex-01a153ef`, generation 2)
and the single recovery lease for `espocket-s3-a0f262e30b68` (lease generation
1). The one-shot authorization `force-device-once-20261101-01` was already
consumed. The historical operation
`operation-132028f47b84476b850bc4820c779c76` remains UNKNOWN and active; it was
not released or replaced.

The only permitted device work was a short hello/startup diagnostic followed by
managed recovery if hello produced no response. The old candidate `150d9b5fa`
was not used, and no erase or full-flash restore was authorized.

## Observed evidence

- Candidate app readback: `/private/tmp/espocket-force-device-20261101/attempts/boot-diagnostic-short-window/app-readback.bin`, SHA-256
  `8c0063cf1fefeb88999eee36e5273dbc9c04568841d5b1a44acd8e000093a40d`, equal
  to the fixed production candidate app.
- Short hello attempt: `device-attempt-c75f1743cd4c48c794a1d49ebbdf881c`, report
  `/private/tmp/espocket-force-device-20261101/live/hello-only-after-hard-reset.json`.
  Hard reset and chip identity read succeeded; the boot log was empty and the
  protocol contained the hello TX but no RX before the 10 second timeout.
  The managed attempt exited 1 with no write, erase, or release.
- Managed recovery monitor: `device-attempt-3dac910a729f4960809e9d2e8e67bd4a`,
  report `/private/tmp/espocket-force-device-20261101/live/recovery-monitor-after-hello-fail.json`.
  Chip ID/MAC matched, with zero writes and zero erases; the lease and UNKNOWN
  operation were retained.
- Final bounded short probe: `device-attempt-a32e8324409f4b8daa7e124e24deb834`,
  report `/private/tmp/espocket-force-device-20261101/live/hello-only-final-short-report.json`,
  report SHA-256 `9a9bcfaa64e346abb8b9939d00c26542844a99000d37eb755f1c255bec54bdd9`.
  It failed with `hello: response timeout`, a zero-byte boot log, and no writes,
  erase, or release. The required final recovery monitor was
  `device-attempt-fdb7fba1e566459d96bf0ea3f58ca671`, report
  `/private/tmp/espocket-force-device-20261101/live/recovery-monitor-final-short-report.json`,
  SHA-256 `3e80d996089e03f2e27887b0e2ee11b041aa27005ec2b25d161e85e8aa6d8972`.
  It exited 0 with matching ESP32-S3 MAC and preserved the lease and UNKNOWN
  operation.
- Current NVS baseline parses as namespace `espocket`, key `dev_mode`, value
  `1`; developer mode being disabled is therefore not an established cause.
- Device bootloader SHA-256 is
  `7d97ae08ef67a5635f4a1e43d91f350fe33586e9c9b0dddbfbc876e1ad2742af`; the
  candidate bootloader SHA-256 is
  `aac39bee804db9ffcdc60c07c0d1ca4721b239ee5f4548c6136a93afae92259d`.
  The deployment was App-only, so this is a diagnostic compatibility lead,
  not a proven root cause.
- A requested protected-write assessment was performed against the managed
  wrapper. Its rejection report is
  `/private/tmp/espocket-force-device-20261101/live/protected-write-assessment.json`.
  The wrapper only permits app/LittleFS writes at `0x60000` and `0xe60000`,
  verifies those ranges, and requires bytes below `0x60000` to remain unchanged;
  it has no authorized bootloader-at-`0x0` or partition-table-at-`0x8000`
  write/verify gate. The request was therefore rejected without
  `resume-force`, deployment, or any device write. The force authorization was
  not widened and the UNKNOWN operation remains held.

## Acceptance state and next action

App identity/readback is verified. Hello has failed with exact evidence;
automatic functionality, physical/visual acceptance, and final restore/release
remain incomplete. The current lease is still held and `candidate_verified`,
`physical_verified`, and `restore_ok` remain false. A future retry requires a
new, bounded diagnostic or an explicit repair decision; it must use the same
lease and recovery API and must not reflash the old candidate or erase data.

## Cycle exit

The separate `control plan --finish` gate was run with the original exit code
`3`; its unmodified JSON is retained at
`.agent-runtime/supervision/control-plan-finish-20261101.json` (SHA-256
`4c2a2ba1e428cff66aaf3251c304de5d049aaa64ae7ffc6578b759ab07776772`). The
remaining plan entries are historical acceptance reconciliations and the
retained device UNKNOWN/reconcile actions. They remain ledger work and do not
authorize another device write in this round.

At the final status check the device was `recovery` with `command=null`,
`observed_image=unknown`, `candidate_verified=false`, `physical_verified=false`,
and `restore_ok=false`; operation `operation-132028f47b84476b850bc4820c779c76`
remains retained. The current plan reports 37 waiting historical acceptance
entries plus the device follow/reconcile actions.

## Protected-write authorization follow-up

After the user expanded the protected-write scope, the existing managed native
runner performed a fresh preflight as
`device-attempt-26976eeba9034f2b88611d5b91b34824`. It read the current full
flash, then rejected before deployment with
`Protected bootloader/NVS/models differs from original backup` (exit 1). Report:
`/private/tmp/espocket-force-device-20261101/live/preflight-protected-attempt-report.json`,
SHA-256
`852d3a0e5fe3a8877d24cd87c2c076ebb0ea090d8a11e160e6d93344a7b7f3be`.
No `resume-force`, deploy, erase, bootloader write, App write, or hello was
performed after this rejection. The existing full-flash backup, lease and
UNKNOWN operation remain retained; the preflight mismatch requires a separate
repair decision before any protected write can be considered safe.

The stale preflight command was then reconciled through the managed recovery
monitor as `device-attempt-5bb37adfa08d459b8aad3c5b0d8a2766`, report
`/private/tmp/espocket-force-device-20261101/live/recovery-monitor-after-preflight-fail-report.json`,
SHA-256 `0cc12c6250f6b24ab0e1ee3d4c3e97c652cdb4916aee944eec3d79f614071cd9`.
It exited 0/RECORDED with matching MAC and no write, erase, restore, or
release. Final lease state is `recovery`, `command=null`, with the historical
UNKNOWN operation retained.

## Fresh-baseline substitution diagnosis

The protected preflight's fresh read was successful: `fresh-full-flash.bin`
SHA-256 `a5ddf5648c82ead77a438400efb2acd8048c7fef6ca3d509450c9e603c1c6b7c`.
Segment comparison showed the bootloader, partition table, and models match the
old managed backup; only current NVS differs (`cc88cc13a2c84e8b024017921acbbbab3ba4d572b374f35bbc4d745c37a3ccd3` versus
`939d19b8fb98bb91a690abef808f6555de0db1a45247f2f4aa8f761c0eb760e8`). The
current App/LittleFS also differ because of the prior app-only deployment.

The existing managed protocol can accept a new backup only through its immutable
backup/verify evidence and `transition_to_acceptance`, which updates the device
lease's rollback evidence. There is no read-only way to substitute the fresh
image for the old backup while leaving the ledger unchanged. Because this round
requires no ledger mutation, no new backup promotion, protected write, erase, or
restore was attempted. The fresh image remains diagnostic evidence only.

A second managed recovery observer also completed against the same stale-command
boundary as `device-attempt-18d0c0f43789403696e7a5fae94f8196`, report
`/private/tmp/espocket-force-device-20261101/live/recovery-monitor-after-deploy-stale-report.json`,
SHA-256 `f9930ee7cf07325aa87c1d50011db7c6c67cb656723fa0f60c433cd3965938ee`.
It likewise recorded matching identity, `command=null`, and no write, erase, or
release. The final protected-cycle finish JSON is
`.agent-runtime/supervision/control-plan-finish-20261101-protected-final.json`;
its original exit code remains `3` and its SHA-256 is
`4c2a2ba1e428cff66aaf3251c304de5d049aaa64ae7ffc6578b759ab07776772`.

The fresh-baseline cycle's separate finish check also returned exit code `3`;
its unmodified JSON is at
`.agent-runtime/supervision/control-plan-finish-20261101-fresh-baseline.json`
with the same SHA-256.

