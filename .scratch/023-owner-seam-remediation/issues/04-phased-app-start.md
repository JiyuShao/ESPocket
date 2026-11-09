# 04 — Core 分阶段启动

**What to build:** 原 Core 持有启动进度与取消／失败回滚，GUI 等待释放 App Owner；明确单阶段阻塞与 250ms 尚未完成。

**Blocked by:** 当前候选的准备态、取消／失败回滚、退出与生命周期基本正确性仍按原证据验收；单阶段耗时、三次250ms与顶部下拉性能测量后置，不作其他独立功能开发前置。

**Status:** ready-for-agent

2026-11-04 Settings 三P1后继已登记 `delivery-c18e3d8f16ee4c718e6f70a8beb518fa`，固定 ae2b1dad011c03693ad1be64822d81ecbca6824a。原合同三命令实际原样 raw0，准备2项包含11个 native 场景及安装副作用探针、原Settings4项；原 RED及编译失败保留。父核验877项原证据与222项补录引用、实际进程退出后释放作者claim。不同身份独立 reviewer 已领 claim-c2b1a98edd6c4c9fb4c11ba6dcb1a90b 并绑定，审查完整 cc7bb..ae2b1。Host 单场景响应不能代替原三次／真机250ms；完整组合、production与硬件服务效果仍待，票不关闭。

2026-11-04 独立审查拒绝 Settings preparing 固定 efe8c250：真实组件探针证实安装阶段在偏好读取前应用 Wi-Fi false，准备完成回调仍同步读取 debug 偏好，首次合法缺键会进入无法完成的准备失败；原 failure fixture 未验证提示／重试。原“准备态”用户批准持续有效，后继按该批准修复并补真实成功／失败／重试／超时／重开迟到结果回归。现有目标 fixture 通过不替代这些边界，250ms 真机条件保持；[本轮实际审查与后继](../../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md)。

