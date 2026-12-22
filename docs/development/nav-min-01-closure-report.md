# NAV-MIN-01 分层证据索引与收口报告

- 关联任务：ESPO-4 / ESPO-6～ESPO-10
- 场景：`hello → Launcher/Watch Face → Native Root → Detail → Back → Root → PWR Home → release/final snapshot`
- 报告结论：`BLOCKED`
- 收口范围：离线软件证据；不包含设备启动、刷写、NVS 修改或物理验收
- 报告状态：`READY_FOR_REVIEW`

## 1. 结论摘要

ESPO-6～ESPO-9 的交付结果已经可以按同一 `NAV-MIN-01` 场景追溯，但不能把离线协议模拟或 Host fixture 升级为完整导航、真机或物理通过。

- L1 静态检查：`FAIL`（已尝试但未通过，原因是缺失受管组件/ESP-IDF 依赖等环境问题）；不能宣称全量门禁通过。
- L2 定向单元/组件与身份校验：`PASS`（仅对已运行的定向测试负责）。
- L3 Host 跨 Owner 完整链路：`BLOCKED` / `NOT_COVERED`；当前没有把 CircularShell、System、PageNavigator、HelloApp 串成 NAV-MIN-01 的完整 fixture。
- L4 协议模拟：`PASS`；五条负面路径逐项独立运行，未跳过。
- 离线入口中的 L5 synthetic-input：`NOT_RUN`；该入口不连接设备。
- L6 physical-input：`NOT_RUN`；没有触摸、GPIO、视觉或声学证据。
- ESPO-9 真机 pilot：独立执行结论为 `BLOCKED`，不是离线 JSON 的 L5 状态；设备前置条件不齐，没有创建新的设备 attempt。

因此本报告收口的是**证据边界和当前结果**，不是 NAV-MIN-01 的整机 PASS。ESPO-9 的阻断不应被成功的 L4 结果覆盖，历史失败 attempt 也不应被重用或改写。

## 2. 权威来源与 identity

| 证据 | 权威版本 | 用途 | identity 结论 |
|---|---|---|---|
| 冻结矩阵 | ESPO-6 issue 最终结果，`NAV-MIN-01` | 固定 S0–S6、六层边界和排除项 | 场景 ID 唯一；不扩大到 Brightness、Quick Settings、Back 超时、全 App、性能、在线 Store 或物理验收 |
| Host/协议实现 | ESPO-7 PR #235，`7149107e738980892e7bde5bd8b4a4ed3ea32a94`，已合入 `develop` 的 merge `154cb4d8` | 最小导航 runner、状态断言和清理语义 | ACK 不单独形成 PASS；完整 L3 跨 Owner 链仍未覆盖 |
| Product Candidate/Test Image 校验 | ESPO-8 PR #236，最终提交 `524d126d843af390fbbfe03a4ead04f01db4721c`，已合入 `develop` 的 merge `406a8627` | manifest、artifact、报告和 acceptance identity 的 fail-closed 校验 | acceptance 只允许 `product-candidate`，匹配 `candidate_manifest_sha256`、`artifact_sha256` 和 `expected_image`；Test Image 只能用于明确的诊断路径 |
| 离线 pilot | ESPO-9 PR #237，head `3aebed5e03759140569935e3aabbf450dae8f671` | 生成 NAV-MIN-01 离线分层报告 | 报告绑定 `sourceCommit`、`sourceTree.tree`、`sourceTree.statusSha256` 和唯一 `attempt`；PR 尚未作为本报告的设备证据合并 |

ESPO-8 的校验代码已经合入 `develop`，但本次没有可供 acceptance 的实际 Product Candidate、设备 inventory identity 或受管 acceptance lease。Test Image 不是 acceptance 输入；只有在独立诊断路径实际执行时才需要对应 Test Image。报告只能记录校验规则和缺失前置，不能填入虚构的 manifest/artifact hash。

## 3. 六层证据索引

