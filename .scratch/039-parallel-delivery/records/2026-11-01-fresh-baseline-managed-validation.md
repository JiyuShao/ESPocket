# 2026-11-01 当前恢复基线与 bootloader/App 受管验证

[用户通过 Tech Lead 明确授权](2026-11-01-fresh-baseline-authorization.md)将恢复基线更新为当前整机读回，并保留当前 NVS/models/user-files/LittleFS，只写固定候选 bootloader@0x0 和 App@0x60000。授权文件 `.agent-runtime/supervision/tl-force-fresh-baseline-authorization-20261101.json` SHA-256 `733ebdf3a82ac45afc4bc3defd0670f8994eaf2ca8804cc5a5e2fc68c6361c3e`；前序受保护区授权 SHA-256 `517d3a2710044953001e50756208f4fd287fce2b7d0bf0b136e68cdaa0eef336`。本轮不修改受管 runner，不直接改 SQLite，不整片擦除，不使用旧候选 `150d9b5fa`。

## 当前基线

原备份与当前设备的差异由 NVS 变化造成，不直接证明 bootloader 是 hello 失败根因。新的恢复基线经真实受管整机 backup 与独立整机读回匹配：32 MiB，SHA-256 `a5ddf5648c82ead77a438400efb2acd8048c7fef6ca3d509450c9e603c1c6b7c`。

- Backup attempt `device-attempt-7596d3290bbc432fba08b500452e7639`，报告 `/private/tmp/espocket-force-device-20261101/live/fresh-backup-evidence-report.json`，SHA-256 `03d07933995beb4ba8e6301f9e8d3537be85cabce911c20dea57c6c240bd197d`。
- Verify attempt `device-attempt-c1c0593e09044a05a9413084f8fdde35`，报告 `/private/tmp/espocket-force-device-20261101/live/fresh-verify-evidence-report.json`，SHA-256 `a5fefdf4355d26697b2f46de3953d1bf7c0ed63f90c6a8ad9f0c4060a96cb444`。
- 两次 exit 0、cleanup_ok=true、digest_matched=true。此前缺少顶层字段的报告保留为历史，未改写；新证据满足现有 transition 契约。
- `device.py promote` exit 0，记录 `/private/tmp/espocket-force-device-20261101/live/fresh-baseline-promotion.json` SHA-256 `5e212ef470a91a94a3e2edc064137a29319c12c43583347c934e68ad4f34c1c1`。同一 operation `operation-132028f47b84476b850bc4820c779c76`、lease generation 1、coordinator generation 2 与 UNKNOWN 保留。仅通过现有受管接口更新 backup/verify/runtime_data_conditions，原备份与失败 attempts 均保留。

## 受管 preflight 与后继

Task-local payload `/private/tmp/espocket-force-device-20261101/authorized_fresh_boot_app.py`，SHA-256 `683aca7f91477d2c76c7547cf9070731bc8e5f0698edb6563cd414583134df1a`，已由独立原生 reviewer 复核 PASS。原 `scripts/agents/device.py` 未修改。

Preflight attempt `device-attempt-dc39aa616e424efb89b92b75318c1195` 已 RECORDED、exit 0；报告 `/private/tmp/espocket-force-device-20261101/live/authorized-fresh-preflight-report.json`，SHA-256 `e9c35a36f6d15b277b6833a8d6575b135ec55ccf112b50340977292ef6ee8cdc`，不可变 record SHA-256 `323893e4b6f072bf05f2e1cb3244686f687ef36c0a48af82fa9fa41451298493`。全部保护区域和 padding 对当前基线校验通过，preflight 没有写入。

唯一 Device Operator 已完成一次受管 deploy，限定 bootloader@0x0 和 App@0x60000；23 个 esptool 步骤 exit 0，含一次两段写入、独立逐段 verify，以及写前写后的其余全部分区与 padding 校验。`write_and_verify_completed=true`、`protected_unchanged=true`、`littlefs_unchanged=true`。没有整片擦除、回滚或释放。

