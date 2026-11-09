# 2026-10-25 039/12 host dependency preparation repair and recheck

本轮沿 `premature-finish-action-required-20261024-01` 处理组合检查失败，不把可准备的依赖归为外部等待。

## 修复输入

- `8558e71821b727999bd3ccc427552520451421e4`：`scripts/firmware/prepare_host_dependencies.py` 移除锁定文件中不存在的 `espressif/brookesia_app_settings` registry 请求；产品 Settings 源位于 `firmware/components/espocket_settings`，其余 13 个 registry 组件继续从 `dependencies.lock` 下载并校验 hash。
- `ad53ad2`：`firmware/test/host/test_product_theme.py` 优先使用产品自有 Settings 源，保留旧 managed checkout 的兼容路径；不生成占位组件、不修改 lock。
- 两个修复已串行接入 039/12 组合线，当前组合 commit 为 `9e917c965588ec8023eaa2c4973587af5069740a`。

## 新 attempt

普通沙箱创建快照失败的 attempt `check-1bea28dfe7ac48c28872bacee0ac03ea` 已保留；使用受控提升权限运行精确快照 attempt `check-9932d3136dac4cc2ad03dd0cbf9fa3cb`，确认原脚本首项 `StopIteration`。修复后再运行 `check-3fdb8086e6de4e8fbcdafc83ad23bf86`：

- 锁定依赖准备成功，13 项输出 `Host dependency ready`，hash 校验入口实际执行。
- `test_product_theme.py` 8/8 通过；监督测试、语法检查、diff check 通过。
- 完整 `scripts/check.py` 仍失败：Markdown 的既有 generated/managed 目标缺失；host tests 仍读取未列入准备脚本的锁定组件（Agent Manager、Runtime Manager、NES、ESP-SR、Xiaozhi 等），共 32 个依赖读取错误/1 个失败。

下一步是补齐准备脚本中已在 `dependencies.lock` 存在且由 host tests 实际读取的组件，重新创建新的精确 attempt；保留全部旧失败及日志。设备 operation `operation-132028f47b84476b850bc4820c779c76` 仍处于 recovery lease，未释放或重刷旧候选 `150d9b5fa`。039/12 heartbeat acceptance、独立审查和 PR 交付仍未完成。

后续扩展修复 `a3e65e2bcedcf85fd0a1ac2144a1e19232b35047` 已接入组合线（当前 `cdf4bde493b12c02c885052d61130672d4614c18`），将准备清单从 13 扩展到 dependencies.lock 中实际存在的 26 个组件，并明确不加入锁定文件不存在的 `espressif/esp-sr`。新增清单已通过 AST 与 lock 逐项核对（26/26，missing=[]）；下一次精确快照会重新运行 Component Manager 下载/hash。esp-sr 相关 host 用例在合法 lock/candidate 输入出现前保持具体 blocker。

`check-63036a4a97104cbe8cf95e4cc654097f` 的 26 项准备和全部组件测试继续通过；完整 host 仅剩 `test_srmodel_empty_partition` 读取 `espressif__esp-sr`，该组件不在 `dependencies.lock`，因此保持 blocker。Markdown 仅报告历史 Settings managed 路径和 `gen_bmgr_codes` 生成目录缺失，下一步分别修正文档输入与在精确快照按 Firmware README 运行 Board Manager 生成。

设备现场复核：`device status` 显示 `espocket-s3-a0f262e30b68` 仍为 recovery、旧候选 `150d9b5fa`、restore 未成功；受管 manager pid/pgid 已通过提升权限 `ps` 核对不存在。未手工释放 lease、未重刷旧候选，也未向退役 Device Lab 聊天派工；恢复入口仍需新的受管 restore attempt 成功证据。

## 2026-10-25T02:45+08:00 follow-up

Worker commit `c2fc8008830888a73c0f86b1d01b25ba9f41f90f` was cherry-picked into `/private/tmp/espocket-039-12-independent-supervision` as `c400225`. It adds the locked `espressif/brookesia_hal_boards` dependency and repairs historical Settings links. The remaining docs check failure is limited to generated `firmware/components/gen_bmgr_codes`; generation requires ESP-IDF 6.0.1 `idf.py -C firmware gen-bmgr-config` and cannot be fabricated on this host because `idf.py`/`IDF_PATH` are absent. The `espressif/esp-sr` host test remains a separate lock-input blocker.

