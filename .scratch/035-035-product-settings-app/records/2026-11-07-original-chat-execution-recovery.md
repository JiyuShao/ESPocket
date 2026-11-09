# 原 chat 执行恢复：单次备份准备

TECH-LEAD-ORIGINAL-CHAT-RECOVERY-20261107 已实际恢复工具执行。账本仍为 codex-01a153ef／generation2；未接管、未新领取、未改变已批准范围。批准沿用[直接批准](2026-11-07-single-backup-direct-approval.md)，authority SHA256 4614616ebc9f05602f90c7dd676b453889b218b54972c16bb866dd30be7cc955，scope SHA256 f31185aab0a61ad21e4386b487d7dc8c530da80060be144a21f61059357fad37。

实际源码 /private/tmp/espocket-final-019023-gate-20261106 为 0f66580049ed3b3214310742dc0c7a16cbb975bc，Weather /private/tmp/espocket-weather-0506-integration-20261107 为 67f972264007710a0c16e6404738e8410a16027f，均 git status 干净。没有重跑已成功 Host／production。

operation-17fd4cee041f4e6093c877a93475b552 与 operation-3d04c1301d214a789b9bffd32c455443 均仍 active。旧作者原生列表已无记录；旧 credit failure 不证明子进程终止。实现目录仅有 load.json（SHA256 ffd20a3354fc4918d8e2bcecbaae0abd9da495a0226db23eeb2945f0913ecb0e），没有可执行包或最终独立审查。前检已有预算／USB清单，投影251822080B仅为准备期快照，不是 Device GO。

旧证据超过一个 heartbeat，观测标为 STALE 并保留原占用。恢复时 ps 被当前沙箱拒绝（operation not permitted），lsof 返回1且输出为空；不能据此确认完整进程／串口清理。当前审批策略不允许提权，因此不重复申请、不绕过。恢复条件是通过允许的宿主进程可见性核实旧工具及其子进程已终止，再续接原实现写入范围；未知期间不释放预约或启动冲突写入。

已沿原前检 operation 启动只读续接 worker /root/backup_preflight_recovery_1107，独占新输出 /private/tmp/espocket-backup-recovery-audit-1107，只读旧实现／前检目录，核对SDK固定来源、预算覆盖及隐式操作风险；不新领取，不覆盖旧文件，不触串口或设备。固定交付收到后补记结果。

设备仍为旧gen11 released，restore_ok=false；未创建新设备预约、token或设备命令。完整固定实现、不同作者最终独立审查、fresh身份／安全／预算／占用等门槛未齐，继续 NO_DEVICE_GO。云CI保持user_disabled／ci_passed=false。

Tech Lead随后报告其聊天已auto_review且提权只读ps成功；本root当前有效开发者权限仍明确never／禁止sandbox_permissions，不能以跨chat消息替换。尝试通过既有跨chat工具回执时，工具明确拒绝：`MCP tool call requires approval, but approval policy is never`。未执行提权或绕过；需宿主向本回合实际加载受支持权限，或提供可核实的精确旧进程结束证据。原单次scope不需重复批准。

## 离线交付与原实现后继

已核验前检恢复manifest全部8项文件的大小／hash，manifest SHA256 2947034050e8f2a294740be667662b4fc2a10931871da031e709d96e4d9f5061，report SHA256 a5f9261e45e5fd1771470008ff983df4c0be3ad10dc2195615674a9a3f3d64bb。批准／scope、固定SDK／官方stub来源全部吻合，1777旧成员无缺失、9个旧attempt hash保留；inventory.log扫描后变化，最终预算必须重新冻结，并纳入新审计目录。固定SDK uses_usb_otg仅VID/PID判定，没有UARTDEV读取，已纠正继承摘要，不新增设备读取。默认connect／run_stub／read_flash／hard_reset有隐式动作或异常吞没风险，私有实现须逐步白名单、失败拒绝。

已读取Tech Lead实际只读ps回执 /private/tmp/espocket-tech-lead-recovery-process-observation-20261107.json（2026-11-07T14:06:21Z raw0）：两个旧输出路径均无匹配进程。root随后lsof +D两旧目录raw1、空输出。结合旧原生作者不存在，足以让只读准备的独立后继在新目录工作；仍不宣称全部旧子进程／设备清理通过，不释放原预约、不覆盖旧目录。

沿原implementation operation17fd4c启动 backup_implementation_resume_1107，独占新目录 /private/tmp/espocket-single-stub-backup-20261107-f31185aa/implementation-resumed/。固定scope与原资源继续有效，不新领取；新设备generation／operation／token／GO保持空。先完成离线包、Host失败控制与仿真，未知adapter路径硬拒绝，收固定交付后才安排不同作者最终独立审查。此派工是真实后继，不是Device GO。