| 层 | 状态 | 证据类型 | 权威命令/产物 | 可证明范围 | 当前限制 |
|---|---|---|---|---|---|
| L1 静态检查 | `FAIL` | `static` | **外部证据引用**：`python3 -B scripts/check.py`；ESPO-8/9 定向检查记录见对应 issue/PR；本轮未获全量绿证据 | 文档、链接、静态契约的已执行结果 | 缺 managed components、字体头文件和 ESP-IDF 依赖；该层不是离线 pilot JSON 的自动产物 |
| L2 单元/组件 | `PASS`（定向） | `host-unit/component` | **外部证据引用**：ESPO-7 定向 Host/navigation 37 项；ESPO-8 identity/release/device 146 项；ESPO-9 定向 33 项，均来自对应 PR/独立复审记录，不是本工作树重新生成的六层 JSON | Navigator、System、runner、identity、报告边界和负面路径的已覆盖断言 | 不是完整 `scripts/check.py`，不证明跨 Owner 调度或硬件；每条引用必须保留 PR head、命令、结果和限制 |
| L3 Host 业务链路 | `BLOCKED` | `host-business-owner-chain` | 离线入口：`python3 -B scripts/firmware/run_navigation_evidence.py --output <new-report.json>` | 仅能指出目标链路及其所需 Owner 状态断言 | 锁定 Host 依赖/完整 bridge fixture 未物化；现有 fixture 不连接 CircularShell → System → PageNavigator → HelloApp 的 NAV-MIN-01 链路，故 `coverageStatus=NOT_COVERED` |
| L4 协议模拟 | `PASS` | `protocol-simulation` | 同一离线入口；五个负面测试逐项独立执行 | ACK 不产生 Owner 转移、协议错误不重试、序号不递增、初始 `inputBusy` 拒绝、cleanup 失败仍保留 final snapshot | 受控 transport 不证明设备真的执行请求，也不证明真实屏幕、触摸或 GPIO |
| L5 真机合成输入 | `BLOCKED`（ESPO-9 pilot）/ `NOT_RUN`（本离线入口） | `synthetic-input` | **完整模板见下方**；本轮不执行 | 固件上的 Owner/Shell/App/snapshot 软件闭环（仅在真实 attempt 成功时） | 历史 recovery/diagnostic lease `preflight_ok=false`、`candidate_verified=false`、`restore_ok=false`；candidate/profile 引用已失效；离线入口只产生 `NOT_RUN` |
| L6 物理硬件验收 | `NOT_RUN` | `physical-input` / `visual` | 本轮没有设备、仪器或人工验收命令 | 无 | 没有实体触摸、PWR GPIO、显示视觉、声学、IMU 或其他物理证据；不得由 L4/L5 synthetic 结果替代 |

### L4 negative paths

离线报告的 `layers.L4.negativePaths` 必须包含以下五项；每项只有在独立命令返回码为 0、输出含 `Ran 1 test` 和 `OK`、且没有 skip 时才是 `PASS`：

| `name` | 测试 | 结果 |
|---|---|---|
| `ack_without_owner_transition` | `test_wait_times_out_when_owner_never_changes_despite_ack` | `PASS` |
| `protocol_error_no_retry` | `test_protocol_error_is_not_automatically_retried` | `PASS` |
| `nonadvancing_sequence` | `test_nonadvancing_sequence_and_invalid_boolean_fail` | `PASS` |
| `cleanup_failure` | `test_cleanup_failure_still_collects_final_snapshot` | `PASS` |
| `initial_busy_rejected` | `test_scenarios_reject_initial_busy_input_without_stimulus` | `PASS` |

## 4. ESPO-9 的 BLOCKED / NOT_RUN 边界

这里的两个状态表示不同事实，不能合并成一个“失败”或“通过”：

