# 04 — 迁移 Settings Native App 并完成蓝牙配对

**Status:** ready-for-agent

**Blocked by:** None. 当前可执行范围仅限已授权 develop-based Host 文档／PR 收敛后继。

当前仅重新开放实际集成源码的 Native Settings 路径恢复与 Host 复验；设备配对／持久状态／真实电脑互操作仍由 02 持有，03 视觉边界不变，本次无设备操作授权。

## Goal

把现有产品 Settings 的本地实现整理为真正的 Native App，最终目录固定为
`firmware/native_apps/settings`，并在迁移过程中完成可用的蓝牙配对入口。Settings 不再以
`firmware/components/espocket_settings` 作为产品源码入口，也不直接选用
`firmware/managed_components` 中的官方 Settings 副本。

## Scope

- 将 Settings 的 C++ 源码、产品 bridge 适配、页面资源、图片、双语文本、CMake、manifest、测试和许可证整理到 `firmware/native_apps/settings`。
- 更新 `espocket_system`、System Settings bridge、资源 staging、Host fixture、构建脚本、依赖校验、测试和文档，使产品实际编译并安装新的 Native App 路径。
- 保留稳定产品身份 `brookesia.general.settings`，避免 Launcher、已有设置数据和设备迁移路径发生无意变化。
- 删除或停用旧 `firmware/components/espocket_settings` 产品入口；如果迁移过程需要临时副本，必须标记为过渡输入，不能继续被正式构建选中。
- 保留并完成 Bluetooth 页面：列出已配对电脑、显示当前连接／广播／配对状态，支持开始配对、失败重试、选择电脑、确认后忘记电脑，并把配对状态交给 BLE Owner 管理。
- Settings 与 BLE Remote 继续共用同一 HID endpoint；Settings 不直接调用 NimBLE 或保存配对密钥。进入 Home、息屏、暂停、停止和失败路径都必须释放临时操作状态，不能遗留按键或广播请求。
- 恢复出厂的蓝牙清理必须通过 System Owner 完成，并在失败时保留一致的错误状态；不得删除未确认的其他用户数据。

## Acceptance Criteria

- [ ] `firmware/native_apps/settings` 是正式产品 Settings 的唯一源码入口，目录内源码、资源和测试完整，`firmware/components/espocket_settings` 不再被产品构建引用。
- [ ] CMake、资源 staging、版本与来源校验、Host fixture 和文档检查通过；managed component Settings 未被偷偷选中。
- [ ] Settings 的既有 Display、Power、About、My Device、Developer、Wi-Fi 和语言／主题行为无回归，原有稳定 App identity 不变。
- [ ] Host 测试覆盖配对状态展示、开始配对、重试、已配对电脑选择、确认忘记、Owner 失败和生命周期清理。
- [ ] 独立构建候选记录完整输入、manifest、App 资源清单和回退路径；完整固件构建结果单独记录。
- [ ] 真机自动测试验证配对入口、状态变化、重试、忘记和重启后的持久状态；蓝牙电脑互操作、真实广播和物理输入由 02 的设备验收记录。

## Notes

### 2026-11-08 — 当前执行源码未加载 Native 唯一入口，重新开放源码恢复

固定集成 `7406ae273da7fe1246e053d3a5abca3bc2462c21` 的实际 main/System CMake 与 Product fixture 仍选择 `firmware/components/espocket_settings`，且 `test_native_entry.py` 当前接受该旧路径并要求 Native 目录不存在；因此当前 Host 绿灯不能抵扣原 Native 唯一入口验收。历史 `0f66580049ed3b3214310742dc0c7a16cbb975bc` 与 `0f953017` 的 Native 路径证据继续有效，但不是当前执行输入。先前“只剩设备”的 blocker 不适用于本次实际源码，已按此事实改为仅源码恢复可执行；不修改历史接受回执或重审被拒的 `17ff1e09`。

恢复范围保持原 Goal：真实迁移当前 Settings 源码／资源到 `firmware/native_apps/settings`，恢复实际 CMake 注册／查询与原唯一入口 guard，更新当前 Host fixture 和 staging；保留稳定 App ID、当前 Owner／BLE 修复和 `ESPOCKET_SETTINGS_VER_*` 的正确供给，不用回退宏或反向 guard 掩盖路径问题。当前映射审计显示 accepted `ef84c530` 的 90 个路径映射中 87 个 blob 相同，旧候选不能替代当前组合检查。源码恢复须固定交付、独立审查、完整当前代码／Host 与适用 production 后再考虑候选；Markdown 的独立待决范围和设备 UNKNOWN 均不因此解除。