Exact worktree follow-up: lock preparation succeeded for all 26 components including `brookesia_hal_boards`; Markdown check now reports only the two generated `gen_bmgr_codes` links. Host discovery ran 255 tests in 254.539s and failed one test because `firmware/managed_components/espressif__esp-sr/src/model_path.c` is absent; `espressif/esp-sr` is not in `firmware/dependencies.lock`, so this remains an explicit repository input blocker.

Candidate recovery note: fixed candidate thread-resource commit `f3bb65ce95242b479cb80d355614d638e6bc935b` is available from the candidate worker. It must be used as the source for any new candidate build; the occupied recovery device remains on legacy candidate `150d9b5fa` and must not be reflashed.

## 2026-10-25T04:00+08:00 delegated recovery follow-up

The previously reported "no ESP-IDF" diagnosis was corrected. The installed toolchain is present at `/Users/jiyu/.espressif/v6.0.1/esp-idf`; `source export.sh` provides ESP-IDF v6.0.1, Python 3.14.5, and the cross-toolchain PATH. In the exact worktree, committed Chat and Settings assets were restored (`5685137`, `9736531` resource portions), `idf.py reconfigure` passed resource integrity, and `idf.py -C firmware gen-bmgr-config -b esp32_s3_touch_amoled_1_75c` generated `firmware/components/gen_bmgr_codes` successfully. Markdown check passed (532 files).

Immutable check attempts:
- `check-365a06538d3b4e579ec2145edb08a544`: source preparation was omitted from the snapshot; failed on missing managed components.
- `check-ee81e81f842249d0b8b7b1a3d41da3ef`: preparation ran, but reconfigure lacked `ESP_IDF_VERSION`/toolchain environment; host tests then failed on missing `esp-sr` and node.
- `check-a64db85289c846c2891dc438795aa1c9`: added version/node environment; reconfigure still lacked the complete exported toolchain PATH, and generated command could not load the extension.
- `check-288b924718d444aa8be09d98ce2e162f`: complete exported PATH and `ESP_IDF_VERSION=6.0` were supplied. Preparation, reconfigure, generation and unified checks executed; final check remained failed with cross-toolchain/host compilation mismatches and the explicit missing `espressif/esp-sr` input. The immutable runner then reported source worktree cleanliness after generated inputs, which is an integration-runner cleanup constraint rather than a product result.

No PASS or PR is claimed. Device lease and legacy candidate remain untouched.

## 2026-10-25T04:05+08:00 sixth bounded recovery

Received `premature-finish-action-required-20261024-01` sixth bounded recovery from Tech Lead. Dispatched two independent native work packages: a Reviewer for delivery `delivery-c37a18aa62cb48baa37bc7fc2e282276` / commit `51d7b196e71417535c64ebeb3f9db2b85054ba55`, and an environment/preflight worker to reconcile the 039/12 check lineage and make the host/cross-toolchain preparation reusable. Device operation remains untouched. Existing `check-9932d3136dac4cc2ad03dd0cbf9fa3cb` remains the control-linked failed check; newer `target_kind=integration` attempts are recorded as separate targets until formally reconciled.

## 2026-10-25T04:12+08:00 019/01 reviewer evidence

Native reviewer completed delivery review for `delivery-c37a18aa62cb48baa37bc7fc2e282276` / `51d7b196e71417535c64ebeb3f9db2b85054ba55`. The delivery is docs-only and the evidence record is credible. Three scoped seam scripts exited 0; the Core host check failed before behavior execution with locked source inventory/hash mismatch. No firmware, device, or PR acceptance is implied. Formal `integration accept` was correctly rejected because acceptance requires a successful independent check; delivery remains reviewed-with-blockers and the original ticket stays open. Independent attempt `check-868bceabe6db4a2895f21ff93b6e707c` preserves this result.