1. **设备 pilot：`BLOCKED`。** 已检查设备前置条件，但唯一受管 lease 是历史 recovery/diagnostic lease，候选和 profile 引用不可验证，且没有确认 Product Candidate、设备 identity、Developer Mode、expected image 和数据条件。因此没有发送测试刺激。Test Image 不属于 acceptance 前置；只有独立诊断/故障注入任务才需要它。
2. **离线报告 L5：`NOT_RUN`。** 离线入口主动不连接设备；它只能运行 L4 protocol-simulation，不能创建 L5 synthetic-input 证据。
3. **L6：`NOT_RUN`。** 本票没有实体触摸、GPIO、视觉或声学验收。
4. 本轮没有新的设备 `attempt`、串口日志、release/final snapshot、cleanup 记录或失败报告。历史 attempt 不作为当前候选证据，不复制、不覆盖、不改写。

解除设备阻断至少需要新的受管 acceptance lease、匹配 inventory/device identity、固定 Product Candidate manifest/artifact SHA、源码/batch、校准 profile/SHA、expected image、Developer Mode 和 preserve/migrate 数据条件；条件齐全后必须创建新的 attempt。Test Image 不是 acceptance 前置，仅可在明确的独立诊断/故障注入路径中使用并单独标记。

## 5. 失败 attempt 与成功重试规则

- 每次离线报告都有唯一 `attempt`；`--output` 已存在时拒绝写入，避免覆盖历史报告。
- 离线入口执行前拒绝产品源工作树 dirty，并记录 `sourceCommit`、commit tree 和 `sourceTree.statusSha256`，避免报告把 dirty 文件误归属到 HEAD。
- 已建立连接并开始执行后：设备 runner 会先保存每步 `steps`/`snapshots`，成功或失败都尝试 `release` → `finalSnapshot` → 尾部日志，并在报告中保存 `cleanup` 结果；任一清理/最终采样失败仍保持 `FAIL`。
- transport 初始化失败（例如 `serial.Serial` 打开失败）时，当前实现只能保留新建 attempt 目录中的最小 `report.json`：`status=FAIL`、`attempt`、`deviceId`、`expectedImage`、`testSuite`、`inputType=synthetic-input`、`physicalInputVerified=false`、`visualVerified=false`、`limitations`、错误类型/消息和 `cleanup="transport unavailable"`，以及已创建的空或部分 `serial.log`；此时没有 `release`、`finalSnapshot`、`steps` 或 `snapshots`，不能补写或推断这些字段。该 `FAIL` 只表示这次 native/device attempt 失败；如果它属于收口验收路径，收口 projection 另保持 `BLOCKED`，不把两个状态合并。
- 后续成功只能成为新的 attempt；不能用成功 attempt 覆盖早期失败，也不能把部分层的 PASS 拼成整轮 PASS。
- 本报告区分两类状态：`device_attempt.status=FAIL` 只代表某一次已创建 attempt 的执行/验证结果；本报告的收口 projection 仍为总体 `BLOCKED`，因为 L1/L3/L5/L6 等必要证据或前置条件未满足。两者不能互相覆盖，也不能把一次 `FAIL` 直接当作总体状态。

## 6. 报告字段、命令和产物 identity 对照

### 6.1 L1/L2 外部证据逐条记录

离线 pilot JSON 的 `layers` 由当前入口实际生成 L3–L6；L1/L2 是收口索引中的外部证据。下面每行都是一条已填值记录，包含唯一 locator；它们不是同一次离线 attempt 的自动产物。

