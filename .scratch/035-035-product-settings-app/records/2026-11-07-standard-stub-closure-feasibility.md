> 仓库内审阅副本：仅将外部材料链接改为原路径文字，以符合文档链接规则；事实与结论未改。受审原件仍为 `/private/tmp/espocket-supported-stub-read-proposal-1107/closure-feasibility-report.md`，SHA256 `52f20d0acb5460df58553ed126419cee825f875e34481e0782b207c54719ccaa`。本副本不冒充受审原件的相同字节。

# 标准 stub 双读后的正常退出与诚实闭包可满足性

**结论：NOT_READY_UNDER_EXISTING_FINAL_RESTORE_CONTRACT / NO_DEVICE_GO。** 标准 stub 对适用器件存在支持的 32MiB 读取路径，不等于已有可证明的退出路径，也不补足最终正常态设置证明。即使未来双读、SHA256、覆盖与非 alias 证据全部通过，现有五项恢复条件仍不能依据本材料全部记 true；`restore_ok`、`settings_restored` 不得伪置 true。本阶段只做离线材料，未创建预约、执行设备/SDK API、打开串口、加载 stub、复位或改写真实 Store。

本材料属于 operation-66d49f3215104ca38368d44123495fbe，owner codex-01a153ef / coordinator2，CPU1/RAM256MiB/disk256MiB/w1。仅新增本报告与独立 `closure-feasibility-manifest.json`；技术作者的报告、manifest、SDK/源码、旧 B/C 与全部历史失败原样保留。须与技术报告交不同作者 SFD 联合复验，再由 TL 提出一次精确用户范围决定；本报告不构成该决定。

## 固定事实与时间边界

复用技术报告（原始材料引用：`technical-report.md`） SHA256 `f3879073f17332f9138c799ee73f0972b49b355bf13670b95ed0e4b6438b995e`，其manifest（原始材料引用：`manifest.json`） SHA256 `8239c772b3116c32d6d0c6b2e04c12bdce6dd8c3a5364781f1f017188e5ecd2d`。选定 esptool5.3.1 / stub-v1.0.0 / esp-stub-lib591ad275 的来源、S3/GD25Q256 适用条件、无插件和非安全下载分支保持不变，没有重新调查或改 SDK。

最后已有受管 normal hello 为 `dfe600f18`、协议1和 hello/snapshot/powerShort/touch/release/screenshot/screenshot.read 七项能力；依据是53b3旧报告和旧 B 可满足性复核（原始材料引用：`../gen11-approved-limited-feasibility-parent-review-1107/review.json`），不是本轮新鲜实机观测。固定0f的 TestSnapshot、dispatch、serializer 三文件与已组合67源码字节相同；仍未证明安装中的 dfe 完整镜像等同0f/67，不能把源码观察扩大成“所有固件接口均不存在”的断言。这里的缺项是**当前已验证可用的受管 normal 协议没有关键设置读回能力**。

## 正常结束合同要求真实事实

冻结0f DeviceManager._report（原始材料引用：`/private/tmp/espocket-final-019023-gate-20261106/scripts/agents/device.py:816`）要求成功报告、相同设备 identity；restore 分支要求五项均真且 hello_image 等于该份 lease 的 final_image，才设置 restore_ok。正常 release 还要求无 command、无 UNKNOWN history、最新成功且 cleanup_ok 的 immutable restore attempt；recovery/recover 同样消费本份 generation 的最新受管 restore 与原始报告 hash，最后形成正常 device-closure。见 restore门槛（原始材料引用：`/private/tmp/espocket-final-019023-gate-20261106/scripts/agents/device.py:854`）、release/closure（原始材料引用：`/private/tmp/espocket-final-019023-gate-20261106/scripts/agents/device.py:1037`）、recover（原始材料引用：`/private/tmp/espocket-final-019023-gate-20261106/scripts/agents/device.py:1172`）。

这些 API 消费操作员提交的布尔报告；能构造一份字段齐全的 JSON 不是证明字段真实的办法。Host 替身通过、没有发 Flash program 或超时后进程退出，都不能代替最终设备事实。当前没有本次试验的新 lease/fence/normal restore attempt，以下全是可满足性分析，不是 PASS 回执。