2026-11-04 累计固定87622126（真实cc7基线、220路径）已收取delivery4bb，完整独立Standards／Spec审查无已确认缺陷，正式独立快照check77e430ce的64测试全部raw0／无skip。87文件已迁移、稳定AppID与导航Owner保留；265许可证正文不变。私有配对lease／单调epoch与HAL stop-only仅取消临时请求，不disconnect／close／forget。初始auto-reconnect探针未走真实open_mouse强制false前提，P1已撤回并保留，不据此改代码。源码已限定接受，串行合入PR14待执行；当前完整链接11场景、完整组合、production／manifest、真机蓝牙／物理门槛仍未通过，因此本票保持开放。证据及所有失败／限制见[本轮记录](../../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md)。

2026-11-04 preparing修复 ae2b1dad011c03693ad1be64822d81ecbca6824a 经不同身份累计独立审查限定通过；完整组合、同步provider和真机仍未验。本票已领取并真实绑定 claim-4e4d36f330794becb4fa73ad68124170，从该固定输入在独立worktree执行目录迁移／BLE回归。并行Weather独占两条Product fixture测试／资源文件，本source阶段对其只读，需回报精确后继patch，由父在Weather交付后串行补齐并独立复验；因此不提前声称完整装配已切到唯一入口。首次宽Host scope领取因真实写冲突raw2拒绝，收窄互斥范围后只成功领取一次。

2026-11-04 前一有界 audit 仅确认现有 Settings 已使用 Native App API 和既有 BLE Owner，不等于本票明确要求的正式目录迁移／配对功能完成；该 claim failed、没有产品交付，不能以 API 现状关闭本票。`firmware/native_apps/settings` 唯一产品入口及全部原清单继续执行。当前 Settings preparing 独立审查已发现三个须修复的偏好／Owner 边界，迁移应复用修复后的固定输入并遵守单 writer，不与其源修复双写；见[本轮恢复记录](../../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md)。

当前 `firmware/components/espocket_settings` 已包含部分 BLE bridge/action 实现，相关代码可复用，但现状不等于 Native App 目录迁移或真机配对验收完成。已有 `espocket_hid` 与 `ble_remote` 的 Owner／endpoint 契约必须作为迁移输入核对。


2026-11-04 当前后继：PR14 已由用户合并至 bd285d3。Settings runner 固定 ef0acc1 经独立审查及正式 check62b 原始0，作为 delivery90d 源码接受，尚待当前 develop 串行集成；原11场景是已核验的 fresh8ff 构建产物在 ef0 精确 staging 后续跑，不冒称 ef0 重编译或当前完整组合通过。用户新报 BLE 连接后卡死和不能返回 Launcher，按[新故障授权](../../039-parallel-delivery/records/2026-11-04-user-bugs-and-monitoring.md)独立分诊，旧端点替身测试2项通过不能替代真实连接复现。完整组合、production、蓝牙互操作及物理条件继续开放。

2026-11-04 HID 两测试默认输入修复 c06 经独立报告 ddd8ee13 和正式 SOURCE check24bd 原始0接受，串行 integration7326 合入当前14adf。原9项测试默认／有效显式输入均0skip通过，污染显式输入仍由原guard拒绝，原harness／assertions未改。当前组合自身完整check50c05在途，PR15保持draft；不能借源码定向通过关闭本票。设备gen3已恢复并合法释放；新gen4按用户四问题指令单Operator只读准备，连接BLE分支仍需实际配对peer证据。详见[本轮记录](../../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md)。

2026-11-04 接续：完整check50发现System仍查询旧组件名；一行产品修复ef84已登记deliverydb41，原7项真实CMake/staging通过，adapter既有skip1保留。不同身份独立审查和正式SOURCE快照已接续；完整组合、production与设备验收仍开放。18份已批准归档及BLE单次失败后的恢复证据见同一[本轮记录](../../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md)。

2026-11-04 当前：一行ef84经不同身份review6708与正式SOURCE71e4接受，唯一串行至96e1；新组合自身check1b097正在完整原入口运行，PR15已FF更新且仍draft。gen4设备恢复成功并经父标准recover合法释放；旧BLEFAIL保留，不把恢复当蓝牙互操作验收。证据见同一日期记录。