| recordId | 层 | issue/PR 与完整 head | 完整命令 | 实际结果/测试数 | 限制 | 可定位记录 |
|---|---|---|---|---|---|---|
| `L1-236-check` | L1 | ESPO-8 / PR #236 / `524d126d843af390fbbfe03a4ead04f01db4721c` | `python3 -B scripts/check.py` | `FAIL`; 319 tests，4 failures、146 errors、7 skipped | 主要受缺失 managed components、Boost/tiny_ttf 和锁定依赖环境影响；不能宣称全量门禁通过 | Multica comment `01a22a99-146d-70b3-aaf2-23953619dced` |
| `L1-236-markdown` | L1 | ESPO-8 / PR #236 / `524d126d843af390fbbfe03a4ead04f01db4721c` | `python3 -B scripts/docs/check.py --markdown` | `FAIL`; 未形成测试计数 | head 与 `develop` 对照均因缺失 `firmware/managed_components/...` 源文件失败，不归因于 identity 修复 | Multica comment `01a22aae-cc11-7e4a-9bde-a41c5f1b81c5` |
| `L1-237-diff` | L1 | ESPO-9 / PR #237 / `3aebed5e03759140569935e3aabbf450dae8f671` | `git diff --check develop...3aebed5e03759140569935e3aabbf450dae8f671` | `PASS`; exit code 0、无输出；0 tests（静态 diff 检查） | 只证明该 PR diff 无 whitespace 错误，不替代 `scripts/check.py` | Multica comment `01a235c3-eafe-70c7-a2c7-c06b574fe8c3`（评论正文含完整命令、结果和测试数） |
| `L2-235-navigation` | L2 | ESPO-7 / PR #235 / `7149107e738980892e7bde5bd8b4a4ed3ea32a94` | `python3 -B -m unittest -v firmware.test.host.test_device_test_runner firmware.test.host.test_device_test_cli firmware.test.host.test_snapshot_input_progress firmware.test.host.test_system_touch_release firmware.components.espocket_navigation.test.test_host_navigation firmware.components.espocket_system.test.test_starting_power_home firmware.native_apps.hello.test.test_back_confirmation firmware.components.shell_circular.test.test_launcher_action_gate firmware.test.host.test_synthetic_touch_cleanup` | `PASS`; 37 tests | L4/fixture 与导航断言，不证明真实跨 Owner L3、设备或物理输入 | Multica comment `01a21ff9-859a-789f-a21c-a1598b726253` |
| `L2-236-agent` | L2 | ESPO-8 / PR #236 / `524d126d843af390fbbfe03a4ead04f01db4721c` | `python3 -B -m unittest discover -s scripts/agents/tests -p 'test_*.py'` | `PASS`; 362 tests | Agent scripts 全套通过；不证明固件硬件和完整静态门禁 | Multica comment `01a22aae-cc11-7e4a-9bde-a41c5f1b81c5` |
| `L2-236-release` | L2 | ESPO-8 / PR #236 / `524d126d843af390fbbfe03a4ead04f01db4721c` | `PYTHONPATH=scripts/agents python3 -B -m unittest discover -s scripts/agents/tests -p 'test_release_promotion.py'` | `PASS`; exit code 0、`Ran 20 tests in 63.680s`、`OK` | release promotion 离线套件；不表示已执行 Product Candidate acceptance | Multica comment `01a235c5-e6fc-735a-ad0e-4f536996b741`（评论正文含完整命令、结果、测试数和来源） |
| `L2-237-navigation-evidence` | L2 | ESPO-9 / PR #237 / `3aebed5e03759140569935e3aabbf450dae8f671` | `python3 -B -m unittest -v firmware.test.host.test_navigation_evidence_cli firmware.test.host.test_device_test_runner firmware.test.host.test_device_test_cli` | `PASS`; 33 tests，`OK`（独立 PR checkout 复核） | 本工作树缺少 `test_navigation_evidence_cli`，不能把该外部结果写成本地重跑结果；仍不证明 L5/L6 | Multica comment `01a23023-604f-7c6f-9c73-3419bc97d966` |

以上记录的 `recordId` 与 comment ID 是收口索引的定位键；若下游需要单一 JSON，必须先把这些外部记录物化为 schema 后再生成，不能用字段说明代替实际证据。

### 6.2 可执行的设备命令模板

下面是语法完整、但只有在人工填入真实受管 lease 值后才能执行的模板；尖括号值不是可用凭据，本轮不执行：