Deploy attempt `device-attempt-a0a42f061aea49a5b2c40dd2f8f66333` 最终 exit 1/FAIL，原因 `DeviceTestError: hello: response timeout`；boot.log 0 bytes，protocol.log 68 bytes（只有 hello TX，无 RX），SHA-256 `80258eb62377c54674b499c51acff57bd1cea9256bb18785022f63e2d09a03b3`。报告 `/private/tmp/espocket-force-device-20261101/live/authorized-fresh-deploy-report.json` SHA-256 `5f84ad7133fb06b2788796aaa6277edfdb926d19a79965962261258d4a9d56a3`；不可变 record SHA-256 `518a121f0f29d4b8f547ff8cb71a2dcdfa71171bbc0eff4034a0e888ca40c498`。因此启动兼容性尚未证实，bootloader 不同不能当作已确认根因。

紧接同 lease 的受管 recovery monitor：attempt `device-attempt-19ac786984d74257bc9393aa2459c4a0`，exit 0/RECORDED。报告 `/private/tmp/espocket-force-device-20261101/live/recovery-after-authorized-fresh-deploy-report.json` SHA-256 `33d4437126c212647606c848bef158592e08993cf6a7c3216e27e01df59454e7`；record SHA-256 `40bbd42294237e2f1cfdf9a0a1ed7f18922d026f7e122207f22922697d124ed1`。最终 `recovery`、`command=null`、`candidate_verified=false`、`physical_verified=false`、`restore_ok=false`；历史 UNKNOWN 与原 operation 保留。无自动重试、回滚或释放。

六项自动功能 suite 的 preserve adapter 已离线准备并独立复核，SHA-256 `88e8be8d15ae4d4317cdd56dd94106bf0a172b5e73bb8c9a25283ba066b4f384`，package SHA-256 `5c32e20805c5e999a0b91355c8531aebcc219ee4774df521d9bf6e88686d44cb`。因为 hello 失败，全部没有执行。settings-brightness 缺少初始亮度恢复方案，明确不执行。物理验收与最终恢复／合法释放未通过。

后继为离线核查固定候选启动/USB backend 与 reset/open 语义。只有能区分假说的新诊断输入才进入同一受管 lease；不重复相同刷写。

收费云 PR checks 继续为用户禁用，ci_passed=false。

## 本轮收件与 PR 复核

`control sync` 已核对原 owner/generation 和 11 个稳定指令编号，均 already-received。当前 `control plan` 保留历史 acceptance 对账与设备 follow/reconcile；未新增协调者、账本或定时器。

通过 `scripts/github_api.py` 的只读请求，open PR 列表为空；全部 PR 回读确认 1–9 均已合并，6–9 为 2026-11-01 用户合并。本轮没有新产品代码交付需要另发 PR。原始回读保存在 `/tmp/espocket-pr-all-current.json`；未触发任何云 CI。

Markdown gate 本次 exit 1，原始输出 `/tmp/espocket-markdown-current.log`：主 checkout 仍是历史 PR1 merge，恢复的工作流引用缺失的 tech-lead/executor、ADR-0025/0026、testing-strategy、github-api、pr-checks 和历史 hooks 文件等，另有原 tracker 索引不完整。此结果未记为通过；本轮新增引用和决定的入口已补齐，未用占位文件或更改历史证据掩盖缺失。

## 启动与串口离线诊断

固定候选配置与构建 workspace 一致；App/bootloader 离线 image-info 为有效 ESP32-S3、DIO、80 MHz、32 MiB；分区与当前基线相符，App 未超界。符号核查确认 ESPTEST USB Serial/JTAG backend 已链接，但其初始化在 System display/core/shell/PWR/assistant 之后，镜像存在该符号不证明已运行到该阶段。`developer_mode_off` 会返回错误帧，不能单独解释零 RX。诊断 `/private/tmp/espocket-force-device-20261101/offline-usb-startup-diagnosis/diagnosis.md` SHA-256 `06d6619330563fa151e103fa8297e46f6f9168423d2fcd7930e93e3d3351881a`。

另一独立离线检查实装 esptool 5.3.1 / pyserial 3.5 并以 stub 复现：hard reset 结束 RTS=False，随后默认串口 open 应用 DTR=True/RTS=True 并清空输入缓冲。esptool S3 的 force-download 位清除存在吞异常路径；日志中的 RTS 文案本身不能证明失败。该控制线变化是新可检验输入，不是已证实硬件根因。后继为受管、单 handle、开口前预设控制线、捕获复位全程并限时一次 hello 的无 Flash 写入探针；不重刷、不重复无变化 hello。