本次control finish原始退出3及JSON保留 /private/tmp/espocket-recovery-finish-1107.json；旧组合／拒绝基线动作不授权重跑当前0f／67已成功检查或重开039。两个原operation跟进仍有效，项目不记全部完成。

后继恢复决定已明确：Tech Lead补充目录FD回执（14:08:37Z raw1、无行无stderr），root重算旧load／inventory.log／两个脚本hash与首次恢复快照一致。原生旧作者不存在、精确路径ps无匹配及目录FD观察与不变性结合，允许原operation在新目录继续离线实现，不再以泛化全局UNKNOWN阻塞该准备；没有声称设备或全局cleanup通过。前检worker沿原operation继续只读SPI间接寄存器调用链，独占 /private/tmp/espocket-backup-spi-contract-1107；实现worker保持实际串口／Store硬拒绝。

## Host部分增量已收取，真实适配后继已派发

Host manifest `3b2f568f6f14d0e54934d61e54981eafa958a701735e9fb7f6f78650b9a46c46`，report `dc9e800c8981711b131bfeead0ed94271141c9882e4591e33282ea950f4b2580`，root逐成员大小／hash核验通过；作者最终15tests／0skip raw0，真实64MiB Host双遍stream及独立验证／alias负控。全部中间失败保留。状态仅为固定Host部分增量，尚非完整设备包。已在operation60098a6ed37a43979df218f4f4e4b1ef（CPU1／RAM512／disk64）派发不同作者backup_fixed_host_review_1107，独立实际复验输出 /private/tmp/espocket-single-backup-host-review-1107。

在同一原operation17fd4c沿原授权派发真实未完后继：作者独占新目录 transport-resumed/，实现最窄serial／managed adapter、fresh关联hello及root限定UNKNOWN结束guard/schema；无设备fence时继续硬拒绝。固定Host原包保持不变。若现有stage必须伪backup_ready／rollback_ready或其他契约不满足，须给精确字段／调用／行号诊断，禁止假true；不能把占位入口拒绝所有执行当最终完成。

SPI契约manifest28ce7454已逐成员核验。默认cmds.attach_flash隐含XMC及66/99 reset，专用实现不能调用；只使用已审必要原语。ROM内部attach/config副作用原scope已披露，独立审查如实判断，不新增设备动作或臆称完全恢复。

原前检operation3d04c在实际原生终态、精确路径ps／目录FD／旧文件不变性、续接worker同步命令结束证据结合后已通过CLI结束；此仅离线前检预约，不是设备释放或restore成功。实现17fd4c和独立审查60098a在途。GOAL-STUB-PARTIAL-DELIVERY-SUCCESSOR-20261107已由这些真实派工接续。

## 独立复验实际拒绝及修复后继

独立review报告SHA256 `634ddce782391990edc32300c1c0b9756fe4fe3e4874f4c4810b92b516a7a1b3`，manifest `00476f23f759102f56f54fbe5d8a83e882d0f16489377b56d3810d03c2b80dc9`，root已核验成员hash；结论REQUEST_CHANGES／NO_DEVICE_GO。13个独立探针复现三项P2：原清单内且不在extra_paths的失败文件消失仍可ACCEPT预算；RTC回读-2或1<<40仍触发RTS；security未知flag0x80000000可接受。固定SDK已知flags仅bits0..10，API支持值不能臆造。原suite独立迁移一次路径假设失败保留，补齐review目录后只重跑该项通过；完整64MiB／alias负控实际通过，不能以此覆盖三项真实缺陷。

作者在同原implementation operation接到精确复现参数及固定报告，将创建新implementation-v2修复并固定，原3b2f增量／原失败不改写；不同作者沿同review operation等待精确新manifest复验。实际transport／hello／限定ending仍是后继，未把占位拒绝入口当最终目标。所有设备门槛继续关闭。

## 当前基线增量与真实适配

沿 `TECH-LEAD-CURRENT-BASELINE-DELTA-20261107` 复用既有scope／SDK／审计／SPI合同及容量快照，未另造等价研究。Host v2独立复验结论 `LIMITED_HOST_INCREMENT_PASS / NO_DEVICE_GO`，报告SHA `f3a88e34791a1fde60ff3f05cce9ae789f9e4239152d06d8627e95f7dd6eb541`，manifest `678047cb39b04228b0efc75d341303739519de4f91507c82203713c777dc00c5`；15项定向测试与20项独立探针raw0，三项修复闭合。最终容量需另 pin 当前279B inventory.log SHA `7106141f98f565064344174b4d14c029d073fa84e0f7a05ca168f11bb5a4f222`。