| 最终项 | 在未来明确授权并实际成功后可收集的证据 | 现在仍缺什么 |
|---|---|---|
| input_cleared | 正常协议真实 release 成功；停止全部输入生产者，严格递增 seq 的稳定 snapshot 显示 inputBusy=false，并核对所需 Home/display/page 状态 | stub/OHAI/ROM 无该 normal Owner 证据；重启清 RAM 不能代替真实 normal release/snapshot。本次未执行 |
| screenshot_released | 正常协议取得真实非零 capture_id，release 后读取**同一实际 ID**返回 invalid_state，并保留 raw/状态；不能猜 capture_id=0 | 未回正常协议时无法做；旧截屏、ACK、无句柄或重启推测均不够。本次未执行 |
| settings_restored | 在最后一次复位及正常 App 清理动作之后，对原数据条件涉及的关键偏好/数据有可信且时序一致的读回与比较 | 当前 normal 协议未暴露这些值。stub 中完整 NVS/Flash、无直接写命令及截图均不能证明最终状态；仍 UNKNOWN |
| serial_closed | 明确关闭所有拥有该 port 的句柄，主/子进程终态和新鲜 lsof 无持有者；还须评估关闭时 DTR/RTS/HUPCL 是否触发额外 reset | 关闭 SDK 对象或 CLI 退出本身不足；若 close 导致新 reset，先前 normal 状态证据已过时。本次未探测 |
| cleanup_verified | 同时有上述真实证据、正确 final_image 目标、无遗留输入/截图/串口/执行者及失败处理完成 | settings_restored 缺口与未证明的退出路径仍在；不得以其他三项潜在可证明为由把总 cleanup 置 true |

normal snapshot 只有 seq、surface、display、foregroundAppId、pageId、canBack、backPending、inputBusy、navigationAvailable；TestReply/serializer 没有关键偏好或 NVS 值。见类型（原始材料引用：`/private/tmp/espocket-final-019023-gate-20261106/firmware/components/espocket_test_adapter/include/espocket/test_protocol.hpp:17`）、分发（原始材料引用：`/private/tmp/espocket-final-019023-gate-20261106/firmware/components/espocket_test_adapter/src/test_protocol.cpp:48`）、序列化（原始材料引用：`/private/tmp/espocket-final-019023-gate-20261106/firmware/components/espocket_test_adapter/src/interaction_test_adapter.cpp:362`）。截图可证明特定可见 UI/像素与资源生命周期，不能读出完整隐藏设置、凭据、八项 Pet 元数据或所有 NVS 键。

## 退出命令与实际 reset 候选

以下是可审代码依据，不是可运行命令清单，也没有实机成功保证。

| 路径 | 固定代码实际行为 | 对本次闭包的判断 |
|---|---|---|
| D2 读取完成、关闭 host 或 SDK no-reset-stub | stub main 继续无限接收命令；末尾 flash_deinit(NULL) 不会由该循环正常到达 | 仍在 stub，不是 normal App；不能记 hello/input/settings/cleanup 成功 |
| stub FLASH_END 的 reboot 标志 | handler381–391 的 reboot 分支是 TODO | 有应答也不能证明发生重启或回 App |
| stub RUN_USER_CODE | handler966–971 直接返回 handler；WDT reset 仍 TODO，主循环未被退出 | 命令名不能作为跳回 App 的证明，不允许猜其成功 |
| SDK run / flash_finish / soft-reset / no-reset | loader.run 实际先 FLASH_BEGIN(0,0) 再 FLASH_END；S3 stub soft_reset(False) 抛出“仅ESP8266支持”分支；soft_reset(True) 也走 begin/end | 既没有修复所选 stub TODO，又引入主提案禁止的 FLASH_BEGIN。不得作为静默退出 fallback |
| S3 SDK hard_reset | 先 masked WRITE_REG 将 RTC_CNTL_OPTION1_REG（0x6000812C）的mask0x1写0，清 FORCE_DOWNLOAD_BOOT；该写异常会被捕获并忽略，再进入 RTS reset。USB-OTG另有 strap/寄存器分支，可转 watchdog；本次已知USB-Serial/JTAG不能擅自换为OTG路径 | 是需明确审查的**寄存器/控制线 reset 候选**，不是纯读 RPC 或现成成功闭包。必须新鲜核实身份、连接类型、线路行为、精确动作和绝对deadline，之后用真实 normal hello 验证 |
| S3 watchdog reset | 显式解锁/配置/启用 RTC WDT 寄存器并等待 | 是额外寄存器写与复位；不能在“read”名义下自动采用。现权限没有准入此新动作 |
| 人工 EN/真实完整断电后启动 | 是另一种需用户明确同意且硬件事实清楚的复位方式 | 不假定 PWR 短按就切断供电，不保证 RTC/Flash 配置完全恢复；仍须真实重新枚举/hello和最终条件，不能解决设置读回缺口 |