## 单 handle 探针：获得启动日志，协议仍待验

独立复核后的新输入为同一串口 handle、open 前 DTR/RTS=False，再显式 RTS 复位；不写 Flash 或 RTC 寄存器。Probe attempt `device-attempt-84162ed600784643adb7f65c8cc2db44` 最终 hello 超时/exit 1，但获得 31,402 bytes RX：ROM 显示 SPI_FAST_FLASH_BOOT，候选 bootloader/App@0x60000 正常加载，ELF identity 为 `dfe600f18`，服务初始化到约 12 秒的 App Store 安装。单次 hello 在 2.538 秒发送，12.55 秒到期，尚不能据此判定协议初始化失败。

报告 `/private/tmp/espocket-force-device-20261101/live/single-handle-reset-report.json` SHA-256 `59555ff1ca5550a6ea8a6fa5aa1fdb2b049f0b64ae51f35783d0a929c4b6c0cc`；raw RX `/private/tmp/espocket-force-device-20261101/attempts/single-handle-reset-20261101/rx.bin` SHA-256 `326507b15f357b635292779b44a8873a5049eb28ae27a5b6a2d12c23d45495ea`。原始日志包含网络配置，只保留本地证据，摘要不复制该配置。`serial_closed=true`。

后继 recovery monitor attempt `device-attempt-ccc0b5ac85c645e685dc31916bfd59c6` PASS；报告 `/private/tmp/espocket-force-device-20261101/live/recovery-after-single-handle-report.json` SHA-256 `090b779678ea72bc5ff8024b306cfe9a90041dae3d51b4c33fdc4878d617b216`。当前 `command=null`、`candidate_verified=false`，UNKNOWN 和原 operation 保留。新的有界后继会先等待固定源码中的协议就绪标记，再发送一次 hello；功能套件保持未执行。

保护区“写后未变”证据采于候选 reset 启动之前。启动日志显示服务正常持久化其运行数据，不能将该分段校验误述为启动后所有 NVS 字节仍与基线相同。

## Ready-wait：真实 hello 通过

受管 monitor attempt `device-attempt-2ab6912258d04634b10bf7efe713a12a` 已 RECORDED/exit 0；同一 handle 等到 adapter-ready 与 System started 两个固定源码标记，约 20.8376 秒后发出唯一 hello，真实返回 `dfe600f18`。总时长约 21.93 秒，cleanup_ok/serial_closed=true。报告 `/private/tmp/espocket-force-device-20261101/live/single-handle-ready-wait-report.json` SHA-256 `9217582b6ec6ed5a3d5b7b322eb461b618d83eb32adf97aeb26799471426d64e`；不可变 record SHA-256 `1ffc97bd5b46be2996a4959dfce36394b04f7b57b1ddec30aa884f7d9832216f`。

该次没有 Flash/RTC 写入，UNKNOWN 与 operation 保留。monitor 成功只更新 observed_image，`candidate_verified=false` 是现有 runner 的真实状态；下一步必须通过支持的 resume/preflight/deploy 确认路径接通已写候选的验收，不修改 SQL 或伪造部署。功能、物理和最终恢复／合法释放尚未通过。

## 确认 preflight：重新连接时出现 ROM banner

确认脚本独立复核后通过现有 `resume-force` 继续；其 continuity preflight attempt `device-attempt-7cdb64c8f3aa4571b29e0ec0985e9584` exit 1，错误 `DeviceTestError: device error observed; see serial.log`。报告 `/private/tmp/espocket-force-device-20261101/live/confirmation-preflight-report.json` SHA-256 `dc3827631670163fe90f3d5b0b827676d68e3e20f16235f0692b9b5cc835f85d`，不可变 record SHA-256 `56cd520287e5bfdff6b5f5257542cb6d98d0550ec3ff406fc97439e88912ada7`。该脚本没有 reset 或 Flash/RTC 写；hello TX 后的原始 RX 含启动约 21–22 秒的服务日志及 `ESP-ROM`，客户端正确将其视为设备重启证据而 FAIL。不能仅据该 banner 认定是 close/open、watchdog 或产品代码根因。