## 2026-10-25T04:20+08:00 environment worker handoff

Environment worker delivered commit `a9141fed5dd6d8b4a35fa7859871cb4b3b8c4d5c` on `/private/tmp/espocket-039-12-independent-supervision`. `scripts/check.py` now detects an active ESP-IDF cross compiler, falls back to host `/usr/bin/clang`/`clang++`, and removes ESP-IDF tool directories/components from host-test PATH. Narrow evidence: after `source export.sh`, `host_environment()` reported host CC/CXX and no cross paths; a C++23 `std::thread` compile/link probe passed; `py_compile` and `git diff --check` passed. This is a new source commit; it is not silently conflated with old `check-9932d...` or isolated integration attempts. `esp-sr` remains a separate unlocked-input blocker.

## 2026-10-25T04:25+08:00 seventh bounded recovery

Received seventh bounded recovery `premature-finish-action-required-20261024-01`. Control plan now tracks `check-868bceabe6db4a2895f21ff93b6e707c` against the 019/01 delivery, while retaining the older 039/12 `check-9932...` lineage separately. Re-dispatched the environment worker to fix bare command-name compiler resolution in `host_environment()` (target absolute path, target basename, valid host values, and final executable checks), and re-dispatched the Reviewer to continue locked Core preparation/review for 019/01. The supplied `host-preflight-compiler-resolution-20261025-01` evidence is accepted as the new repair scope; no lock/test deletion or device action is authorized.

## 2026-10-25T04:35+08:00 compiler-resolution repair fixed

Environment worker fixed bare compiler resolution in commit `81a632ffab89795f0543d041c458694149495d65` (based on `a9141fe`/`e7fa620`). `_host_tool` now resolves command names before classifying ESP-IDF tools, covering bare/absolute xtensa and riscv targets, PATH-resolved esp-clang, and valid host commands. Added `scripts/agents/tests/test_host_compiler_preflight.py`; 3/3 tests, py_compile, and diff-check passed, including real `source export.sh` target fallback. This commit requires a new formal integration delivery and lineage-bound recheck; no old attempt is reclassified.

## 2026-10-24T21:05Z — formal delivery and independent recheck

The verified host-preflight worker commit was admitted through a fresh isolated claim because the prior 039/12 claims were stale/released and their scopes did not include `scripts/check.py`. Claim `claim-c3fcf5757ce9485d9ccb6b94b1bbb433` used baseline `a9141fed5dd6d8b4a35fa7859871cb4b3b8c4d5c`, branch `feature/039-12-host-preflight-delivery`, and `/private/tmp/espocket-039-12-host-preflight-delivery`; it was released as delivered after the worker was confirmed stopped.

- Delivery: `delivery-080431fb50104c4e81d2a0dd2633d273`
- Fixed commit: `81a632ffab89795f0543d041c458694149495d65`
- Declared owner checks: focused compiler preflight unittest 3/3 PASS, `py_compile` PASS, clean-worktree `git diff --check` PASS.
- Independent check: `check-8b1ad2eb0b944e83a604ed107e334703`, checker `orchestrator-independent-host-preflight-review-v2`, exact delivery/tree recorded in `.agent-runtime/records/check/check-8b1ad2eb0b944e83a604ed107e334703.json`.
- Independent results: focused test, syntax, and diff checks PASS; unified `python3 scripts/check.py` ran 232 tests and failed (1 failure, 123 errors, 2 skipped), with retained managed-component source inventory/hash mismatches and missing generated/managed sources. This is a real blocker for complete acceptance and does not invalidate the focused host-preflight fix.
- First independent attempt `check-006a68711d994a1aa21570bf43cc87fd` remains a tooling permission failure (Git worktree creation), superseded by the successful controlled retry; it is not treated as a code result.

Next step: inspect the retained unified-check dependency/source-inventory failures and create a new check only after a concrete environment or source-lock repair; preserve `check-9932...`, `check-868...`, and all earlier lineage separately.

## 2026-10-25T05:38+08:00 — prepared independent attempt

Prepared retry `check-371bbde4b5eb493284e4b17273016b81` was run against delivery `delivery-080431fb50104c4e81d2a0dd2633d273` in a fresh detached snapshot. The command package included, in order:

1. `/Users/jiyu/.espressif/tools/python/v6.0.1/venv/bin/python scripts/firmware/prepare_host_dependencies.py`
2. the same Python with `/Users/jiyu/.espressif/v6.0.1/esp-idf/tools/idf.py -C firmware reconfigure`
3. the same Python with `idf.py -C firmware gen-bmgr-config -b esp32_s3_touch_amoled_1_75c`
4. all delivery required commands, then `python3 scripts/check.py`.

Preparation command 1 exited 0. Reconfigure exited 2 because the snapshot environment did not include the exported ESP-IDF toolchain PATH (`xtensa-esp32s3-elf-gcc/g++` were unresolved); generation then exited 2 because the extension was unavailable after reconfigure failed. Focused regression, py_compile and diff checks exited 0. Unified `scripts/check.py` ran 255 tests in 272.916s and failed with one `esp-sr` managed-source error plus the patched-build reconfigure failure; no PASS inferred. The next attempt must include the complete exported IDF PATH in the actual execution environment, not only metadata.

## 2026-10-25T05:50+08:00 — prepared retry with complete IDF PATH

Attempt `check-0b24627705c94673825db277eff266f7` repeated the same command package with the full exported ESP-IDF PATH. Preparation succeeded: dependency preparation, `idf.py reconfigure`, and `gen-bmgr-config -b esp32_s3_touch_amoled_1_75c` all exited 0. Focused regression, py_compile and diff checks also exited 0.

The unified check ran 255 tests and failed with two actionable environment inputs: Node was absent from the execution PATH in the snapshot, and `espressif/esp-sr` was not materialized in the locked managed components. The runner then rejected the snapshot as dirty because IDF reconfigure changed tracked `firmware/dependencies.lock` only at `target: esp32 -> target: esp32s3`; generated directories are ignored. The next prepared attempt adds Node's installed bin directory to PATH and restores that generated target-only lock edit inside the disposable snapshot before required checks. It does not alter the committed lock or waive the esp-sr failure.

## 2026-10-25T06:02+08:00 — prepared retry with PATH and lock cleanup

Attempt `check-c5577ab3ad704ac4a4a3ac4d1714fe0b` validated the preparation repair: dependency preparation, IDF reconfigure, Board Manager generation, disposable `git checkout -- firmware/dependencies.lock`, focused regression, py_compile and diff checks all exited 0. The snapshot finished cleanly. Unified checks ran 255 tests in 274.040s and failed only on two remaining inputs shown in its immutable log: Node was still absent from the actual PATH (despite metadata), and `espressif/esp-sr` was missing from managed components. The next attempt adds the installed Node bin directory to the actual PATH; esp-sr remains a separate locked-input blocker.

## 2026-10-25T06:14+08:00 — prepared retry with Node PATH complete

Attempt `check-1e4ec582dc8f449ba4722b08d49dcd73` is the first clean prepared snapshot: dependency preparation, IDF reconfigure, Board Manager generation, disposable lock cleanup, Node-enabled execution, focused regression, py_compile and diff checks all exited 0. Unified checks ran 255 tests in 273.064s and now have one remaining error: `firmware/managed_components/espressif__esp-sr/src/model_path.c` is absent because `espressif/esp-sr` is not present in `firmware/dependencies.lock`. The snapshot is clean and the host compiler fix is independently exercised; this remaining lock-input failure is preserved as the blocker and no dependency is copied or lock entry fabricated.

## 2026-10-25 supplemental pin repair and integrated verification