```bash
python3 scripts/agents/run.py device \\
  --owner main \\
  --coordinator-generation <coordinator-generation> \\
  run \\
  --device-id <inventory-board-id> \\
  --token <lease-token> \\
  --generation <device-generation> \\
  --stage test \\
  --report /private/tmp/nav-min-01-managed-<attempt-id>.json \\
  -- \\
  python3 scripts/firmware/run_device_tests.py \\
  --port <serial-port> \\
  --device-id <inventory-board-id> \\
  --expected-image <product-candidate-elf-sha-prefix> \\
  --profile firmware/test/device/profiles/circular-466.json \\
  --output /private/tmp/nav-min-01-device-<attempt-id>
```

外层 wrapper 的 `--device-id`、`--token`、`--generation`、`--stage`、`--report` 与内层 runner 的 `--port`、`--device-id`、`--expected-image`、`--profile`、`--output` 均不可省略。该模板只表示正确 argv 形状，不代表当前已有 lease 或可执行凭据。

### 6.3 实际 wrapper report 与 managed immutable attempt record

当前实现不存在一个把 native、wrapper、candidate、profile、data conditions 和最终验收字段合并在一起的单一“final acceptance report”。必须区分以下对象：

| 对象 | 实际字段/产物 | 权威关系与门禁 |
|---|---|---|
| Native attempt report | `report.json`：正常连接时包含 `attempt`、`startedAt`、`deviceId`、`deviceIdentitySource`、`transport`、`inputType`、`profile`、`testSuite`、`identity`、`steps`、`snapshots`、`cleanup`、`status`、`finishedAt`；`serial.log` 保存原始串口尾证据 | `DeviceTestRunner` 的本地运行结果；`identity.image_identity` 是 hello 观察值，`expectedImage` 是 CLI 输入；两者由 runner 比较。native report 不等于 managed acceptance record |
| Native transport-failure report | 新 attempt 目录中的最小 `report.json`：`status=FAIL`、`attempt`、`deviceId`、`expectedImage`、`testSuite`、`inputType`、物理/视觉 false、`limitations`、`error`、`cleanup="transport unavailable"`；可能有空/部分 `serial.log` | `serial.Serial` 初始化失败时的唯一可得 native 证据；没有 `identity`、`steps`、`snapshots`、`release` 或 `finalSnapshot`，不得推断缺失字段 |
| Wrapper report (`ESPOCKET_DEVICE_REPORT`) | `status`、`hello_image`、`device_identity`、`device_identity_source`、`physical_verified`、`native_report` | `publish_managed_report()` 写出的桥接 JSON；`device_identity` 来自 lease/inventory，`hello_image` 来自 native `identity.image_identity`。它不是 managed immutable attempt record，也不包含 candidate/profile/data 条件的完整冻结副本 |
| Managed immutable attempt record (`device_attempt`) | `id`、`device_id`、`lease_generation`、`coordinator_generation`、`batch`、`expected_image`、`candidate`、`profile`、`data_conditions`、`purpose`、`acceptance_eligible`、`stage`、`command`、`started_at`、`status`、`report_path`、`report_sha256`、`report`（成功时）、`ended_at`、`cleanup_ok`、`error` | `DeviceManager.run()` 在执行前冻结输入，在结束时以不可变记录保存 wrapper report bytes/hash 和执行结果；`device_attempt.status=FAIL` 是该次具体 attempt 的执行结果，失败记录保留，即使 wrapper report 不存在或 JSON 无效；它不等同于收口 projection 的总体 `BLOCKED` |
| Managed lease / validator projection | lease 的 `device_id`/`identity`、`expected_image`、candidate/profile/data conditions、`generation`、`attempts`、`preflight_ok`、`candidate_verified`、`restore_ok` 等状态 | lease 是输入和生命周期权威；`_report()` 是阶段门禁。test 阶段至少要求成功 report、`device_identity` 与 lease identity 一致、`hello_image` 与 `expected_image` 一致；缺失或不匹配时，该次 `device_attempt.status=FAIL`（若已创建 attempt），同时收口/acceptance projection 保持 `BLOCKED`，不能升级为 acceptance PASS |

#### Identity 权威关系