受管 recovery monitor attempt `device-attempt-259fc6654c3a4a4ebaa83cfb961b1e33` PASS，报告 `/private/tmp/espocket-force-device-20261101/live/recovery-after-confirmation-preflight-report.json` SHA-256 `afef85ba0af8e3abd1e95e6e075b62d71ddb7c577229923bc4e7454cae4b7827`。当前 recovery/command=null/preflight_ok=false/candidate_verified=false，UNKNOWN 保留。deploy 确认和全部功能 suite 未执行。

后继为同一串口保持打开的稳定性探针：沿已验证 reset/ready/hello 后继续抓取 45 秒 RX，以区分单会话运行中重启与重开口边界，不重刷或无变化重试。已执行的确认脚本及所有旧 FAIL 保持原样。

## 同 handle 45 秒观察窗口

稳定性 monitor attempt `device-attempt-9ecf652474134901a90e9e996625c8a5` RECORDED/exit 0；双 ready 约 20.557 秒到齐，21.313 秒真实 hello `dfe600f18` 通过，随后同一 handle 连续采集 45.031 秒、2,893 bytes，未命中重启或崩溃标记。报告 `/private/tmp/espocket-force-device-20261101/live/single-handle-stability-report.json` SHA-256 `58032c7f654e0a07f9434e9ad98294cfc11a7a540dd09bc7cfa8b904cfb0eefe`；record SHA-256 `43fa45cc0df7cda46a247284c4864d0aeaae0b0301d3c30f942f0699e837468f`。串口已关闭、cleanup_ok=true，未写 Flash/RTC，UNKNOWN 保留。

结论限定为该窗口未见错误标记；`ongoing_liveness_verified=false`，没有窗口结束后的请求，也没有跨开口稳定性结论。后继确认与 suite 入口采用已证实可启动的单 handle 显式 reset/双 ready 等待，再进行真实交互；避免依赖未经证实的 close/open 后运行状态。每次 reset 都明确记录，不将其误写为 Flash 重刷。

## 含 ready 等待的受管确认通过

现有 `resume-force` 后，使用独立复核的 `confirm_existing_deployment_with_ready.py`（SHA-256 `8790a63e59750c3003372d6eb16b92bcb1d979f77560327fb5a4cd044686f0ba`）执行真实 preflight/deploy 确认。两者均同 handle 显式 reset、等双 ready 后真实 hello，不重写 Flash 或 RTC，`confirmation_only=true`。完整 55 项历史前缀及写入后七项记录固定；不是将旧 FAIL 改成 PASS，也不声称重新读整机或当前 NVS 字节不变。

- Preflight attempt `device-attempt-339529e20642487186fe2ee6df8527bc` RECORDED/exit 0，报告 `/private/tmp/espocket-force-device-20261101/live/confirmation-ready-preflight-report.json` SHA-256 `5674d865701cfda7297e96ac0fc20e5a92a44e28c931dcfa1fe34e82604edc10`；record SHA-256 `321d1ed4279c49d574d7b1bce6f99dd85b881249a9f31a45694d87f2a6a0c5fd`。
- Deploy confirmation attempt `device-attempt-750dcd9798094ac688a5f4c5770899a9` RECORDED/exit 0，报告 `/private/tmp/espocket-force-device-20261101/live/confirmation-ready-deploy-report.json` SHA-256 `9df6898acfa9aaa3a88d74abc63e705e4b2f4720c84d2de99ca90710da94c3dc`；record SHA-256 `526a103dc2edb55e1460a04bf5c109c837ce788e8c1552d48c8737c577182719`。

真实 hello 均为 `dfe600f18`，cleanup_ok=true。最终 held/command=null/preflight_ok=true/candidate_verified=true，UNKNOWN 与同一 lease/operation 保留。下一步已派给同一 Device Operator：六项功能 suite，各自使用同 handle reset/ready/hello，独立 stage test attempt，每套件总上限 270 秒（保留原 180 秒 suite 预算），首次 FAIL 停止并诊断；物理验收与恢复／合法释放仍未通过。

