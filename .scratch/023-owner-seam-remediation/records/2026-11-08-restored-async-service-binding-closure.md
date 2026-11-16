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
`/private/tmp/espocket-023-closure-markdown-final.log`, SHA-256
`49167ea9a0002ba6c6e19840cb1dd7454692824cfb95f6ad4f21825053337230`:
baseline missing managed-component links, absent effort 039/040 indexing, and
pre-existing orphan records remain. No failure names the new corrected record.

## Unified check terminal result and minimum recovery

The required `python3 scripts/check.py` ran once to terminal exit 1 in this
independent worktree. This was a broader diagnostic run, not a formal current
parent integration gate. Its complete original log is
`/private/tmp/espocket-023-closure-unified.log`, SHA-256
`4389d177fd4949f679a1d85fc5fcd165f4d334a3ae0502f7f8c1d2ccf957a6c0`.
It ran 394 tests across the suites. The Host suite ran 237 tests in 347.332 s and
reported 2 failures, 60 errors, and 2 skips. Other failing suites were HID (2
errors), System (1 error, 1 skip), Shell (7 errors), and Weather (4 errors).
The 76 error/failure entries are also captured in
`/private/tmp/espocket-023-closure-failures.json`.

The async native proof inside this unified command passed again after a fresh
213-TU build and unchanged input verification. Its separate immutable report is
`/var/folders/f_/4wr7x8bj0071ppb30w4nmh600000gn/T/espocket-async-service-binding-d6fsfhic/report.json`,
SHA-256 `f6e4283aedf53f6ffff0cb79854f28c8a5822799b41db7513536ade6d1136ba5`.
That result does not turn the complete command green.

The next recovery must distinguish these concrete causes:

- Missing raw locked components: only the 15-component async closure was
  materialized. HAL adaptor, GUI LVGL, LVGL, Display, HTTP, NES, board manager,
  speech model, Store, Settings, XiaoZhi, and decoder inputs were absent. Copy
  their exact raw source from a verified cache into the isolated environment and
  verify the existing manifests before rechecking. Do not change locks. The NES
  expected-red assertion also failed because its header was absent, rather than
  because the intended compile-time assertion was reached.
- Missing versioned fixture inputs: Weather's `test_app.cpp`,
  `test_city_refresh.cpp`, and `test_source.cpp` are absent from this baseline;
  the real startup diagnostic also needs its accepted
  `real_core_init_allocation/inputs.lock.json` fixture. Restore their accepted
  source closure before considering those tests executable.
- Real baseline mismatches needing separate source repair: Weather's parser test
  calls a two-argument `build()` with three arguments. The repository-layout test
  rejects 375 already tracked `firmware/managed_components/espressif__esp-boost`
  files. Neither finding is solved by merely copying ignored dependencies.
- Documentation baseline: materialize required source links, then reconcile the
  absent versioned effort 039/040 records/index and orphan records through their
  owning documentation work. Do not suppress those failures in the checker.

No unchanged full rerun was started. Complete checks on the parent's current
combination, applicable production build, device response, all three 250 ms
measurements, and physical acceptance remain separate requirements. No device,
serial, or cloud CI operation is part of this successor; cloud CI remains
user-disabled.