- 原环境 worker 修复 commit `a65c99619af68f8c8b4222e5678a2948a9c29df3`：`scripts/firmware/prepare_host_dependencies.py` 从 `firmware/patches/espressif__brookesia_hal_adaptor/0.8.4/audio-candidate-dependencies.json` 严格读取 `espressif/esp-sr` 2.4.4，校验 registry component hash `e89fce9c0afe1b6782a9fbc65b5fc2ba5841ed4a39704d08414aad891ccce1a3`、patch manifest 和 source inventory；未修改 `firmware/dependencies.lock`，未复制未知目录。
- 该修复以固定 delivery `delivery-59c7e4f66bd94ea59deeb14e130bd6da` 登记，实际集成 commit 为 `f501c0c5a597078f9fdbbeca8232bf2c3c19fddc`。
- 首个新 snapshot `check-e7254d86ea5948699117e1d024dd7cbf`：准备、IDF reconfigure、Board Manager 生成和 compiler 回归通过；随后 reconfigure 清理 supplemental source，`test_srmodel_empty_partition` 报缺少 `model_path.c`，统一检查失败。该失败保留，未称通过。
- 第二个 snapshot `check-0b070ee626794378b861171cccf58ce7`：生成后再次运行固定准备入口后，source 已存在，但测试因目标编译器产生 `Exec format error`；失败保留。
- 第三个 snapshot `check-519af3df08bb4c798af0a72f59517cbf`：加入显式 host `CC=/usr/bin/clang`、`CXX=/usr/bin/clang++`，准备后回归通过，统一检查通过；delivery 独立复验 `review-f5a87a084300482f8a6efc51d493b70b` 已接受。
- 精确集成组合 `f501c0c5a597078f9fdbbeca8232bf2c3c19fddc` 的独立 unified check `check-3b7ada10819f4cccb655ef90c3c34acc` 通过：准备、IDF 生成、生成后补充 pin、host compiler、`test_srmodel_empty_partition`、py_compile、diff-check、`scripts/check.py` 全部 exit 0。无设备、部署或远端 PR 证据。
- 019/01 独立 Core 复验：在隔离 clone 使用已修复准备输入，26 个 lock 组件准备和 `test_core_initialization_cleanup` 1/1 通过；因原 delivery 固定快照无法带入修复脚本，未伪造 formal check，旧 `check-868bceabe6db4a2895f21ff93b6e707c` 保持失败。

## 2026-10-25 PR candidate correction and network diagnosis

Tech Lead independently verified that `origin/main`/default `main` is `6937a6a0e452ebcf8685fa837d734b305897b52a` and already contains the historical production fixtures, Settings fixture, `merge_locked_dependencies(audio_dependencies)` handling, and official CHECKSUMS/reference/hash validation. The earlier `feature/039-12-integrate` head `f501c0c5a597078f9fdbbeca8232bf2c3c19fddc` was based on non-ancestor `81a632f...` and is not a valid PR head for current `main`; it is retained as historical evidence only.

A fresh local clone from `origin/main` was used to prepare a corrected candidate without touching the dirty primary checkout. Commit `5248d65` on local branch `feature/039-12-pr-main` adds only the supplemental `espressif/esp-sr` preparation helper and call, preserving all main-branch fixture and reference/hash behavior. Local evidence: `python3 -m py_compile scripts/firmware/prepare_host_dependencies.py` exit 0 and `git diff --check` exit 0. Candidate body: `/tmp/espocket-03912-pr-body-main.md`.

Remote read through `scripts/github_api.py` with the authorized escalated network path succeeded: repository `JiyuShao/ESPocket-Private`, default branch `main`, push permission present, and `allow_auto_merge=false`. The prior default-sandbox `github_api.py` network failures remain retained. A new `git push origin feature/039-12-pr-main` through the escalated execution path was rejected by automatic approval review with the concrete reason that pushing potentially sensitive repository source to a remote destination lacked sufficient evidence for sensitive egress. No remote branch or PR was created; no merge was attempted. The next permitted step is to obtain an approval path for this exact branch/destination or keep the candidate local.

Device status was rechecked without mutation: `espocket-s3-a0f262e30b68` remains in recovery under operation `operation-132028f47b84476b850bc4820c779c76`, candidate `150d9b5fa`, `restore_ok=false`, `candidate_verified=false`, `physical_verified=false`; no flashing or release was attempted.

## 2026-10-25 corrected-candidate rejection