任务内离线 worker 已按原生完成结果收取；后段实际审查／修复复用 `reserve-operation`/`finish-operation` 核算。前段复用 worker 的任务重派未先登记新 operation 是本轮协调记录缺口，不能补称全程资源准入演练通过；既有设备 operation 从未释放或替换。

## 功能测试：Navigation 通过，Cards 保留失败

- Navigation attempt `device-attempt-beade11dc4ff459186b040f1062fd3ea` RECORDED/exit 0。报告 `/private/tmp/espocket-force-device-20261101/live/function-navigation-cold-ready-report.json` SHA-256 `86e00b15abbac69b7a6af93582c6f0221b28413b205af2d2c58b67dd80c9b0b3`；record SHA-256 `193518e3b46ee3f2c0671ef2000cc1a40327ddcb059d20df5f342cd6d47d4f6f`。最终 watch_face/display=true/inputBusy=false；输入清理、显示恢复和串口关闭均通过。
- Cards attempt `device-attempt-b307dbb70b59406c9e00c8e9ad3a5626` FAIL/exit 1。报告 `/private/tmp/espocket-force-device-20261101/live/function-cards-cold-ready-report.json` SHA-256 `e3d408591681840d44979d5f98f4450491c9a81cc2d00ea5f5fd953413584a20`；record SHA-256 `fc8e986821bf782ef8f3b9b111b0086becf5faf868b460351a8b7802eb54eb57`。第一步期望 Native summary `app_card.left`，实际为 `shell.battery`。cleanup 全部通过，最终 seq69 shell.battery/display=true/inputBusy=false。首次失败后 surfaces/apps/runtime-confirm/resources 未执行。
- 同 lease recovery monitor `device-attempt-7c21d09bb0aa48baa6b8aec698d69e1f` PASS；报告 `/private/tmp/espocket-force-device-20261101/live/recovery-after-cards-fail-report.json` SHA-256 `99915fc4f1df31c9a7e52afaf956d2207eefb5e5e4c47309de9e5133751c30b1`。最终 recovery/command=null/candidate_verified=true，UNKNOWN 保留，没有 Flash/RTC 写或 restore/release。

后继为核对冻结 profile 与当前候选的 Card 配置前置，保留 Native/Runtime summary、Root/Detail、Back、Home、息屏恢复原覆盖；不会仅把 expected 改成 Battery 来制造通过。其他 suite 的独立前置正在逐项核查，fixture 等待不自动阻塞独立测试。


## Cards 后的独立功能与 Surfaces 坐标修复

Cards 失败已离线定位为夹具前置不符：冻结测试要求 Native/Runtime 2+2 App Cards，当前普通产品候选使用 Battery/Brightness 卡片。保留原 FAIL，不改期望、不覆盖用户卡片；需要独立配置准备、读回与精确恢复方案才能重验。诊断 `/private/tmp/espocket-force-device-20261101/cards-fixture-and-remaining-suites-offline-diagnostic.md` SHA-256 `e00f8d98cd80713d6d586c1f49cf1bf800c3d16869c496a2822d5b96c6bb286a`。该前置不阻塞其他独立 suite。

完成 Cards 后新冻结 60 项历史确认脚本的受管 preflight/deploy 均通过；没有新的 Flash/RTC 写入，旧失败保留。

- Runtime-confirm attempt `device-attempt-18a4b58679234eb2a1d26b71828f1790` RECORDED/exit 0。报告 `/private/tmp/espocket-force-device-20261101/live/function-runtime-confirm-after-cards-report.json` SHA-256 `39b6b37f40daa2b5413cf50341fd2f50063480bf659c209ab0a1472ed1a98731`，record SHA-256 `5b3aabcc7044ac36a21de6fcd66aef9b774b422e65256f8c927fd3ea910853d1`。最终 watch_face/display=true/inputBusy=false，输入清理、显示恢复及串口关闭通过。Resources 的 Runtime-confirm 前置已满足。
- Surfaces attempt `device-attempt-af89c25999f0407ba8710579de8783ba` FAIL/exit 1。前 11 步通过，第 12 步点击旧坐标 `(233,388)` 后仍在 quick_settings，原 Settings Root Owner 断言超时。报告 `/private/tmp/espocket-force-device-20261101/live/function-surfaces-after-cards-report.json` SHA-256 `9bc272fff4e492442fc0e1ac3721702b99c2fe1419661429f14174eba209ba07`，record SHA-256 `952b033536d62cc74991e19c642f959f23223408f4b9834ccc92ae7572aa75fe`。清理通过，未重跑或豁免。
- 同 lease recovery attempt `device-attempt-f3619bf94c4c44e481a7872eb44e4fd6` RECORDED/exit 0，报告 `/private/tmp/espocket-force-device-20261101/live/recovery-after-surfaces-fail-report.json` SHA-256 `74d4b89e837fc9fe5a414aab4cd2d0d66dd27d250ff302bc1b5aa5da297ee590`，record SHA-256 `0a4cbb187eb5a4b84f0c7e511597b3899c13549baa77bf05d5aaeb613c429654`。command=null，UNKNOWN、lease 与原 operation 保留。