源码点：stub main27–80（原始材料引用：`sources/stub-v1.0.0/src/main.c`）、FLASH_END381–391与RUN_USER_CODE966–971（原始材料引用：`sources/stub-v1.0.0/src/command_handler.c`）、SDK loader1153–1168/2085–2116（原始材料引用：`/Users/jiyu/.espressif/python_env/idf6.0_py3.11_env/lib/python3.11/site-packages/esptool/loader.py:1153`）、SDK reset_chip2416–2452（原始材料引用：`/Users/jiyu/.espressif/python_env/idf6.0_py3.11_env/lib/python3.11/site-packages/esptool/cmds.py:2416`）、S3 hard/watchdog335–369（原始材料引用：`/Users/jiyu/.espressif/python_env/idf6.0_py3.11_env/lib/python3.11/site-packages/esptool/targets/esp32s3.py:335`）、RTS实现176–204（原始材料引用：`/Users/jiyu/.espressif/python_env/idf6.0_py3.11_env/lib/python3.11/site-packages/esptool/reset.py:176`）。

对已知非OTG、无自定义reset序列/硬件flow-control的 RTS 分支，源码是 RTS asserted→等待0.1s→deasserted；这只是代码动作，不是该板线路/芯片实际响应的测量。S3前置 RTC 写也不能因异常被忽略而声称已清位。自定义reset、OTG、flow-control、重新枚举或失败回退均须分别审定；不能只传一个 hard-reset 名称覆盖这些差异。读取停在 ACK 等待时能否有界恢复、寄存器应答超时与外部复位整体 deadline 也未得到实测证明。

## RAM、数据与正常 hello 的证明上限

- 复用技术包的精确 text/data7908B和 entry，以及 BSS_end/stack水位未知。BSS清零、栈、寄存器、clock/SPI状态及 opaque ROM attach 副作用不能缩成“只读 Flash所以未改变设备”。复位是重新启动，不能恢复进入 ROM 前的 RAM、队列、截图对象或正在运行的 App 上下文。也没有证据证明一次 reset 恢复了全部 Flash 状态位；ROM attach 内部状态/WEL/保护位边界仍 UNKNOWN。
- 真正返回 normal hello 才能证明对应协议端点在该时刻可响应；需核对新鲜硬件/端口身份、协议版本、所需 capabilities、准确 runtime label及新请求/响应。`dfe600f18` 只是一段 runtime identity 标签，不是完整固件 SHA、候选来源、整个 App/32MiB Flash、NVS或物理体验证明。OHAI、ROM sync、SDK返回和旧 hello 均不等价。
- 合格全双读可证明**采集时刻**获得的字节/覆盖/独立SHA与经审查的非alias证据；stub的16B MD5只证明对应传输内容，不能替独立SHA/物理地址独立性。均匀内容相等仍可能无法建立不等 witness；不允许修改 Flash 制造差异。此报告不把主技术包的静态支持升级为已经完成可信备份。
- 两 pass 停在 ROM/stub，可避免正常 App 在两次读取之间运行；但最后一次正常 boot、Home/display/input/screenshot 清理可触发 App 自主持久化。旧 B 的 Mute/Volume精确差异及八Pet限定规则不豁免未知新变化；32MiB全读也不会新增 final normal settings endpoint。
- “再读一次最终 NVS”不能无条件解决：如果为读回再进 ROM，之后又必须 boot 回正常态，该采样仍先于最后 boot。若不回 normal，则未满足 normal hello/input/display 等终态；不能用无限 read/reset 循环把两个不同时间的事实拼成一个最终状态。原NOT_READY（原始材料引用：`../gen11-approved-limited-closure-preparation-1107/feasibility.json`）及30d361复核（原始材料引用：`../gen11-approved-limited-feasibility-parent-review-1107/review.json`）的核心时序缺口依旧成立。