A behavior-level review of local candidate `5248d651be17e401b6cb4a286a00b4589aebcdb4` found it must be discarded. `origin/main` already calls `audio_dependencies(ROOT)`, whose metadata includes `espressif/esp-sr` 2.4.4; the existing identity merge and main preparation loop already fetch and verify that source, while production fixtures and official CHECKSUMS/reference validation remain intact. The proposed helper therefore added no necessary behavior. Its isolated runtime load also reproduced `NameError: name 'ComponentVersion' is not defined` before any network call; the earlier py_compile result did not prove runtime behavior.

No valid PR candidate remains. The local branch/clone `/private/tmp/espocket-03912-pr-main` and body `/tmp/espocket-03912-pr-body-main.md` are rejected artifacts, not deliverables. The earlier automatic-review rejection of the attempted push is retained verbatim as historical evidence; no remote branch or PR was created and no merge was attempted. No user approval is requested for push while the candidate is redundant.

Control reconciliation note: the available `.agent-runtime/supervision/20261025-0725-native.json` snapshot was an `inProgress` Orchestrator turn and `control observe` correctly rejected it as not matching the bound thread evidence. No synthetic snapshot or bind was created. Existing claims, device recovery lease, and premature-finish backoff remain unchanged.

## 2026-10-25 mechanism candidate from current main

The previous `5248d65` candidate remains rejected and was not reused. A fresh isolated clone from `origin/main=6937a6a0e452ebcf8685fa837d734b305897b52a` assembled the actual 039/12 mechanism closure: `scripts/agents/control.py`, `supervision.py`, `run.py`, `state.py`, `tracker.py`, `integration.py`, `device.py`, `overview.py`, their coordination/device/integration/control/supervision/GitHub API tests, `scripts/github_api.py`, and the required agent protocol documents. Candidate commit: `38e62147ba0e23fe1127e5e482cef32f2434e465` on local `feature/039-12-supervision-mechanism`.

Independent evidence on that exact candidate: control tests 58/58 passed; supervision tests 10/10 passed; coordination tests 20/20 passed; integration tests 32/32 passed; GitHub API tests 8/8 passed; Python compile, CLI import, and `control supervision-report` read-only behavior passed. The read-only report path returned `read_only: true` without creating a runtime journal.

The isolated Markdown check is currently blocked by the clone lacking the repository's ignored managed-component inputs and several historical documentation targets; the primary checkout's Markdown check remains 595 files passed. This is recorded as an environment/input limitation, not converted to a pass. No remote push or PR was attempted for this mechanism candidate pending complete independent closure and the existing sensitive-egress approval gate. Device recovery remains untouched.

## 2026-10-25 mechanism recovery continuation

The current 039/12 mechanism candidate is the isolated `7ccf1168825f5205a131b583f4529a02c13bbc7e` closure assembled by the existing execution line from `origin/main=6937a6a`. It includes the required control/supervision/runtime dependencies rather than only `7dea22d`'s two supervision files. Its independent CLI/import, read-only Store guard, Python compile, diff, and focused coordination/integration/control/supervision tests passed; no remote or device action occurred. Markdown verification remains limited by the candidate clone's missing generated `gen_bmgr_codes` input and historical reachability targets, while the primary checkout Markdown check passes 595 files.

The Tech Lead's newly proposed `stop_hook.py`/`.codex/hooks.json` scope is disjoint from the current mechanism candidate's owned files (`scripts/agents/control.py`, `run.py`, `state.py`, `tracker.py`, `integration.py`, `device.py`, `overview.py`, `supervision.py`, tests, and protocol docs). It may proceed independently; Orchestrator retains current control/runtime ownership and will integrate any fixed increment only after its own evidence.

## 2026-10-25 mechanism candidate closure and capacity blocker

Existing execution line produced a more complete current-main candidate at `7ccf1168825f5205a131b583f4529a02c13bbc7e` (48 files, +6510/-7), including the shared runtime/control/integration/device dependencies, supervision fixes, tests, and the relevant 039 docs/records. It passed CLI/module import, `run.py` and `control.py --help`, py_compile, diff-check, coordination 14/14, integration 30/30, control 53/53, supervision 11/11, and the read-only SQLite guard. It has not been pushed or registered as a delivery.