固定源码、构建 GUI 与 App 内嵌 GUI 的 Settings 按钮位置为 x83/y358/w140/h52，中心 `(153,384)`；旧点落在按钮间隙。校准是输入坐标修复，仍要求原 Settings Root 与后续全部断言。新 adapter `/private/tmp/espocket-force-device-20261101/preserve_surfaces_with_settings_calibration.py` SHA-256 `a728bc1c9050a23de476ee61027ff2cd1a6568364cddb6a4350383308b49cf1e`，package SHA-256 `48f2f39ef299a3ff3105049da6991e9ab1bcfb9708033a09ebc49a6bf4230e3d`；作者的 5 项隔离集成、11 项身份与负面检查通过，独立 review 和真实设备结果另收取。原冻结 profile 字节未变，有效 override 单独标识。

新恢复确认脚本 `confirm_after_surfaces_with_ready.py` SHA-256 `1f6f88bbe54eedfb41cbd3c2291b40a42fdcdbd070f0a7b9bf91c8847aff8820` 固定完整 65 项历史，Orchestrator 独立审查并另运行 23 项离线检查通过；独立结果 `/private/tmp/espocket-force-device-20261101/confirmation-after-surfaces-parent-audit.json`。已交唯一 Device Operator 沿现有 resume-force→preflight→deploy 确认接续，然后先 Resources、再 Apps；本段仅记录派发，实际结果另列。

## 最终设置恢复证明的限制

旧 adapter 报告中的 `settings_preserved_by_suite_scope=true` 不能作全局设置精确保留证明。Surfaces 包含 Brightness outward swipe；源码点击抑制器预期拦截移动手势的 clicked，但没有亮度值读回，尚不能证明全局设置没有发生变化。新校准 adapter 明确删除该 blanket claim。未运行 settings-brightness。

`normal_state_restore_prepared.py` 仍以 `EVIDENCE_SHA=None` 在设备入口前拒绝执行；离线准备不等于恢复通过。需要受管、只读设置/NVS 核查或其他真实证明，才能冻结最终恢复输入。最终候选约定为 dfe600f18；没有旧镜像回滚、restore_ok、物理通过或合法释放声明。历史 UNKNOWN 保留，即使自动功能全部通过也不释放原 operation。


## 65 项历史确认接续与 Resources 通过

Orchestrator 独立 23 项离线复验结果 SHA-256 `3c2c5fce97c23a48fc3ecac062d57fbde5064698e108f6ea750770b3d922a248`，与固定脚本绑定；没有覆写作者原审查文件。