真实私有transport已交付到 `/private/tmp/espocket-single-stub-backup-20261107-f31185aa/transport-resumed/`，作者报告SHA `4d1954d68b44394c3f641ccf4c09e227163966230b123f6a33bb967a960bc8b`；其原manifest在作者追加报告后出现stale hash，已要求重新生成固定manifest，未接受该交付为完成。transport状态仍 `NOT_READY_FOR_DEVICE_GO`：入口无绑定时硬拒绝串口，含同FD、真实RTS→DTR展开、nonce hello和UNKNOWN清理schema，但未有设备hello／managed report／root ending消费。

下一动作是收取新manifest后由不同作者独立复验transport具体变更，再对完整包重冻结预算与fresh设备fence；任何缺失仍精确记录。

transport独立审查报告SHA `c206fefa3bf650e0331c3558fcb37880954dc43cb2df72c682a649915d3de643`，manifest `729f01ac3621c37e70a6565bcd699f4a2638f942eb83900328f712593d0d64f4`，结论REQUEST_CHANGES／NO_DEVICE_GO。固定transport v3虽修复RTC坏值无RTS并重生成manifest `a58ec27e3f9594b759bfe4b0e6576a031a042174ac67f22a6b652be853761098`，独立固定测试仍发现此前RTC测试事件调用错误及RPC `read_reg` response_bytes=0不解析4B寄存器payload、write_reg响应契约缺失。作者已接精确原始协议修复，不接受当前adapter进入设备前检。

TECH-LEAD-COMPLETE-ENTRY-NOW-20261107 已收取：继续同一operation集中闭合managed受管接入、fresh真实身份／hello、失败安全收尾及root task-bound UNKNOWN消费；不再把准备增量当最终交付。transport v4 manifest `07b48025bdee2041b1b8b56d7d68ab2f49e91a9a465778a9b9c7027d0097b9c6`／report `d74d879d3e5321008711109d55707606c57f693ee62fdeefc6755895d96a7982` 已收取，6 fake-serial tests raw0；独立作者正在复验。完整入口固定后才审整包、重冻预算并决定唯一Device Operator，当前仍无设备动作。

transport v4独立增量复验已PASS：报告SHA `35f2ddb1d6773d436986614f5885c27a73733243a69942298e1aa73f444b3e05`，manifest `931c9e37adf5a5fc1eb8ca583d9c8134437518deaf0f273dc17aa37b44ea0469`；固定v4 7成员逐项hash，独立6 tests／0skip raw0，READ/WRITE_REG响应及错误拒绝、RTC非法读回零RTS、fence／line／nonce均通过。报告保留旧“4 tests”历史文字与v4日志不一致，按实际代码与6/0结果核验。该增量仍明确缺真实serial／fresh hello／managed binding／root UNKNOWN ending，NO_DEVICE_GO。

## 完整入口包已固定，等待最终独立审查

作者已固定14成员完整入口包：manifest `907ab07aff3129d42c83f07f2c6acfa2ae8dd6221ef1ab649670f8d81bd8e808`，report `db82902f466fbd3bbd902586d79d1368762ee58b3bb280eb3cceddfadad4180e`；root逐成员大小／hash核验无误。空binding入口实际两次exit2，均在serial/backend import/open前拒绝 `Device GO required before serial open`；无串口、managed report、Store或设备动作。新增run_entry、ending-schema及backend-blocker精确记录现有backend无法以普通release表达用户批准的UNKNOWN结束；task_ending仅root消费，restore_ok=false和全部UNKNOWN保持。

已沿同一operation60098a触发不同作者完整入口独立审查；结果需区分完整包审查PASS与设备GO。当前完整包仍 `COMPLETE_TASK_ENTRY_NOT_READY_FOR_DEVICE_GO`，尚无fresh device generation／operation／token或真实hello。

## 完整入口主张拒绝：仍为 deny-all

Tech Lead复核固定 `run_entry.py`：`main()` 仅在 `--dry-run` 调用 `require_live_binding`，随后无条件 `raise Refused('complete live runner remains gated...')`；即使未来有效 generation／operation／token／GO 也不会进入串口读取。`task_ending()`仍只是纯guard。因此 `907ab07a…` 只能作为有限 fence／schema 增量，拒绝其“完整可执行包”主张，保留 manifest/report/独立复验及backend blocker。

已对同一operation17fd4c触发新作者turn，要求实现有效绑定后的实际采集、fresh hello、失败安全收尾和root task-bound ending消费；离线fake managed路径必须覆盖成功控制流及失败分支，不能伪造preflight/rollback或增加Store/release绕过。该范围仍在用户已批准f31185aa内，当前没有设备动作。