## 可审的概念序列与停止点

在新的明确授权、实现和独立审查均存在之前，下列步骤不得执行；仅给 joint review 核对依赖顺序。

1. 先确定新的预约身份/fence、数据基线和 final_image语义、精确硬件/安全状态/传输、允许的 RAM/寄存器/控制线动作、收集器绝对deadline、保留预算及失败占用责任。旧gen11/token/C不可复用。退出与最终设置证明缺项未解决时，不能因为读取能力成立就准入 stub。
2. 若未来获准收集，仅在事先已审、可失败的退出责任下进入 ROM/选定 stub；保持主报告的完整双读/独立验证/非alias/无擦写与全保留条件。不能用本报告授予任何 RPC 或复位权限。
3. 完成或失败后停止新读；按**事先明确允许的精确复位机制**尝试退出。不能用 FLASH_END/RUN_USER_CODE TODO、SDK run、no-reset或隐式fallback补位。120s退出预留只是主提案的待审上界，不是设备一定恢复的保证；host到期或杀进程不能替代设备恢复。
4. 如有实际 normal hello，核对新鲜 identity/label/capabilities，再做真实 release、稳定 Home/input/display、真实capture-ID释放证明。最后一次会改变设备状态的动作之后仍需要关键设置/数据证据。关闭 serial 的控制线副作用也必须纳入此顺序，而非默认无副作用。
5. 只有所有数据/正常态/进程/串口条件**真实满足**，才由新的受管 restore attempt 与独立复验驱动现有正常 release/recover。任一 UNKNOWN/失败仍保存 partial/raw/attempt并保留占用，不预先承诺正常 release，也不预设重复一次 C。

## 当前可行选择与待决定边界

| 选择 | 当前状态 | 需要什么，不能误称什么 |
|---|---|---|
| 继续离线：联合审查读取技术、退出序列、证据时序和实现前检 | 可在现权限内继续；本包就是此材料 | 不触设备，不把静态/Host结论写成backup/restore/device PASS |
| 保持原五项严格终态要求，补足 final normal settings/data证据能力与受审退出实现 | NOT_READY，需另外明确授权的能力开发/部署与完整门槛 | 现安装镜像未验证有该能力；不能擅自改协议/固件/刷写或把待开发接口当现成可用。首次部署同样受可信完整备份等原门槛约束 |
| 由 TL 提出精确的数据采样时刻、复位副作用、未知范围和失败占用处置选择供用户决定 | 只能作为新范围问题，尚不可执行 | 用户若考虑新的终态证据语义，仍须明确决定、相符受管结束语义与不同作者复验；不得沿旧合同虚构settings_restored=true，不得默认又一次C或借旧C放行 |
| 额外人工观察 reset/Home/可见设置 | 需新设备/物理范围决定；不足以单独满足旧严格合同 | 可见页面不覆盖隐藏偏好/全部NVS和正常App后续持久化，不能单凭人工看见首页就设所有恢复条件真 |

已完成的gen11 C退役回执（原始材料引用：`/Users/jiyu/Code/personal/@projects/ESPocket/.agent-runtime/records/device-reservation-retirement/device-reservation-retirement-gen11-5de789-20261107.json`）明确 USER_RETIRED_WITH_UNKNOWN、restore_ok=false、final_settings=UNKNOWN，SHA256 `9fd679823118735aefaea278ee6da0ac8193bab4e2b24aed3250a56df601a728`。它只结束那一份预约资源，没有证明设置、镜像或正常恢复成功，也没有给下一次 stub/RAM/reset 或 UNKNOWN释放授权。所有未来刷写仍需完整32MiB双读、独立验证和原预检/数据/回退门槛；本提案不修改这些规则。

## 本轮验证与限制

仅静态阅读上述真实源码及既有 immutable/报告。stdlib只读核对技术报告/manifest固定hash、技术包source-hashes全部引用，以及当前67协议三文件与冻结0f字节相同；没有 import/调用 esptool、serial、Store或DeviceManager API，也没有新可运行入口、SDK修改、采集、reset、实际占用探测或真实账本写。Host设备成功控制未做、也未伪造。精确hash/引用和离线检查结果在独立 closure manifest；技术作者原包的报告与manifest前后hash保持不变。当前结论仍 NO_DEVICE_GO，需SFD联合review与TL的新精确范围决定。