Registration is currently blocked by real shared capacity: operation `operation-132028f47b84476b850bc4820c779c76` owns the device recovery and operation `operation-bb61539d8f864537a040f3b3ed0c4128` owns the active 019 formal check; workers are 2/2. No forceful ledger mutation or duplicate claim was made. Once a slot is released, the required sequence remains claim -> deliver -> independent check -> accept.

The candidate's isolated Markdown check is not currently a valid pass: `origin/main` lacks the ignored managed components and the candidate lacks several 039 historical link targets and generated `gen_bmgr_codes`; exact ESP-IDF generation input is recorded by the worker. This remains an environment/input blocker, not a waived acceptance.

The 019 formal check is active under `operation-bb61539d8f864537a040f3b3ed0c4128`, target commit `b14ed2d843e715a077da33f1223e28e13d7e0fe4`, preserving old `check-868...` failure. The current stop-hook diagnostic scope is disjoint from this mechanism candidate and remains owned by Tech Lead.

## 2026-10-25 019/01 formal check result

The active 019 formal integration check completed as immutable `check-ffc08668282b4becbb714ca8f7006a60`, target commit `b14ed2d843e715a077da33f1223e28e13d7e0fe4`, snapshot tree `f121980fda74b68c8c1ecc4c2e82b89f55f15fba`, record SHA256 `f8d454a1765693b58bb2b9fdba63e58fcc3c8e2386482d9b325985a71c780cdc`. Preparation succeeded with 26 locked components and no esp-sr input. The unified command ran 255 host tests and failed on historical Markdown targets/generated `gen_bmgr_codes` plus missing managed Settings `default.json`; most suites passed. This is independent integration evidence, not acceptance of `delivery-c37a18aa62cb48baa37bc7fc2e282276`; `check-868...` remains preserved.

## 2026-10-25 Stop-hook fixed delivery received

Tech Lead delegated fixed Stop-hook delivery `517536a90a1b15536e3faf1b0afd87ef2c63a083` from isolated clone `/private/tmp/espocket-stop-hook-repair`, based on `38e62147ba0e23fe1127e5e482cef32f2434e465`. Scope is restricted to `scripts/agents/stop_hook.py`, `scripts/agents/tests/test_stop_hook.py`, `.codex/hooks.json`, and `.codex/agent-team-stop.json`; manifest and per-file hashes are recorded in `.agent-runtime/supervision/20261025-stop-hook-delivery.json`.

The delegated evidence reports the 14-item Stop regression passing on the fixed base. The three failures under `7ccf116` remain retained because that candidate drops the project contract that ready-for-agent is authorization and lacks the idle/blocked exit behavior; no PASS is inferred for that combination. Independent review has been re-engaged to verify the Stop delivery together with the retained primary ready entry and durable supervision before any integration or automatic PR action. Host `hooks/list` remains `enabled=true` with `trustStatus=untrusted`; no trust bypass or real host continuation is claimed. Device recovery lease remains untouched.

## 2026-10-25 Stop-hook independent review

Reviewer verified fixed delivery `517536a90a1b15536e3faf1b0afd87ef2c63a083` against base `38e62147ba0e23fe1127e5e482cef32f2434e465`: exactly four files, `git diff --check` passed, Stop regression 14/14, control 58/58, supervision 10/10, and py_compile passed. File hashes match `.agent-runtime/supervision/20261025-stop-hook-delivery.json`. The 7ccf116 three-failure evidence remains retained. Combination primary ready authorization and durable supervision are present in the fixed base. Native host continuation remains unverified because hooks discovery is enabled but `trustStatus=untrusted`; no trust bypass or PASS is claimed.

## 2026-10-25 trusted Stop hook host evidence

Tech Lead supplied fresh native `/hooks/list` evidence at `.agent-runtime/supervision/20261025-stop-hook-trusted-host-list.json`: project Stop hook is enabled and `trustStatus=trusted`, with current hash `sha256:9f39a4f17fa687aa7376d1c5f78108be971aad94c0a45b047242a71d21b0fb48`. The prior untrusted observation is superseded for current status. Real Stop-to-continuation behavior still requires an execution trace; this trust record alone is not runtime continuation evidence. Offline integration and repair actions continue independently.

