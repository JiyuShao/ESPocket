# Boost generated-layout repair and locked raw-input audit

Date: 2026-11-08

## Scope and cause

Parent coordination authorized this independent baseline repair from
`d8a96654092e7ec677875357f1437ee772ba6ad1` in
`/private/tmp/espocket-boost-raw-layout-20261108`, branch
`codex/boost-raw-layout-20261108`. No main or integration checkout/index was changed.

`test_repository_layout` reproduced 4 tests with 1 failure: exactly 375 paths under
`firmware/managed_components/espressif__esp-boost` were tracked by commit
`5e47cdf2ab21f3a8bd7738e6623602a3bc90efe7`. The test deliberately rejects all
versioned `managed_components/` material. This agrees with the generated-directory
contract and existing ignore rule in [Firmware README](../../../firmware/README.md).
The [earlier include-closure record](2026-11-08-esp-boost-json-closure.md) remains
historical byte-provenance evidence; tracking that subset was the layout defect.

The repair uses `git rm --cached` only for those 375 paths. All 10,640 raw component
files remain physically present in the independent worktree as ignored input.
No product source, source lock, patch, manifest, build entry point, or test changed.
When applying the commit to another checkout, materialize its complete ignored raw
component before tests; deleting Git entries alone does not prepare host inputs.

## Complete source and subset provenance

The source was read without modification from
`/Users/jiyu/Code/personal/@projects/ESPocket/firmware/managed_components/espressif__esp-boost`.
Before cancelling tracking, every raw file matched the complete `source_files`
inventory in [the canonical manifest](../../../firmware/patches/espressif__esp-boost/0.6.0/manifest.json).
Every tracked subset file matched both that manifest and the complete raw cache,
including SHA-256 and byte count. The subset contains no unique source bytes.

| Identity or size | Value |
| --- | --- |
| Component/version | `espressif__esp-boost` / `0.6.0` |
| Upstream source commit | `e5a6e838f888e8d14d85ecc2bd1b7768055021bb` |
| Registry component hash | `332946a64356203e9443a3bae9cec93ef8aab6df37de2f61270c972f238f9b3f` |
| Canonical manifest SHA-256 | `7a3887641577152aa8d73c4d3a8296ecee7a6ffbcc2d1262aea811eb0954b1a3` |
| CHECKSUMS SHA-256 | `3b8ba5da5e6acf47ca5e40d95ab7cabf8651e42836b2162da0d8fdcdecae2297` |
| Complete component | 10,640 files / 104,279,707 file bytes / 126,852 KiB allocated |
| Tracked subset | 375 files / 2,907,727 file bytes |

IDF Component Manager `3.0.3`, using the existing IDF Python 3.11 environment,
also validated the registry hash marker and full CHECKSUMS directory contents.
No download, package installation, or change to the canonical identity was needed.

The per-file SHA-256/bytes/source-path ledger is the local artifact
`/private/tmp/espocket-boost-raw-audit-20261108.json` (3,818,848 bytes), SHA-256
`ff300d48e2dc798b330d14cd5d88a69e2a40f7016066c9b835b9d8bbfcc70a00`.
It contains all 10,640 raw entries and the 375-entry tracked subset with its origin
commit. Raw ledgers and logs stay outside versioned records.

## Exact staging and targeted results

After copying the complete component into this worktree, both source and
destination inventories still exactly matched the canonical manifest. The
production `prepare_patched_component.prepare` then staged a separate component
at `/private/tmp/espocket-boost-canonical-stage-20261108`. All file names were
preserved; only the declared `src/boost/asio/detail/posix_event.hpp` patch changed
bytes. The original ignored raw inventory remained unchanged afterward.

The existing targeted command, with `PYTHONPATH=firmware/test/host`, was
`python3 -B -m unittest -v test_repository_layout test_patched_component test_patched_firmware_stage test_asio_esp_wait_clock`:
49 tests passed, 0 skip, in 8.281 seconds. Layout is now green without weakening
its generated-material rule. The Asio test exercises the real upstream timed wait
as RED and the canonical patched copy as GREEN.

A separate actual Clang C++23 compilation used the canonical staged `src` include
root with both `boost/json.hpp` and `boost/json/src.hpp`. Its binary parsed and
serialized a JSON object and checked the array length. Compile and execution each
returned 0. The binary SHA-256 is
`995597bd43635bf90d04a980680382a1f028929c0985746d4ef5c52c41261bf4`.

| Local artifact | SHA-256 |
| --- | --- |
| `/private/tmp/espocket-boost-layout-targeted-20261108.log` | `7cb33a10f48b539a562c44119eeedf89900922d7d23fb6bd9839743789bbcdf3` |
| `/private/tmp/espocket-boost-layout-targeted-20261108.json` | `1cb74b4f0ab6f74ce79f96cd7d54756fbcdb6ff4589cc34b06ceb5e6c328d7db` |
| `/private/tmp/espocket-boost-canonical-stage-proof-20261108.json` | `eb2f2b5cb5ac017de664baf52c1dc9766aa1697f7adf34a4d45cfcc254572daa` |

## Next current-combination dependency preparation

A read-only audit resolved the current preparation entry point's registry lock,
audio/Store extra locks, production patch fixtures, historical Settings fixture,
and native-proof component locks. Its 81-component union is available from existing
caches: 52 components in the main checkout raw directory above, and 29 missing
audio/video components in
`/private/tmp/espocket-current-same-object-execution-20261104/firmware/managed_components`.
All 81 registry hash markers and full CHECKSUMS validations passed; all 20 applicable
canonical patch inventories and 15 native-fixture checksum identities passed.

The exact source/target directory, version/hash, file count, bytes and allocated
size for every component is in
`/private/tmp/espocket-current-combo-raw-input-plan-20261108.json`, SHA-256
`fc4fd17337f10f0cc7b6cd012b7cd973173105ab865a434a9dfdffc9aa55bd1c`.
The union contains 26,104 files / 838,414,160 file bytes / 880,840 KiB allocated
(about 860.2 MiB). There are no missing or invalid entries after using both sources.
Copies must be reverified against the fixed combination's own canonical inputs.
The existing native crypto cache is separately available at
`/private/tmp/espocket-current-same-object-execution-20261104/firmware/build/host-crypto`
(71,684 KiB); it is not raw vendor source and still needs its normal verification.

No complete SDK or raw union was copied by this worker. The isolated worktree,
complete Boost raw, one staged component, ledger and test artifacts together stay
below 320 MiB newly allocated. Tasks ran sequentially with no parallel compile;
the largest measured child RSS was 225,574,912 bytes, below 512 MiB. The input audit
used at most 137,854,976 bytes RSS.

Per the parent's explicit instruction, this worker did not rerun the large unified
check. The full current-combination gate belongs to the parent after its fixed
snapshot and complete ignored inputs are prepared; that full gate and independent
review are not represented by these targeted results. No production build, device,
serial connection, cloud CI, physical measurement or Weather acceptance was run.

The required `python3 scripts/docs/check.py --markdown` returned 1 at the pre-existing
missing `.scratch/039-parallel-delivery/spec.md` before completing the tracker
check. Log: `/private/tmp/espocket-boost-layout-markdown-20261108.log`, SHA-256
`596668905df24b8f11c5b240fb786708a613432a52eaebf22b2ca4ddef2319fe`.
This worker leaves that separate baseline closure to its assigned owner. Direct
link and inbound-discoverability checks for the three changed Markdown documents
passed, as did `git diff --check`.