- After-Surfaces preflight attempt `device-attempt-b141629e2c5b493382c59d6e193c1998` RECORDED/exit 0。报告 `/private/tmp/espocket-force-device-20261101/live/after-surfaces-ready-preflight-report.json` SHA-256 `e59269cb214291bec1b66f29fe24b67ccdee51d428586c82246a8819465e4007`；record SHA-256 `9decff09e82dd7d31acd607405d96d2ef7454e67a9e5124297117cbcc6643a17`。
- Confirmation deploy attempt `device-attempt-f70a7f5f746146a4a7d678173f2ec0d3` RECORDED/exit 0。报告 `/private/tmp/espocket-force-device-20261101/live/after-surfaces-ready-deploy-report.json` SHA-256 `688341f528aec19e0c543cf2db80c8cff1bb30753c7543580742dc648dcb701b`；record SHA-256 `e01a8bb5e865a404aec4596f245cd1428f156c472161e9d327bbac9f6a8549d5`。同 handle reset/双 ready/真实 hello `dfe600f18`，confirmation_only，没有 Flash/RTC 写。held/command=null/candidate_verified=true，UNKNOWN 保留。
- Resources attempt `device-attempt-eaefc1a8247d474c8b16a3e00125a030` RECORDED/exit 0，报告 `/private/tmp/espocket-force-device-20261101/live/function-resources-after-surfaces-report.json` SHA-256 `fe41c3edf794e636019ac0b5c71c718b685ab7c540691adeb7eabc77ce2eb3e4`，record SHA-256 `f7a796e17c6d6a9949994b8de9958878f7a64aa57c3b96bff4b9a436c4fd7729`。输入、显示、串口清理均通过，最终 watch_face/display=true/inputBusy=false。旧全局设置保存字段仍不作为恢复证明。

Surfaces 独立 reviewer 已核对真实嵌入 GUI 与 handler、原完整 suite 不变、单字段 override、受管预算及清理；独立 5 项集成、11 项身份与负面检查通过。review `/private/tmp/espocket-force-device-20261101/independent-surfaces-calibration-review.json` SHA-256 `07104c578c525a9b414879ef4769a37fca9618e4ecea57178d67b4b37b512a69`。对应原生 author/reviewer 完成后才通过 `finish-operation` 释放离线预约；设备原 operation 仍保留。

最新只读 GitHub 回读 `/tmp/espocket-pr-all-current-followup.json` SHA-256 `cab0b2b3233185d327a1c74dfa383928f518a05e1c798c423d1ff227d7af4200`：9 个 PR 全部已合并，open=0。沙箱 DNS 首次失败 exit 2，随后获准使用同一只读 API 成功；未触发云 CI。


## Apps 失败与下一轮受控修复

Apps attempt `device-attempt-b95d3db6c0c244e4b0bfd0225f3748f1` FAIL/exit 1：Native Launcher 步骤通过，Native Root 期望 `espocket.app.hello/root`，实际仍为 launcher。报告 `/private/tmp/espocket-force-device-20261101/live/function-apps-after-surfaces-report.json` SHA-256 `da5f99fcc8e33a375d2f64cbf69d1ab3d29959162806d2a59e65890cfbf99f7e`；record SHA-256 `62e9b948141ec2a3a7b762e1416148ad0518731e57d09ffd1a05447cb28d4561`。串口日志 24,447 bytes，SHA-256 `ba171e42fb55ef872535af4dc9d592ce98dea7184f3acb8849069401af4c85c4`。输入、显示与串口清理通过，最终 launcher/display=true/inputBusy=false。保留原 Owner 断言；不能仅凭报告推断产品故障根因。

同 lease recovery attempt `device-attempt-1d00b745ae0c493c9b2e5283f8b40ebb` PASS，报告 `/private/tmp/espocket-force-device-20261101/live/recovery-after-apps-fail-report.json` SHA-256 `7c09259e250800a43aebf904b93bae7eeeeb8599a514bf4d53382bde21e88137`；record SHA-256 `c80101f9d82ea25cfc905e376031e567f6bce9bff581e9ca2c046f38a5fa4dbf`。recovery/command=null/candidate_verified=true，UNKNOWN 保留，无 Flash/RTC 写、restore 或 release。

本组首次失败停止，因此校准版 Surfaces 尚未运行。Apps 与 Surfaces 没有功能依赖；后继在完整新历史确认、独立审查后可单独推进 Surfaces，Apps 另沿实际 Launcher 请求与源码路径诊断。不存在用 Apps 失败阻止所有独立工作的决定。


## 校准后的 Surfaces 真机通过

新 70 项历史确认脚本 `confirm_after_apps_with_ready.py` SHA-256 `78ddc5393119639126a9c8fbb067e20dfe680c9e5337fc35321fefb5d1155780` 经 Orchestrator 独立 source diff 审查、27 项离线复验通过，随后由唯一 Device Operator 执行：