- `expectedImage`（native CLI 输入）≠ `expected_image`（managed lease 冻结值）≠ `hello_image`（wrapper 观察值）；三者必须在审查时逐项比对，不能作为字段别名。
- Product Candidate 的 manifest/artifact/profile/data 条件权威在 managed lease 与其 immutable `device_attempt` 快照，不在 wrapper report；Test Image 不得进入 acceptance lease。
- `report_sha256` 证明 managed attempt 保存的 wrapper report 文件未被改写；它不等于 candidate artifact SHA，也不替代 manifest SHA。
- 当前 test-stage `_report()` 不从 wrapper report 读取或验证一个不存在的“最终 acceptance report” schema；因此收口索引只声明 wrapper、attempt、lease 三者关系，不虚构统一 final report。
- acceptance 缺字段门禁真实位于 `DeviceManager.run()`/`_report()`：命令失败、wrapper report 缺失/非 JSON、`status` 非成功、`device_identity` 不匹配或 `hello_image` 不匹配时，已创建的 `device_attempt` 保存为 `status=FAIL` 并阻断后续 acceptance；candidate/profile/data 条件不满足时在执行前阻断，收口 projection 对应保持 `BLOCKED`。这里的 `FAIL` 是单次 attempt 的事实结果，`BLOCKED` 是收口/acceptance projection 的门禁状态，二者不互为别名。

字段命名不作跨层别名：profile 对象、profile path 和 profile SHA 也不能互相替代。以上字段是实际 schema 映射，不声称本轮已有真实 acceptance attempt。

可复现的离线命令（在 PR #237 head 的干净 checkout 中运行）：

```bash
python3 -B -m unittest -v \
  firmware.test.host.test_navigation_evidence_cli \
  firmware.test.host.test_device_test_runner \
  firmware.test.host.test_device_test_cli
# 预期：33 tests，OK

python3 -B scripts/firmware/run_navigation_evidence.py \
  --output ./nav-min-01-offline-<new-attempt>.json
# 预期：退出码 1；总体 BLOCKED；L3 BLOCKED；L4 PASS；L5/L6 NOT_RUN
```

报告输出文件必须是新路径；不要复用示例文件名覆盖历史证据。设备命令只有在上述 acceptance 前置全部具备并经过人工确认后才能执行，本轮不执行。

## 7. 本工作树验证记录

- `git diff --check`：通过（本次修订提交 `c585cd3c`，基于 `9f31c91d`）。
- `python3 -B scripts/docs/check.py --markdown`：未通过；失败来自本工作区已有的 `.claude`/`CLAUDE.md` mention 与链接检查项，以及缺失的 managed component 文件，不能归因于本报告。
- 本工作树执行 ESPO-9 的 33 项命令时，`firmware.test.host.test_navigation_evidence_cli` 不存在，实际结果为导入错误、其余 30 项运行通过；因此不能把本地这次执行报告为 33 tests OK。33 tests 的权威结果来自 ESPO-9 PR #237 head `3aebed5e` 的独立复审记录，需在该 PR 的干净 checkout 中复现。

## 8. 收口与后续动作

本报告集中索引六层状态、权威来源、命令/字段、identity 边界、`BLOCKED/NOT_RUN` 语义和 attempt 保留规则，供 Tech Lead 复核；不把本工作树未完成的验证报告成通过。建议复核后将 ESPO-10 推进到 `in_review`，但不要将本报告或 ESPO-9 PR 视为设备/物理验收完成。

后续仅在前置条件实际补齐时：

1. 复核最新 `develop` 与 ESPO-7/8/9 交付 head；若源码、配置、依赖、资源或产物变化，重新生成对应 evidence。
2. 创建新的受管 acceptance lease 和新的设备 attempt，严格记录 Product Candidate identity；如需诊断/故障注入，另建独立 Test Image attempt，不将其作为 acceptance 证据。
3. 分别执行 L5 synthetic-input 和 L6 physical-input；失败 attempt 原样保留，成功不得覆盖失败。
4. 只有六层所需证据与限制均符合对应门禁，才能重新评估总体状态；本报告不自动解锁设备或改变物理验收范围。