2026-11-03 当前执行前沿：GUI固定56f572d的正式SOURCE1da因RSS探针2.426秒／freshness2.0失败，未接受或集成。小型真实差分未复现自然慢因；不调大门槛、不用定向PID查询丢失后代发现。现沿operation18828准备仅监控时间证据补充，独立复验后才允许新SOURCE；Product594／组合7a9f已通过并发布PR12，不能替代GUI生产补丁的新组合／production及250ms真机条件。具体结果、原失败与后继见[当前诊断收件](../../039-parallel-delivery/records/2026-11-03-product-source-acceptance-and-gui-handoff.md#诊断收件与最小观测后继)。

## Acceptance

- [ ] 单个阻塞阶段耗时治理完成，启动期间顶部下拉与 PWR 响应达到 250ms。
- [ ] 检查同步启动与 PWR 消费的真实执行路径，在 Owner 边界解决阻塞；只增加 Loading UI 不构成完成。
- [ ] 在慢 Native/Runtime 启动、失败启动与输入竞争中记录 PWR 识别时刻和 Watch Face 到达时刻，各场景三次测量均满足 250 ms，保留实际值与失败。
- [ ] 启动 Loading 后单个阻塞阶段仍可及时处理顶部下拉；023 已释放 GUI 等待，阶段内阻塞尚不能满足。

- [x] 实现与有意义主机回归通过。
- [x] 固件主机检查、Markdown 和完整产品构建通过（统一命令的文档失败已单独复查修复）。
- [ ] 真机对应视觉／性能／电源／启动响应验收完成。

## Comments

真机未验证时保持开放；离线 evidence 另写入 records。

[离线结果与未验证条件](../records/2026-10-08-offline-remediation.md)。

2026-10-08 后续治理：真实 Chat on_start 在注入 500ms Agent 查询时同步占用 App Owner 500ms；已建立并运行失败回归。Agent discovery、网络探测与启动前 Agent 配置改为现有 async bridge，并按 Running Instance epoch 撤销旧结果。Core 各启动阶段补可开启的 Owner 占用诊断，GUI prepare 复用既有分步骤 profile。服务绑定、本地配置读取、GUI parse 与其他 App callback 仍待真实耗时治理，250ms 验收不关闭。

[启动阻塞治理与回归证据](../records/2026-10-08-startup-responsiveness.md)。

2026-10-08 继续治理：Chat 0.1.5 的配置／Coze 私钥慢读已有红灯复现，现改为原 StorageRead async bridge。剩余服务绑定的慢调用复现仍失败，Runtime 与 GUI 锁的同步路径已核对；后续按真实 Owner 治理 pending bind 清理和 GUI／Runtime prepare，不能关闭 250ms 条件。见[路径审计与配置读取证据](../records/2026-10-08-startup-storage.md)。

2026-10-08 审查收敛：同步与分阶段启动共用私有阶段操作和失败分类，developer-mode 提示一致性由修复前失败、修复后通过的真实入口回归验证。服务绑定与 GUI／Runtime 阻塞仍开放；见[共享实现证据](../records/2026-10-08-core-start-sharing.md)。

2026-10-16：在无真机条件下完成本批离线收尾：分阶段启动、取消、迟到 GUI future、失败清理和重复实例回归继续通过；新增 Chat transcript UI 合并后不改变启动 Owner 边界。单阶段 Runtime/Native callback 的真实耗时与 250ms 顶部下拉/PWR 门槛仍保留设备验收。


2026-10-19：承接 [019/04](../../019-system-shell-remediation/issues/04-add-loading-and-responsive-startup.md) 的 Owner 阻塞治理／三次 PWR 测量和 [021/01](../../021-global-quick-settings/issues/01-global-pull-overlay.md) 的阶段内顶部下拉条件，以上三项按原文保持未勾选。本票唯一持有共享启动代码治理及其响应证据；PWR 的 250ms 起点为短按已识别，另记识别耗时。019/04 继续持有动画／Loading 呈现，021/01 继续持有各页面恢复／源切换和真实触摸验收，历史红灯不改判。

2026-10-29：完成真实ServiceBinding／ServiceManager／ServiceBase／HostBridge方法故障矩阵研究，编译16个完整生产方法、以9场景执行相关路径，用于验证调用线程、引用回收及直接后台化的迟到登记风险；未实现产品修复，不改变公开API／启动语义或物理250ms验收。见[服务绑定Owner研究与具体后继](../records/2026-10-29-service-binding-owner-diagnosis.md)。

2026-10-29 离线准入澄清：内部Owner诊断可独立执行；单阶段治理、三次250ms及全部设备物理条件保持未完成。公开API扩展仍待明确设计决定，不以研究记录批准。


2026-11-02：固定858a的真实入口离线诊断保留同步绑定500ms红灯，没有已支持的私有异步路径可直接消除等待。新增async服务获取与限定Chat适配需公开契约决定，已提交用户选择；答复前不修改SDK/API。未把拒绝offload方案的晚到handle风险称为当前产品bug，未关闭原250ms/物理条件。见[离线审计与具体后继](../records/2026-11-02-startup-service-binding-audit.md)。

异步API待决定仅限制该具体后继；真实Runtime/GUI输入制备和已授权离线诊断仍可独立推进。原Blocked by保持None，避免把设备／单项设计等待错误提升为全票离线阻塞。

2026-11-02：真实QuickJS-ng0.14.0／GUI完整18 TU及服务闭包的有界proof已通过，父复核报告887cb2和61份artifact并安全释放前置预约；真实JS重开、旧Promise隔离、GUI retained DOM及迟到旧event有原生证据。完整Core Running Instance组合仍是版本化Host回归后继，已在独立46b基线worktree领取并实际bind，不据此关闭单阶段250ms或物理条件；公开async服务API仍待原设计决定。见[当日执行记录](../../039-parallel-delivery/records/2026-11-02-execution-frontier-and-device-diagnostics.md)。


2026-11-02 明确用户决定approve-chat-async-service-start-20261102-01：在解释同步服务准备会阻塞Chat入口、UI先显示“准备中”后，用户答复“同意，按这个方向实现”。批准新增brookesia.start_service_async(name, timeout_ms)并保留旧同步start_service；第一实现限定Chat的Device／AgentManager／AudioPlayback取得与经验证的provider串行取得／最终停止lane，服务就绪前不激活Agent或音频。请求绑定真实Running Instance／注册epoch，退出／超时／unregister／重启撤销提交资格，晚到真实binding必须回收，worker不触碰QuickJS、不在HostBridge mutex内析构或同步stop；底层hook不承诺硬取消。原公开契约待决定已解除；Runtime／GUI／任意Native慢阶段、三次250ms与物理门槛仍未通过，不能仅增加Loading关闭本票。完整后继依据[当日启动审计](../records/2026-11-02-startup-service-binding-audit.md)及其audit-and-successor-contract；将按原有容量、唯一Owner、独立review／源full／当前组合／适用production／PR流程执行。


2026-11-02 Chat异步接续：用户已批准“界面先显示准备中，Device／AgentManager／AudioPlayback后台准备，全就绪才开放操作”，旧同步API与安全撤销／退出、真机250ms保持。累计固定ad270fca5c48818e2ca6a1da05519e822ee2c8aa／tree cf34cf622dfa84a7c45dd023ec1aa9a866eb52c4；0d3a独立新鲜213TU／Chat18／staging38均0／0skip。审查的一项P3已由两处031.issue元数据修复，独立followup报告566930bc（Standards0／Spec0）核对2717路径，其余2715 blobs/modes不变，新staging38／0skip通过。最终累计delivery-f8cc已登记；原metadata登记因每条检查limits为空的raw1失败保留，normalized只补证据限制／来源，源码不变。最终正式源full首attempt check7b5e因Git worktree权限raw1失败、cleanup_unknown=false；受支持提权后的新attempt正在session46021运行。尚未接受／串行／当前组合full／新production／同PR10发布；本票真机响应、物理和完整验收继续开放。详见[当日执行记录](../../039-parallel-delivery/records/2026-11-02-execution-frontier-and-device-diagnostics.md)。


2026-11-02 Chat正式源full已接受：permission-retry的check-a5a13030bd75437182f02d4f014ed247已原始0完成，prepare／staging38／完整scriptscheck／diff全0，781发现／778执行／3既有skip，cleanup_unknown=false。不可变record SHAee9f2852a89ddbb3088475b84f21ba7e77b22649f28a09b80c698993e1af59af、完整log SHA74a0c2657a9dc59909f6753be5aa5af7c830beaaf2db965c1183127ab091394a和四日志均由父核验；以真实metadata独立review owner接受delivery-f8cc。原权限失败7b5e和全部历史失败保留。唯一串行集成将ad270合入已验证并发布的f106；新完整组合自身full、新production／manifest及同PR10发布尚未完成。原票250ms／设备／物理条件保持开放。


2026-11-02 串行接续：最终ad270正式源checka5a130已raw0并独立接受，唯一integration49ba无冲突进入f106生成3e774（真实f106／ad270双亲、12路径与接受源相同）；原生与OS闭包确认后合法释放writer。当前完整组合自身prepare／staging／fullcheck／diff正在session92580，后继为新production／manifest及同PR10。旧5704production不覆盖031产品变化；真机250ms及原票其余条件仍开放。证据见[当日执行记录](../../039-parallel-delivery/records/2026-11-02-execution-frontier-and-device-diagnostics.md)。


2026-11-02 Chat完整组合3e774核验完成：同一check-83a4e99fa44647c490da4f93444f0096在磁盘恢复后继续至原始0，prepare／staging38／完整scriptscheck／diff全0；统一suite实际782发现／779执行／3既有skip，cleanup_unknown=false。不可变record SHA256 c0fbd6261250f49096965a00370ca95bd2517bb98f236e3b352a868e9c52421c、完整log SHA25690f978836335e8ce2615088e7a587ec66a63ae571e91199f9efa5aace6688f47及四日志逐项匹配，源clean／tree／f3修复谱系复核通过。父证明`/private/tmp/espocket-3e774-combined-parent-verified-20261102.json` SHA256576074ab7cf17414a28715ad31729be69feb2356573a3cc687b696863fd3b69e。随后正常预约新production输入准备；全新构建／manifest和同PR10仍待执行，不关闭250ms、设备或物理条件。


2026-11-02 新production真实失败：精确3e774／batch6bb的fresh-1 build-17560cad5b3a4bab9774f2ff8987acdd在目标GCC编译host_bridge.cpp时raw1，cleanup_unknown=false，没有candidate。同步start_service的ServiceRecord聚合初始化遗漏新增async_start成员，触发-Werror=missing-field-initializers；不是Host绿灯或云CI故障。不可变record SHA256be84b27ef067debf97452c13f860c6ca2ea01e61c6d178feb74a0d073d52ee55，原log SHA256a63800462767195118dcecedfe139d8e27492c8e6a70e6ef3416224106586ecc均已父核验；失败workspace／命令／日志保留。下一窄范围为031补丁显式空初始化与manifest/scheduler镜像hash同步，目标同命令最小red/green、既有canonical/Chat/staging、独立review、正式源full、当前组合和全新production仍须接续。原候选不发布，不更改用户批准API或250ms门槛；Settings源full独立继续。


2026-11-02 编译修复后继：完整组合3e774的production17560真实GCC失败原样保留（无candidate）。窄修复09daa107a716d1f0e3841892c445a5c435e58e45／treeb71c只给同步ServiceRecord显式空初始化async_start，031补丁和两manifest精确hash同步；delivery-b1b00e6c0fc447eaa1e62f8ca0280f15已登记。独立Standards／Spec审查无可操作发现，38staging／0skip及diff raw0，585引用父逐hash复核，报告b68d7099440752816b32ead8232e7d0eada5d5878fa98ef6091f640282c78c11。目标原red1／green0同flags，1130输入身份一致；1128依赖条目包含TU，去TU后1127 headers相同。作者213TU定向绿不代替正式源full、accepted串行进入8d988后最终自身full／全新production／同PR10，以上后继仍待执行。用户批准异步准备方向、旧同步API、安全退出及250ms物理门槛均保留，云CIuser_disabled／false。


2026-11-02 最新远端核实：PR10／11均已由用户合并，develop=f39f907bd91e6c2833800386212921b5ce7c4052；合并SHA、未发布固定后继及生产／设备边界见[合并与后继记录](../../039-parallel-delivery/records/2026-11-02-pr10-pr11-merged-successors.md)。本轮最新指令明确保持UNKNOWN设备占用，现场释放暂停；受限入口实现和独立复验继续，原业务验收不提前关闭。收费云CI保持用户禁用／ci_passed=false。


2026-11-02 当前组合接续：用户批准的Chat先显示准备中、服务在Owner lane异步获取并可取消的ad270源交付及目标编译修复09daa已接受，均已串行进入最终cb33aa3ff422550b857defa31164a182f6dccc06。当前head自身check-0f378805ef7a4a2c845f530391b3c3f5仍在执行prepare／完整scripts/check.py／完整backend／diff，独立Python固定littlefs-python0.19.0以实际覆盖旧环境skip。fresh REST回读develop=f39f907、open PR为空；完整结果／新production与manifest／新PR继续，不将源检查相加当组合通过。现场UNKNOWN占用HOLD，无设备命令；性能／物理及整票条件保持未验。详见[同日审查与集成记录](../../039-parallel-delivery/records/2026-11-02-device-release-r1-review.md)。


2026-11-02 当前组合结果纠正：cb33首次check0f378已终态failed，四命令0/1/0/0；Host306项中真实异步服务fixture复制Boost输入遇ENOSPC，backend359项0skip与diff通过。失败不追认。已完成仅逐文件hash／mode一致的旧ignored依赖缓存容量恢复，新的原四命令完整快照重试exec86561／operation7292c46在途；本轮尚无新production／PR／设备或物理验收通过。原失败、用户停用云CI和现场UNKNOWN释放HOLD均保持，详情见[同日证据](../../039-parallel-delivery/records/2026-11-02-device-release-r1-review.md)。


2026-11-02 恢复复验：cb33完整组合原重试check71ada已实际raw0，prepare／统一Host306／完整backend359／diff全0、无skip，四日志及实际OS闭包已核验并登记明确组合后继。最终remove增量0f0f自身check3804e健康在途，仍欠新production／manifest与新PR；现场UNKNOWN释放暂停、真机／物理及原票未验条件保持。完整证据见[当日接续](../../039-parallel-delivery/records/2026-11-02-device-release-r1-review.md)。


2026-11-02 最新用户已明确放行全部待办，继续原验收及受限设备收尾；此前现场 UNKNOWN 释放 HOLD 不再作为暂停依据，合法条件未齐仍不释放。原始 UNKNOWN 保留。最终 0f0f 组合 Host306通过，但后端359中1项 prepare 拒绝，完整 gate失败，修复／独立复验／新组合及新 production、manifest、PR仍待。授权来源与失败后继见[最新继续执行记录](../../039-parallel-delivery/records/2026-11-02-all-frontiers-resume-authorization.md)。云CI用户停用，ci_passed=false。


2026-11-02 较晚 tracker 已记录用户范围收拢：005等未完成需求wontfix、长期Device Lab票039/11wontfix，设备验证与最终发布仍继续。Storage四文件proof已要求安全收尾不再新增attempt；未执行条件不改通过。039/11原fixture修复领取在固定dd7bf7da完成32＋361／0skip后因原票变更被deliver拒绝，保留原raw1；实际nativecompleted／idle与1507PID无残留后cancelled释放，不伪记delivered。该单文件修复仅解决当前Chat／最终候选必需backend gate，生产guard字节未变，按本票023/04独立重新准入固定交付，保留旧claim／失败／报告；不重新启动已取消Runtime长期需求。原设备UNKNOWN继续保留，合法释放／物理验收仍独立。范围决定见[范围收拢与Cards决定](../../039-parallel-delivery/records/2026-11-02-scope-retirement-and-cards-decision.md)。

2026-11-02 当前接续：a97d 自身完整组合 check-004f571069f64c4fa4e2ed5f597d7c0b 已 raw0，SDK 准备、统一检查、完整后端361及diff全通过，cleanup_unknown=false；Host306通过，不借给后继提交。实际设备预检因旧 argv0 `-B` 被误当执行签名失败后，窄修复 cc7 保留原32方法及全部真实进程／设备 guard，新增5项红绿及否定控制；独立 Standards／Spec 报告 a4a210（259引用）及正式 check-cd4fd1b297ec49f8971039a16320d6a0 的37＋366／0skip＋diff全通过后接受。原 literal argv 不匹配、沙箱快照失败及 review harness 失败保留。唯一串行集成 integration-8fe78c60847240e28dc27061f39443b9 固定 db7a79592a1b29a9573ae5e8051fa490a44eeabf，真实双亲 a97d／cc7、tree与cc7相同，实际进程和原生结束后合法释放 writer；db7a 自身完整组合在原 session37450运行。

本批尚欠当前后继的完整组合、新production／manifest、PR与实际设备受管释放；023 Chat／035 Settings按用户决定共用一次人工真机验收，分别回填原条件。250ms／真实输入显示保持未验。019/01只读审计另外发现已安装filter且GUI拒锁时的Shell停止清理早退，已按保留范围接真实红回归和窄修复；不把这一可执行离线前置称为设备等待。范围、原失败及所有后继证据见[补充执行回执](../../039-parallel-delivery/records/2026-11-02-additional-scope-retirement-and-device-release-receipt.md)。云CI保持用户禁用、ci_passed=false。

2026-11-03 当前已发布增量：[PR12](https://github.com/JiyuShao/ESPocket-Private/pull/12)固定2f0baf8c8d944ece399a42415b895a7bbf50fd1c，当前自身check39c39实际通过；全新production build0e31原始0、cleanup_unknown=false，169产物及manifest由父再次核验。manifest SHA2569c9c448e7dc5238640761c8a5509e4cc2951de8578a29172328005781341bcad、firmware SHAbdb1affd71a6abc6047db2c540002000689d994c37299bda8c8db220c8375e73。真实open／非draft身份已回读并通过既有pr-record关联4项未发布integration，云CI为user_disabled／ci_passed=false，等待用户合并；不更新已合并PR10／11。Product594测试交付的正式SOURCE因4GiB资源保护失败，尚未接受或进入PR12；资源诊断和受限新attempt独立继续。设备单缺失观察报告例外仍待明确决定、当前未释放／未部署；原票物理／250ms／显式重启及全部未验条件保持。详细证据见[本日接续记录](../../039-parallel-delivery/records/2026-11-03-controlled-release-and-shell-cleanup.md)。

2026-11-03 当前后继：PR12已补齐中间集成索引至10项，旧取消范围不重开；Product594新SOURCE17a完整检查仍在Host阶段，不追认旧失败。独立验收审计确认本票Runtime／GUI／Native慢阶段还有已授权内部诊断前沿，父以operation9dcc在固定2f0只读输入和新tmp目录派发小型真实Owner入口诊断；不更改公开契约，不重新等待已批准Chat API决定。250ms各三次实测、顶部下拉及物理条件仍未验，见[前沿与基线记录](../../039-parallel-delivery/records/2026-11-03-acceptance-frontier-and-observed-baseline.md)。

2026-11-03 Runtime诊断收件：真实Core／Runtime／QuickJS的受控400ms入口或on_start令PWR消费推迟约401ms，0ms对照约1.54ms；9次单变量矩阵支持同Owner阻塞，终点只是Host Home回调，不是Watch Face物理到达。1373引用／605artifact及native／OS闭包父核验后释放9dcc。新tmp-only operationb9de继续核对已有QuickJS中断seam与具体政策，不实施产品执行契约变化；慢Native／GUI正确seam及原250ms／物理条件保持未验。见[Runtime诊断与后继](../records/2026-11-03-runtime-owner-interruption-diagnosis.md)。

2026-11-03 可行性接续已收取：29受管命令全部wait，纯JS可中断，finally／on_stop可能跳过，native调用无法硬取消；分阶段200＋200ms实测完整终态414.403ms。父1387引用／89artifact及native／OS核验后释放b9de。形成[共享启动总时限方案](../records/2026-11-03-runtime-startup-deadline-proposal.md)，因改变脚本生命周期行为待用户决定；原型未实现共享D，生产阈值尚无目标设备证据。仅此具体产品政策后继等待，原250ms、真实输入显示和独立离线前沿保持。

2026-11-03 Native／GUI实际入口诊断已收件：Settings同步KV占AppOwner，冷GUI慢文件读取跨GUI guard／strand。收紧到真实GUI flow回执后，600ms注入下PWR三次分别410–467ms与513–560ms，均未达250ms；浅Shell枚举不作GUI完成。53命令实际wait，父37729引用／66PIDstart／53组及native结束核验后释放4bf2；未实施修复。Settings先准备态的就绪语义另待明确决定，GUI私有读／解析与提交拆分以operation87e5继续只读设计收敛。见[诊断、限制与具体后继](../records/2026-11-03-native-gui-owner-diagnosis.md)；物理、原三次响应与全部未验条件保持。

2026-11-03 GUI具体后继已准入：87e5私有设计收件并释放，保持当前产品3-worker／原文件语义与公共接口，不引入可选的全配置性能、原子文件lease或硬字节配额。独立594基线（尚未集成测试依赖）的claim3eea经实际原生新turn、clean与control bind原始0后启动GUI Owner私有读取／解析分离修复；CPU1／768MiB／1GiB，仅有界定向红绿，完整SOURCE／review／组合／production／PR仍待。Native准备态和Runtime共享D政策等待只限制各自后继，原250ms／物理条件保持，详见上述诊断记录。

2026-11-03 GUI 范围交接：3eea 已固定未完成 checkpoint8d36，真实 red 保留，112 受影响 TU 编译后被依赖审计拒绝，未形成 green；diff 检查 raw2 也保持待修。父核验原生 completed／idle、242 PID/start／126 组无残留后 cancelled 释放，仅为新 claim 增加 reference CMake 的 PRIVATE include 范围。从干净594新 worktree 转入全部10文件修改后继续，不能只取最后增量或以checkpoint代替交付。Product594完整SOURCE b04五命令全0并已独立接受，唯一串行writer在途；本票250ms／物理、Native准备态和Runtime共享D待决定条件均未改变。详见[本次收件与后继](../../039-parallel-delivery/records/2026-11-03-product-source-acceptance-and-gui-handoff.md)。

2026-11-03 GUI固定交付已收取：完整12路径56f572d／treee3c4746，delivery50066，作者实际终态与父进程／输入复核后合法释放。最终15场景的Host慢读回归通过，PWR使用实际GUI flow回执，旧失败及前一13场景literal与最终单TU重链证据分别保留。独立Reviewer正对最终字节复验；完整SOURCE／最终组合／新production／PR／物理250ms尚待，不勾原验收。详细结果和后继见同一[收件记录](../../039-parallel-delivery/records/2026-11-03-product-source-acceptance-and-gui-handoff.md)。

2026-11-03 独立最终复验：静态两轴0项具体缺陷、phased literal原始0；GUI literal编译804272KiB触发768MiB保护，原始-9，未到场景矩阵。父核验原生／OS闭包后释放资源；后继为已准备1536MiB RSS／9728MiB磁盘配置的完整SOURCE，保持全局预算与测试覆盖，先等7a9f自身5085终态。详细失败与恢复输入见上述收件记录；原物理和待决定条件保持。

2026-11-03 SOURCE85因单RSS探针1秒期限失败，SDK0／GUI-15、其余未运行、backend cleanupUNKNOWN／EPERM保留；父实际闭包核验后仅释放资源。新probe1.5配置完成真实红绿边界、84／274断言、10+6项控制，父151引用与native／OS核验后已交独立Reviewer复验；尚未启动新SOURCE或接受GUI。原物理250ms、Native准备态及Runtime共享D决定条件保持，见上述收件记录。

2026-11-03 新probe1.5配置独立84／274断言与10+6控制、实际超时／过期负控已通过，父112引用／64身份／9组复核后授予一次新完整SOURCE准入。仍未接受GUI；当前PR12只更新了已接受的27项Product Host测试到7a9f，GUI未进入PR。后继仍为本SOURCE终态、接受、唯一串行、当前组合自身检查、新production及同PR更新。见上述收件记录。

2026-11-03 新SOURCE1da已失败：SDK0／GUI-15，实际末ps2.426秒、singleprobe1.5超时并触发freshness2.0保护，backend cleanupUNKNOWN／EPERM保留。父20146引用／1437身份／4组及全部command终态核验后仅释放资源。GUI只编译部分edge，没有完整矩阵或源通过；当前进入有界秒级监控诊断，未无变化重跑或上调guard。PR12为已接受7a9f Product测试增量，GUI未发布。详细raw/hash/限制与后继见上述接续记录。


2026-11-03 timing v2恢复：固定输入已独立复验并由父授予一次正式SOURCE，check4a93／session33406仍在同一执行；本次新TMP的GUI装配及15场景矩阵通过，完整统一检查、后端与diff尚待，不接受或集成GUI。原1.5／2.0秒门槛、历史失败／UNKNOWN、物理250ms及两项待用户决定保持，详见[同日SOURCE接续](../../039-parallel-delivery/records/2026-11-03-product-source-acceptance-and-gui-handoff.md)。


2026-11-03 两项政策已明确批准：Runtime入口／on_start／Promise／失败JS收尾共用唯一总时限D，用户接受finally／on_stop可能跳过并要求验证真实Owner回收；Settings先准备态、异步读完才开放依赖操作，退出撤销迟到提交。此前对应“待用户决定”已解除，现按资源和依赖排入实现／独立复验，不再询问同一决定。阈值仍须目标设备测量，原250ms、三次场景及物理条件保持。见[批准与执行边界](../records/2026-11-03-startup-policy-user-decisions.md)。


2026-11-03 Runtime共享D的独立P2已在累计a7a4cd92修复：真实RED34项原28通过／新增6失败，GREEN37／37，未减少原28断言。父核对1019证据引用、90进程／组与已完成原生回合后，通过精确恢复领取时原票字节（仅撤回本人追加的日期状态）解除交付provenance冲突；原始失败保留。已登记delivery-48559795b9b741e08690da018fbe5834并合法释放开发领取，后继为独立累计审查与正式SOURCE。GUI95完整检查仍在途；旧设备已受控释放及exact replay通过、PR13发布，不再作为内部等待。Settings准备态、目标设备正阈值、250ms与物理验收保留。详见[完整执行回执](../../039-parallel-delivery/records/2026-11-03-complete-nonhuman-execution-receipt.md)。


2026-11-03 Runtime共享D后继固定f8447a8579bddd00c88454481bba17a53a9f8e09／tree877737a427ef98af0b261ad38c74a0c1ab6debce。a7独立重编37项全部通过、原28 AST保持，但完整Runtime manifest3／31的独立P2阻断已真实RED；窄修复只补31清单，其他10累计文件、其他manifest字段及Core production／candidate完整字节不变。父非作者独立快照freshprepare Runtime31／Core74、patcher10／staging38／diff全部原始0，静态P2关闭，正式SOURCE／当前组合／production／目标正阈值及设备仍待。01902已收取90d323同对象3+3测试源码前置，明确未编译未执行；后继容量另准入。Settings准备态沿既有批准接续有界实现，无新增用户决定。详见[本日完整回执](../../039-parallel-delivery/records/2026-11-03-complete-nonhuman-execution-receipt.md)。

2026-11-04 发布回执：Runtime共享D固定f844的完整cc7累计11路径已独立审查、正式定向patcher10／staging38通过并接受，串行进入PR14当前684eb6e。原37项精确字节证据明确复用，未新跑；完整统一组合／production／目标正时限／三次250ms／设备物理仍开放。云CI持续user_disabled／ci_passed=false，草稿等待其余门槛而非付款额度。详见[本轮交付记录](../../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md)。


2026-11-04 Runtime执行权限具体修复已独立接受：旧fullgate90c原37个PermissionError定位到Build.binary复制0755程序后丢执行位。固定f30两路径改用保留mode的复制并新增真实CMake/native回归；不同身份独立旧红3预算/新绿1项3预算0skip和formal83f5通过，原37测试文件字节不变。已串行进入当前ca054，实际加载和父hash核验完成；当前自身完整check452b正执行原37及完整业务检查，不以tiny绿或旧37回执代替本次完整组合。250ms三次、目标正阈值、production/设备与物理仍未验；已批准总时限/准备态政策不重复询问。详见[当日执行记录](../../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md)。


2026-11-04 当前失败后继：实际ca054完整check452b已终态raw1/cleanup_unknown=false，原37Runtime权限错误已消除，但未校准0预算用例真实在213.911ms timeout；其余36个原用例未报告失败，不能因此将37全体标通过。新case固定proof0最小复现219.991ms/cause1，红灯保存。窄claim729bb已独立worktree领取并实际绑定原执行者，只诊断修复fixture/sharedbuild及有效回归；原37断言、0语义与250ms物理验收不变。新完整组合、production和真机后继仍待原门槛。见039当日记录“V5 terminal result”。


2026-11-04 零预算失败已形成真实后继：Make3.81秒级mtime令0配置沿用200预算对象，窄修复0ab原样采纳为b8ca（完整树一致），登记deliveryc1cf。不同身份完整两路径Standards/Spec无发现，真实基线RED两个预算／固定GREEN三预算、formal11847通过；原37测试源码／断言不变。父逐项hash核验后acceptedreview51e2，唯一串行integration68591至当前49f53／treeae5c，实际当前工具加载已核对。此前父进度追加造成旧claim729bb暂停，已在确认执行结束后cancel保留；新adoption交付先登记、再回填原票，无覆盖旧记录。完整当前统一检查尚待安全磁盘准入，不借tiny或历史37回执判通过；总时限、准备态、250ms／目标正阈值及设备物理门槛保留。Settings20821依赖引用已从归档精确恢复并hash校验，当前业务重编／11场景仍须新跑。详见039当日记录。


2026-11-04 V6组合检查终态：Host360／failure1／error1／skip1，Product与Settings共享staging漏System启动文档；窄修复已正式准入并绑定，未改变原断言／产品契约。固定修复、独立复验、完整新组合、production与物理门槛仍待完成，原验收不勾选。见[本轮终态与后继](../../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md)。


2026-11-04 System资源staging独立接受：固定a58d两文件修复已独立接受；受控原Product5模式／Settings11场景22命令真实raw0，正式窄checkd77通过，串行当前组合为1c7d5a3。下一步该组合全新完整检查，production／设备／物理／同PR15仍待接续，不关闭原验收。见[精确证据与限制](../../019-system-shell-remediation/records/2026-11-04-product-system-resource-staging.md)。

2026-11-07 用户优先级调整：“性能问题不要阻塞开发，最后解决”。本票性能优化／测量进入集中收尾；全部原验收项与失败记录保留未完成，不将Loading终态错误、崩溃、死锁、数据丢失或基本功能错误降为性能问题，也不要求其他功能等待本票整体验收关闭。


### 2026-11-08 — 最小独立真机调度包

调度包 `023-owner-startup` 已生成，状态 `BLOCKED_NOT_DISPATCHED`，票据验收仍待；没有打开串口或设备实际运行。固定复用候选 `0f66580049ed3b3214310742dc0c7a16cbb975bc`，manifest SHA `fb5f1cbedb29a072a0875a1b18068ade8925b271ae23aed1c8d19a1a32e51f48`；仅覆盖该候选的明确切片，不冒充当前完整组合。

共同设备阻塞为 `DEVICE-COMMON-ADMISSION-20261108`：同一 gen12 recovery / UNKNOWN 预约保留，candidate_verified、physical_verified、preflight、restore 未成立；可信当前备份、独立读回、可用回退仍缺。Owner 为 Orchestrator／受派唯一 Device Operator；恢复条件是同一 operation 完成未知占用与健康／当前镜像核对、可信备份／回退及精确候选绑定预检，再串行派发。不等待无关文档、其他票或后置性能；不新预约、不重复构建、不绕过备份。

任务包的设备身份、实际被动枚举端口 `/dev/cu.usbmodem2101`（不是占用清理证明）、步骤、范围、owner、停止及恢复条件见本机执行账本 `.agent-runtime/supervision/device-slice-schedule-20261108.json`；逐候选完整 SHA／目录／flash_files／实存校验见 `/private/tmp/espocket-built-candidate-admission-audit-20261108/report.json`。状态分别记录为票据待验收、包已生成、设备未运行。


### 2026-11-08 — 调度草案 revision 3 与独立审查发现

`023-owner-startup` 仅为 `DRAFT_BLOCKED_NOT_DISPATCHED`：Frozen0f Owner behavior only; currentNativeSettings successor needs its own candidate, no whole023closure。本包除共同设备条件外，明确缺少 Candidate-bound managed runner argv/hash and bounded timeout/resourcebudget not fixed or independently reviewed；Fresh output/cleanup/restore runner and exact rollback inputs not fixed。Owner为Orchestrator收敛本包输入、受派唯一DeviceOperator执行；本包输入固定并独立审查、共同设备条件成立且最新设备停止范围明确解除后才可派发。

上一版“已生成任务包”仅表示草案文件存在，不表示受管执行合同完整。runner argv／SHA／超时仍未固定者保持null与local blocker；冻结profile的实存hash已核对，CLI/support发现不等于对应专用case存在。019普通smoke不冒称reliability fixture，Water internal不冒称面板FPS／页面帧间隔；精确lease字符串identity与被动USB整数观察分开。最新授权保持offline-only／设备停止；没有查询、备份、刷写、新预约或重复构建。原revision1/2及审查失败保留。完整九包、owner、步骤、输出／恢复计划、各缺项和恢复条件见 `.agent-runtime/supervision/device-slice-schedule-20261108.json`；无关文档、其他票及后置性能不得成为独立基本正确性包的前置。