2026-11-04 用户BLE卡死独立只读诊断已实际结束：reportb17a9199保留17历史证据，dfe旧设备截图显示“可以控制”，随后单次synthetic powerShort已应答、快照invalid_state；不能断言当时无真实peer，也不能把Launcher-return与系统Home=WatchFace混同。当前49f53原host客户端捕获回放raw1／Home前对照raw0，但未执行连接、Owner停机或GUI链，不能形成固件故障红绿或原因结论。明确后继为verifiedcandidate＋已识别受控peer＋连接／输入／Home／停机／snapshot底层错误的有界关联事件；精确源码锚点与诊断候选方案见 /private/tmp/espocket-ble-connected-home-red-loop-diagnostic-evidence-20261104/report.json。claimc386实际完成并合法释放；当前完整check976在途，不启动设备，不重试旧失败候选，不以stub绿灯关闭本票。


2026-11-04 生产版本宏实际修复：ee09真实目标编译失败保留，三文件53132已不同原生身份审查无缺陷并正式SOURCE checkd742两回归0skip通过；实际目标TU red1/green0、原Product5/Settings11六文件字节保持。唯一串行合至产品a9c9并释放writer。旧1c7d V7完整通过不替代a9c9自身检查；存储回收前置、完整组合、新production/manifest、真机蓝牙/物理仍待后继，因此本票保持开放。独立生命周期补丁不在本产品批次；详见[本轮记录](../../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md#settings-生产版本宏修复独立接受与新组合)。


### 2026-11-06 — 拒绝旧基线上的入口断言变更

固定 `17ff1e09f1e6424819b06b626423e3846353f3bb`（`delivery-32ea3fbbef2e4e8eb3697811da9c97ba`）只属已提交、未接受交付。独立 `claim-79dad0e5127c4774a5215e2ba5354f41` 复验拒绝该变更：它把原 Native Settings 组件名 `settings` 的入口 guard 改为接受已淘汰的 `espocket_settings`，掩盖旧基线 `bd285d3` 的产品 CMake 查询错误。原 guard 独立重放真实退出 1；修改后原三命令退出 0/0/0 及 Core staging 的 1 skip 不能抵扣此缺陷。报告 `/private/tmp/settings-independent-review-20261106.json`，SHA256 `e8b0b163b907560e1fbddd83527e4b33278dac82416d6604fe8e3ea535b10aa2`。未登记接受、未集成、未构建或部署该变更。

现有正式源码修复 `ef84c530a34e59b38c185182e1d73261a99c7838`／`delivery-db41b122ef5f44e9a79a1f7260deb214` 将 System CMake 查询改回 `settings`，保留原断言。后续沿当前已接受组合核对并保留该修复，不重复旧快照测试或以修改测试替代产品修复。当前组合的完整门禁、production 与本票原有设备／互操作边界分别取证；云 CI 保持 `user_disabled / ci_passed=false`。


2026-11-06 当前正确后继复验：实际最终组合 `0f66580049ed3b3214310742dc0c7a16cbb975bc`／tree `3af66b6f110d29a4816027c24eade75798209e7e` 已含正式 `ef84c530` 修复和原 NativeEntry guard；被拒的 `17ff1e09` 不是其祖先。不同作者 `claim-28520716930d4301b093f62533439023` 对只读 Core 的全部 70 文件按当前锁定 manifest 核验，测试前后库存／SHA 不变；原 NativeEntry 2/2、Settings discovery 7/7，均 raw0／0 skip，diff-check raw0。报告 `/private/tmp/settings-correct-successor-report-20261106.json`，SHA256 `d1f823ed4c5ba6863b2b7f89dc0550b02191799f6aa945b98a59d0db2b79bd6a`。这只接受当前正确源码的窄 Host staging 证据，最终组合自身完整 gate／production 及原设备／互操作验收仍分别未通过；不将原17ff交付升级为接受。

2026-11-07 当前前沿核对：上述已完成软件证据继续保留，不因解析到ready-for-agent重派。原所有验收checkbox不变，未通过项不升级。旧gen11预约已由用户直接批准的精确退役回执9fd679823118735aefaea278ee6da0ac8193bab4e2b24aed3250a56df601a728真实released，final_settings=UNKNOWN／restore_ok=false；不是正常恢复或本票真机通过。新单次备份范围f31185aab0a61ad21e4386b487d7dc8c530da80060be144a21f61059357fad37已在root直接问题中等待实际答复，不复用旧C、无新设备预约／入口。云CIuser_disabled／ci_passed=false。


### 2026-11-08 — 当前 Native Settings 恢复已独立接受并集成

固定源码 `240366a1f463d91a0b1a87cd1bf2c7cc2623fbe4` 经真实不同原生 UUID 独立审查 APPROVE，正式 SOURCE `check-c66e59f19fcf43d2bf3665feb5131d13` 原始退出 0；原 Native7／version2 均无跳过，原 guard 与 accepted ef84 字节一致，90 文件迁移中86字节不变，运行源码／资源／稳定AppID及Owner/BLE保留。限定接受 `delivery-03f64c371d13474b9d778743d0e9f7c7`，由唯一 writer 经 `integration-8f11abe1e21544a094071e9e7223ca11` 合至 `e1d79787c2fd203016199d206d59db0ae1574183`，tree `f1387b4036689f4064f62b1d0f626246d13c215f` 与审查源码一致，writer已终态释放。

该组合自己的全新干净快照完成锁定依赖准备及原25条代码／Host命令，实际退出0；Host260项、3项显式opt-in跳过。默认Native guard因Core变量缺失的staging跳过已另以当前manifest核验的74文件Core执行原真实CMake/staging两项，0skip通过，缓存前后库存不变。完整Product五场景12命令全部0；日志SHA256 `15ad8b2e0cd9357f4dfbfb65eb4620c5e9164dec3efca7e976e28d32f994638b`，执行摘要 `.agent-runtime/supervision/e1d7978-code-host-terminal-20261108.json`。这不是Markdown完整门禁、production、RC、CI或真机通过，原checkbox与设备／互操作边界继续开放；用户已选文档窄闭包，未批准导入145份历史文档。


### 2026-11-08 — 最小独立真机调度包

调度包 `035-native-settings` 已生成，状态 `BLOCKED_NOT_DISPATCHED`，票据验收仍待；没有打开串口或设备实际运行。当前 Native Settings 尚无匹配生产镜像；旧 registry Settings 候选不得代替本切片。

共同设备阻塞为 `DEVICE-COMMON-ADMISSION-20261108`：同一 gen12 recovery / UNKNOWN 预约保留，candidate_verified、physical_verified、preflight、restore 未成立；可信当前备份、独立读回、可用回退仍缺。Owner 为 Orchestrator／受派唯一 Device Operator；恢复条件是同一 operation 完成未知占用与健康／当前镜像核对、可信备份／回退及精确候选绑定预检，再串行派发。不等待无关文档、其他票或后置性能；不新预约、不重复构建、不绕过备份。

任务包的设备身份、实际被动枚举端口 `/dev/cu.usbmodem2101`（不是占用清理证明）、步骤、范围、owner、停止及恢复条件见本机执行账本 `.agent-runtime/supervision/device-slice-schedule-20261108.json`；逐候选完整 SHA／目录／flash_files／实存校验见 `/private/tmp/espocket-built-candidate-admission-audit-20261108/report.json`。状态分别记录为票据待验收、包已生成、设备未运行。


### 2026-11-08 — 窄文档闭包实际终态

六文件 `571eef027edd2974bc16e2c66eac64326824022c` 的原始 `scripts/check.py` 已自然退出1，260 Host tests 通过、3显式 opt-in skips，唯一失败项 Markdown 缺039Spec；原始日志 SHA `3fed9901c82dc75fd3b432bb38da476c509b4f8c837e9b504fa84865592dfbc0`。窄后继 `92774169b9ca6699cd733308efc004144e37f1e2` 仅补入真实权威039Spec（109123 bytes／SHA `eb107bf753824cff172a972bc69602b8705ca565c8fad14834f49ce11cc67b21`），保留退役状态和全部历史链接；原 Markdown 自然退出1，238条后续诊断，包括040缺失、039历史targets及14项stale ticket。未导入145文档、未弱化checker、未编造Spec，交付仍未接受／集成。原始完整gate按最新授权在新固定输入继续执行；不得把窄补丁或主目录文档检查称为集成Markdown通过。


### 2026-11-08 — 调度草案 revision 3 与独立审查发现

`035-native-settings` 仅为 `DRAFT_BLOCKED_NOT_DISPATCHED`：Currentcba NativeSettings basiccorrectness acceptance; no matchingexistingproductioncandidate。本包除共同设备条件外，明确缺少 No existingbuilt_candidate selects currentcba NativeSettings implementation；Candidate-bound managed runner argv/hash and bounded timeout/resourcebudget not fixed or independently reviewed；Fresh output/cleanup/restore runner and exact rollback inputs not fixed；Exact explicitly authorized BLEpeer identity/hostinput boundary not fixed。Owner为Orchestrator收敛本包输入、受派唯一DeviceOperator执行；本包输入固定并独立审查、共同设备条件成立且最新设备停止范围明确解除后才可派发。

上一版“已生成任务包”仅表示草案文件存在，不表示受管执行合同完整。runner argv／SHA／超时仍未固定者保持null与local blocker；冻结profile的实存hash已核对，CLI/support发现不等于对应专用case存在。019普通smoke不冒称reliability fixture，Water internal不冒称面板FPS／页面帧间隔；精确lease字符串identity与被动USB整数观察分开。最新授权保持offline-only／设备停止；没有查询、备份、刷写、新预约或重复构建。原revision1/2及审查失败保留。完整九包、owner、步骤、输出／恢复计划、各缺项和恢复条件见 `.agent-runtime/supervision/device-slice-schedule-20261108.json`；无关文档、其他票及后置性能不得成为独立基本正确性包的前置。


### 2026-11-08 — 927 原始完整检查自然终态

`Execution Status` 为 `FAILED_MARKDOWN_ONLY`。精确927快照官方依赖准备首次DNS失败与首次完整检查3项`/bin/ps`权限错误均保留；受支持权限恢复未改源代码／断言／checker，原完整命令自然退出1，25项code/Host命令通过，最终Host260tests／3显式skip／0error，唯一失败项Markdown（预备完整输入后148条诊断）。原始重试日志 SHA `29530e9295aab7ee88d34c1a73e042855e7b7f1eeaccf3c71a3a152dd9ea6625`；精确进程树审计无残留，检查operation已正常释放。

剩余040、039历史records/issues/index及原路径文档闭包仍超出本次最小039Spec补齐范围；不导入145份、不删除历史链接或放宽gate。927交付未接受／集成，不能据此冻结candidate；主目录文档绿灯不替代此失败。真实终态与逐条缺项见 `.agent-runtime/supervision/doc927-original-fullgate-terminal-20261108.json`。


### 2026-11-09 — 待审窄文档交付已独立核验

927 的单文件源复制约束经独立审查符合，但原必需检查正式 SOURCE `check-5ffde0c737d9406d9ed36ca6739d1376` 仍失败，未接受／集成。本轮实际收取与未来文档后继 blocked 的恢复条件见[独立审查记录](../records/2026-11-09-doc927-independent-review.md)。Matt Status 和原验收清单不变；不扩大145份导入或设备权限。


2026-11-09 准入对账：原 `Blocked by: None` 已与当前实际执行前沿对齐，保留 Matt Status 和全部验收条件；范围及证据见[当前授权前沿核对](../records/2026-11-09-authorized-frontier-audit.md)。这只阻塞本票未满足的后继，不阻塞其他独立授权的Host任务。

## 2026-11-09 — develop 基线 Host 后继

按[执行收件](../records/2026-11-09-develop-scope-receipt.md)，本轮Host后继不再等待历史文档范围决定：先核对真实developSpec、原门禁和净增量，再独立审查／串行集成。production、配对互操作与物理验收条件继续开放且阻塞设备阶段；本次准入不表示整票完成或设备授权。


2026-11-09 当前组合后继：真实develop039合同保留，042八路径与十路径文档范围收敛均已独立接受，并串行至 `c84b59a46df18aaeaf029f4e2737b587deeac633`；精确16净变更路径，原完整 `scripts/check.py` 在途，不借SOURCE通过代替。只读Owner核验确认当前develop的实际锁定helper与 `SETTINGS_VER_*` 等效，完整版本函数输出0.8.3，无需重放旧240366前缀修复。证据见同一[执行收件](../records/2026-11-09-develop-scope-receipt.md)；原验收checkbox、production与设备边界不变。

2026-11-09 develop Host 后继的定向结果见[本轮记录](../records/2026-11-09-develop-host-followup.md)。该记录保留 claim 准入被临时 clone 拒绝、依赖/DNS 阻塞及已通过的 Settings Native version/startup 与 BLE Host fixture 证据；不将其升级为完整 Host、production 或设备验收。