- Preflight attempt `device-attempt-db64cacc67094789a2d13f1c435db227`，报告 `after-apps-ready-preflight-report.json` SHA-256 `4c18b5149cebd68ab97674c70937e2f1d73887a150c0d9c6d705632c71c1e152`；record SHA-256 `1dad3157b06f01151a70431577dbcf2f21d074d6e61e8e66b3a21a778ac20305`。
- Deploy confirmation attempt `device-attempt-0f51aaf726fa49e3ae583274cb74bfc3`，报告 `after-apps-ready-deploy-report.json` SHA-256 `48511c5455ec9a29a5bab7656ef553166c4a3a6a15ee860b353af08655dde862`；record SHA-256 `2045400536ba7572781ad917c2e0b043afeeeeec95a1d2317750d7c7f032868d`。
- 独立校准 Surfaces attempt `device-attempt-f650ad90f4104631809ab692072bd5af`，报告 `/private/tmp/espocket-force-device-20261101/live/function-surfaces-settings-calibrated-report.json` SHA-256 `b886dbcfa8a9dbe708909156df0c14773bb62bdf2bfee42aa503f75f2764b740`；record SHA-256 `b7d5a0ba4c0c577b31e2f443c91fc14e8fab737f1fa870a3ef9d12dc5acd8d4f`。22/22 原断言全部通过，包含 Settings Root、Native Root/Detail、普通 swipe 不能 Back 等；只修正 Settings 入口有效坐标，原 suite 未修改。

完整三次交付 `/private/tmp/espocket-force-device-20261101/live/after-apps-confirmation-and-calibrated-surfaces-delivery.json` SHA-256 `3b55e4812bffd7310d1e5c33f28adf3e73352a1bea8e5bd314a66552953c62d9`。真实 hello 为 dfe600f18，输入、显示、串口清理均通过，最终 watch_face/display=true/noApp/inputBusy=false。history=73，held/command=null/candidate_verified=true，UNKNOWN 保留；没有 Flash/RTC 写、恢复或释放。

本次 Native 路径通过不改写原 Apps FAIL，也未证明其根因。Apps 冷启动首次 Launcher 点击与 Surfaces 先进入 Launcher、Home、再进入后点击的差异，是后继有界诊断的新输入；不以人为增加等待把原 Apps 或 250ms 响应门槛改成已通过。

## 设置读回方案实际审查阻断

准备的 stock esptool read_flash 方案没有执行。独立 source 审查后进一步核查实际 esptool 5.3.1：ESP32S3ROM._post_connect 调用 disable_watchdogs，在 USB Serial/JTAG 路径写入 RTC 看门狗寄存器，故无法满足无 RTC 写条件。原准备 payload 保留 EVIDENCE_SHA=None，不能将 read_flash 命令名误当无副作用证明。

后继仅离线准备更窄的 ROM API：保留芯片／安全模式核查，明确省略 watchdog-disable，并拒绝所有 write_reg、stub/MEM、Flash 写／擦除及未知 opcode；限制读取原 partition-table 4KiB 与 NVS 24KiB 全量。省略 watchdog 操作可能导致读回失败，必须真实失败、清理及受管恢复，不能默许 RTC 写。新方案待独立审查和最终实际历史冻结，未提升为设置保存或恢复通过。

## 离线前沿与发布对账

独立审计将 46 项 reconcile_acceptance 映射到原 039/07、11、12；46 个集成版本及 22 个冻结 batch 均已进入已合并 PR 的源码谱系，没有确证漏发源码 batch。审计 `/private/tmp/espocket-force-device-20261101/acceptance-publication-independent-audit.json` SHA-256 `b34d573e4d205a3efb9c767de0337494b9cf3d182959dd4b11a80b9dcb1fe46b`。该结论不关闭原票的物理、设置恢复或 UNKNOWN 条件。

已按原五项完成证据将 019/13 工具评估状态修正为 resolved；[本次对账记录](../../019-system-shell-remediation/records/2026-11-01-build-profiler-evaluation-reconciliation.md)保留历史测量和未测量限制。005/10 信任／Storage 失效矩阵在固定 origin/develop `858a476221c37f36b9c359d4456ab6e9b79b0d40` 的新独立源码快照复验，023/04 另有独立离线诊断前沿。不能将 parser 对自然语言 Blocked by 的保守等待误报为全图只能等设备。