## 2026-10-25 execution-cycle SOP pointer

Tech Lead delivered `docs/agents/execution-cycle.md` as an operation-only SOP. Orchestrator now owns the pointer updates: `docs/agents/team.md` links the SOP beside control/039/08 and states the plan→tool→result→follow-up→exit loop; `docs/agents/coordinator.md` makes the SOP mandatory on start/recovery and preserves the single queue/Owner constraint. The SOP file itself was not modified.

## 2026-10-25 ready auto-admission integration attempt

Integrator applied the two-file patch in `/private/tmp/espocket-039-12-mechanism-candidate` and verified scoped tests (`test_control` 55/55), py_compile, and diff check. A real claim attempt for 039/08 was rejected because its dependency 039/07 remains `ready-for-agent`; no claim, delivery, check, review, or commit was registered. This is retained as the current legal dependency blocker. The candidate is not treated as accepted delivery.

## 2026-10-25 SOP/skill boundary review and failure follow-up

Reviewer verified the four-file installed skill patch against its manifest: exact hashes, no backend/ledger/Owner/scheduler changes, and alignment with `execution-cycle.md` plus team/coordinator pointers. Conditions retained for 039/12: project REST PR rules override generic draft wording; fixture tests do not prove active-turn/after-turn wake; current primary ready + durable supervision still needs a real independent round. The prior reviewer note mentioning `trustStatus=untrusted` is superseded by the newer trusted host-list evidence recorded above.

The concrete 019/01 follow-up diagnosed `check-868...` as missing generated/ignored `firmware/managed_components` in the fixed snapshot, causing source inventory mismatch before behavior execution. A new disposable snapshot and approved locked-component preparation are now the next recovery action; the failed attempt remains immutable.

Patch artifact record: [agent-team skill repair](2026-10-25-agent-team-skill-repair.md).

## 2026-10-25 formal 019 retry attempts

Registered immutable checks `check-a4ab3d7f0b5045759f2de4d7b87e4f6e` and `check-a1ab1bb4fd21498ba14bac4885dd1f0b` failed at disposable worktree creation/permission and retained the source inventory blocker. A prepared-command retry `check-07b22cec49274167835c9595729bbe52` failed because the target commit's preparation script could not resolve the locked dependency; an external fixed-preparation retry `check-de8670f5c88340458b32b9621a6ed04a` reproduced the same `StopIteration` before behavior execution. All attempts and logs remain immutable. The next safe action is to create a fixed candidate/check input whose preparation code and locked dependency solution are ancestry-compatible; no manifest or lock bypass is allowed.

## 2026-10-25 019/01 fixed preparation check passed

Registered check `check-3bfb60a7e1664d0b98313f2cb0ca8b5d` for delivery `delivery-c37a18aa62cb48baa37bc7fc2e282276`. The disposable snapshot overlaid the verified preparation script, materialized locked components, ran the three targeted cleanup tests plus `firmware.test.host.test_core_initialization_cleanup` (all passed), then removed generated sources and restored the tracked preparation script. Check record SHA256: `6c4d2825ed7371dc97f8b9c414761c70fca39a3c226756e7c1a28bbbd94570ef`. Earlier failed attempts remain immutable.

## 2026-10-25 019/01 acceptance and integration outcome

Corrected check `check-f8cb582575ba4998b141292de3eaf7f8` was independently accepted as focused host evidence by review `review-c1e3a4c6621a4d0aab9aeabb2a812509` (record SHA `6259f3ca7e2b178b0b78650750e8b56e3468994d3d834fac08572e0e8282ce45`). Full scripts/check.py, device and remaining ticket acceptance remain open.

A legal serial integration claim `claim-2ab53205197e405897d7b7e983c4fcd1` was admitted and integration `integration-e99f239130ef45ec9a21c11f493db919` attempted. It failed before merge because the delivery commit was already HEAD in the linked worktree and Git could not lock ORIG_HEAD (`Operation not permitted`). The claim was released with result failed and the exact blocker; no unchanged retry or main checkout mutation was performed.