Tech Lead复核又确认：虽然包新增 `fake-entry-command.log` 与离线完整状态机，但 `main()` 仍在dry-run后无条件拒绝，仍属deny-all；`offline_fake_flow()`未接入有效binding主路径。该完整入口主张继续拒绝，要求作者将有效binding接入真实入口（离线fake仅测试控制），并修正backend-blocker release行号：实际 `device.py:1004-1018`，UNKNOWN拒绝在1007-1009；保留现有backend无法普通release的精确限制。

最新核验仍拒绝完整入口：`run_entry.py` 的main在dry-run后无条件raise，新增 `offline_fake_flow` 仍未接入有效binding主路径；即使非空binding也不会执行采集。当前目录manifest已变为19成员并含reviewer fixture，非原14成员907包，且需重新冻结；审查者已指出该共享目录污染。作者已被要求停止追加占位日志，先把有效binding接入真实采集函数（fake仅离线注入验证），修正backend release行号并排除/明确reviewer artifact。

作者后续将dry-run fake flow接入main并固定25成员manifest `6c78e383d214f0dd35774f79675145ed4e1242d3527d278ed86cee20d43efd65`；root核验25/25 hash。null binding仍exit2。但非dry-run有效binding仍无条件 `Refused('live execution requires root-injected managed hooks...')`，因此该包仍是fake-only／NO_DEVICE_GO，不能当真实采集入口。独立审查结论仅ENTRY_BEHAVIOR_PASS，且MANIFEST_RECONCILIATION_REQUIRED；当前后继继续补齐真实受管执行接入。

作者新turn已补齐 `run_entry --hooks live` 的非fake绑定fence与动态runner contract，固定manifest `76d75f65525279d183096583cc9742e07a3d08bbe8f1e507e106257d3e887bf9`、report `2f293ab880dc26bca6ed54e4b1ccac4ff1aa0feb93a035294c039691908b34cf`。但当前包仅提供外部绝对module/function契约，没有具体live runner module；缺module时fail-closed。因此这是受管接入接口增量，仍不是独立真实采集完整包。已要求作者补齐具体runner或固定精确权限/backend缺项，保持无串口、无GO。

最终36成员manifest `5808fac1afea486681aa5981def3ad3b7fd5c1a459fe4dece91a5d81afd076e0` 已核验无漂移；独立具体runner复验结论REQUEST_CHANGES。阻断为：Serial未实证精确PORT绑定；security请求未带20B response长度；缺RDID/SPI_ATTACH/SPI_SET_PARAMS；RTC事件回调类型错误；异常finally未关闭io/port。已沿同一operation触发作者修复，并安排原独立作者只复验这些变更，设备继续NO_DEVICE_GO。

## 完整包复验通过，设备前检被现场证据阻断

失败收尾修复后，最新完整包 `e06d5f10ff7e5264f1230b949c028e4166fac3f5f3dfdb869e253642ae087ebb`／报告 `861569556814e159e2028d8d2862fd9c1f7ba8cd488da10cbb102a843bc1072c` 已由不同作者独立复验：`PASS_FAILURE_CLOSE_DELTA / COMPLETE_TASK_ENTRY`，审查报告 `420c419da95f49e86683d06d39d64ade978b040aedbe27b2a9687ca76821021`、manifest `fb89783593aba69f3225bc51d79ab9b246958aae78561efad0e37bc83f258e89`。

当前实际前检：源码0f clean；包63成员hash无漂移；/private/tmp可用2196934656B。新鲜USB身份核对失败（`ioreg`：can't open file）；lsof端口查询exit1空输出，仅表示该次未列出，不能证明全局无占用。旧gen11虽released／restore_ok=false，账本仍保留历史manager PID/PGID字段，不能作为新鲜清理证明。故当前BLOCKED_FRESH_IDENTITY_AND_OCCUPANCY_UNKNOWN：未acquire新lease、未开串口、未执行设备命令。恢复条件是受支持的只读host USB身份与精确进程/端口审计，再绑定唯一新generation／operation／token后由单一Device Operator执行。

## gen12设备前检被受管进程身份门槛阻断

唯一Device Operator已实际调用受管 `device.py --stage preflight`，raw exit2：`BLOCKED: Process identity inspection unavailable; cannot prove cleanup`。未开串口、无attempt、lease仍held generation12／operation-2b02d9a639d747568943dd1ca4b20b57、preflight_ok=false、restore_ok=false。

Tech Lead旁证 `/private/tmp/espocket-tech-lead-device-preflight-observation-1108.json`（16:02:14Z）显示USB身份A0:F2:62:E3:0B:68、VID12346/PID4097、两个端口节点存在，lsof与历史PID查询为空；这只限定时点旁证，不能替代受管进程身份证明或Device GO。此前operator的ioreg断言失败空文件保留为失败证据。按协议不重试已知权限失败、不release未知占用；恢复条件是受支持的进程身份检查能力，再在同一gen12 fence下fresh重检。
