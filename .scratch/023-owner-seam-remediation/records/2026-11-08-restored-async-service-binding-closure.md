# 023/04 — restored accepted async service-binding closure (2026-11-08)

## Corrected provenance

Correction `TECH-LEAD-023-PROVENANCE-CORRECTION-20261108-46` identifies the
authoritative source as the main checkout ticket/spec and the accepted cumulative
`ad270fca5c48818e2ca6a1da05519e822ee2c8aa`, rather than raw generated
`managed_components`. The main ticket explicitly records user approval
`approve-chat-async-service-start-20261102-01`, accepted formal source check
`check-a5a13030bd75437182f02d4f014ed247`, serial integration `3e774f4`, and the
later `cb33aa3ff422550b857defa31164a182f6dccc06` combination.

The approved contract adds `brookesia.start_service_async(name, timeout_ms)`,
preserves synchronous `start_service`, and limits initial acquisition to Chat's
Device, AgentManager, and AudioPlayback services. A serial provider lane owns
real bind and final stop. App registration epoch revokes completion eligibility
on exit, timeout, unregister, and reuse; late real bindings are released. The
worker does not enter QuickJS or destroy bindings under the Host Bridge mutex.

The earlier 2026-11-08 raw-snapshot blocker was an incorrect provenance conclusion.
Commit `67cf547` recorded it and `c03f696` explicitly reverted it. This correction
preserves the historical evidence without changing the main ticket's accepted
implementation or claiming its remaining acceptance conditions passed.
The [original successor record](2026-11-08-host-successor-service-binding-blocker.md)
now points here as superseded evidence.

## Restored source mapping

| accepted source | restored commit | content |
| --- | --- | --- |
| `1394b97` | `627eda7` | Core patch 030, required before patch 031 |
| `8652091` | `bdbbeff` | patch 031, Chat acquisition flow, real async lifecycle fixture |
| `cc15c1e` | `c682fd2` | actual Core deinit and late cleanup proof |
| `09daa10` | `bed51f6` | synchronous record initializer and synchronized manifest hashes |
| `978f22d` (in `cb33aa3`) | `70a465a` | real Core startup diagnostic fixture |
| `8652091` reference fixture | `a67193d` | missing real-owner fixture inputs |
| `84e0294` helper | `bfbb458` | missing pinned Host crypto preparation helper |

The independent successor worktree is
`/private/tmp/espocket-023-async-closure-20261108`, branch
`codex/023-async-closure-20261108`, based on fixed `bfbb458`. The same accepted
crypto lock and `ad270fc` phased-start fixture are restored here as missing
transitive test inputs. No lock value or test assertion was weakened.

## Input closure

Fifteen raw component directories were copied read-only from the main checkout's
generated inputs. `real_owner_lifecycle/input_preparation.py` verifies each
component hash, CHECKSUMS identity, and complete raw file inventory. The async
fixture adds locked Device, AudioPlayback, SNTP, and AgentManager identities.
The fixed crypto/packager cache was copied from
`/private/tmp/espocket-current-same-object-execution-20261104/firmware/build/host-crypto`
and passed the exact `verify_prepared` inventory, including the versioned lock.

The native driver freezes raw inputs, patch directories, prepared sources,
fixture/reference inputs, crypto, commands, logs, and complete production TU
commands before running; it verifies them again after execution.
The restored reference fixture's boundary is described in its
[README](../../../firmware/test/host/fixtures/real_owner_lifecycle/README.md).

## Validation and remaining frontier

The accepted patch 030 requires `gui_action_instance` in the private phased-start
fixture. The first restored-tree run failed compilation because that transitive
fixture update was missing; restoring the exact `ad270fc` file fixed it without
altering production code or assertions. The ticket-scoped phased-start, Owner
boundary, and Chat startup run then passed 10 tests.

The real native proof passed: 213 production TUs, five commands with raw exit 0
(configure, compiler identity, complete fixture syntax, native build, native run).
The unittest completed one test in 321.632 seconds, with no skip. Its immutable
report is
`/var/folders/f_/4wr7x8bj0071ppb30w4nmh600000gn/T/espocket-async-service-binding-1nl9i1g8/report.json`,
SHA-256 `df1296bc672de91516dc6b0e7114a8c13790e043da9c6a401e6586c4a282e3ce`.
Native log `04.log` SHA-256 is
`fcd4214328b6534f324f2ab7259823eb99e0264ff7de33bc7035dd2ee69e9481`;
binary SHA-256 is
`ef591e7b55a5cea8b318133b3560c0e4105135a18f2a42bf98a70e8513667b3d`.
`inputs_after_verified=true` confirms the frozen input sets were unchanged.

The real matrix passed epoch revoke/reuse, timeout, dependency unwind, shared
references, bounded deinit, each real provider's injected 500 ms cold start,
partial HAL failure, actual Owner/QuickJS Promise delivery, and actual Core
deinit with late serial-lane cleanup. These are current results from the restored
sources, not reuse of the accepted historical green result.

Markdown check exit 1 is preserved in
`/private/tmp/espocket-023-closure-markdown.log`: baseline missing managed-component
links, absent effort 039/040 indexing, and pre-existing orphan records remain.
The required unified `python3 scripts/check.py` is being captured separately in
`/private/tmp/espocket-023-closure-unified.log`; it cannot be represented by the
targeted proof above. Complete current combination checks, applicable production
build, device response, all three 250 ms measurements, and physical acceptance
remain separate requirements. No device, serial, or cloud CI operation is part
of this successor; cloud CI remains user-disabled.
