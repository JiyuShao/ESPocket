# 10 — 降低 Runtime 启动阻塞并准确测量

2026-11-02 当前接续：PR10／11已由用户合并，实际develop=f39f907。七项独立接受交付已在唯一writer中组合成0f0f173076c44e3281c1a4ad8542290b46da9013；前一cb33组合原四命令重试已实际全0，最终0f0f完整Host306项已通过、无skip，后端及最终记录仍待收取。新production／manifest与新PR未交付，不能引用旧候选代替。真实Settings／Runtime更新卸载与remove故障的既有证据保留；只读诊断确认真实JS→实际Storage→Core guard仍需组合proof，可选USB通用路由在当前默认配置关闭，Test Adapter不提供任意FS接口。云CI继续user_disabled／ci_passed=false，设备UNKNOWN释放HOLD及真机／物理／性能条件保持。证据见[当日接续](../../039-parallel-delivery/records/2026-11-02-device-release-r1-review.md)。

**What to build:** 根据用户报告的 Hello Runtime 和 Flappy Bird 慢启动，定位真实启动前校验、Storage 与 GUI/runtime 装载耗时；优化重复工作，保留完整信任校验与原输入期限。

**Blocked by:** None.

**Status:** wontfix

- [x] 在普通镜像上复现启动慢，并独立测量 Native、Hello Runtime 页面／Home。
- [x] 启动总时长包括 package admission，避免 600 ms 局部日志掩盖约 4.3 秒用户等待。
- [x] Storage 单次元数据查询回归：原版重复查询失败，候选保留类型／大小／时间／软链接语义。
- [x] 完整 checks、准确补丁输入与普通固件构建／刷写通过。
- [ ] 相同设备、包与触摸序列比较 Hello Runtime／Flappy 启动耗时，明确改善量和仍存在的阻塞。
- [ ] 完整包信任和 App 导航门槛通过；不缓存未经版本／修改约束的准入、不跳过签名或成员完整性、不提高输入 TTL。
- [ ] 按 ADR-0019 绑定安装事务、内容摘要、规则与信任配置，重启／启动复用有效结果；旧记录首次迁移完整验证。
- [ ] 所有 Storage 修改入口保护代码／资源／验证记录；受控修改在写入前持久失效，普通 data/cache/files 写入有效。
- [ ] 更新、回滚、卸载、信任变更、无效记录、关闭／恢复开发者模式的复用与失效矩阵通过。
- [ ] 启动与 Flappy 正常运行延迟独立测量；缓存不改变 Running Instance 或清理语义。
- [x] 原包两轮稳态 game timer 达到工程门槛 mean ≤36 ms、max ≤66 ms；有界异步 source 保留接受顺序和实例撤销。
- [x] 聚合记录真实 PNG 解码次数／耗时、绘制耗时、完整刷新完成 FPS、timer 唤醒迟到／Owner 排队／回调耗时；不以空刷新或名义 timer 频率冒充 FPS。
- [x] 同一 Flappy 原包对比 cache=0 与有上限 PNG 解码缓存（先试 1 MiB），记录内存上限、PSRAM free/largest、原失败与改善；大图超过预算时仍可无缓存绘制，释放资源时旧条目失效。
- [x] 同机原生小范围／全屏绘制、33 ms 空 timer 与原包 GUI／flush 分段对照，明确软件负载和显示路径约束，移除诊断 overlay 并恢复普通镜像。
- [ ] 解决 PNG 缓存与截图连续内存回归，再对减少解码、GUI 更新／布局、绘制区域与显示提交做单变量 A/B；同一原包复验实际 FPS 与 game timer，不能以诊断完成代替可玩性通过。

## Comments

2026-10-05 用户报告两种 Runtime 都卡，作为全部验收的功能反馈处理。测量与原失败见[性能记录](../records/2026-10-05-runtime-startup-performance.md)。本票只持有性能回归；正式发行与 Store 稳定性继续由 08／06 持有。

2026-10-05 用户进一步明确采用持久验证复用，重启不必全量校验；修改保护与失效是前置，GUI／JS 资源缓存下一阶段。此前不得无修改约束缓存的限制仍成立；当前范围按 [ADR-0019](../../../docs/adr/0019-reuse-protected-package-verification.md) 扩展，不再以每次 start 全量校验作为要求。

2026-10-05 四项探针及两轮无截图的原包 A/B 完成：游玩阶段解码约少 71%、绘制平均约少 50%，timer 仍约 74 ms／13.5 Hz，未解决流畅性。1 MiB 试验候选完整 Apps 回归 PASS，但 Flappy／Launcher 截图分配失败；清缓存重试未通过真机，已撤回该修复和默认启用，恢复已验证零缓存设备镜像。探针和可配置预算保留，默认 0；完整结果见性能记录，其余矩阵和物理门槛保持未完成。

2026-10-05 用户进一步要求区分硬件能力与软件工作负载；执行同机原生小色块／全屏色块、33 ms 空 timer 与 Flappy GUI 锁／传输分段诊断，见[硬件／软件诊断](../records/2026-10-05-runtime-bottleneck-diagnosis.md)。临时 overlay 只进入隔离诊断工程，结束后恢复普通镜像，原包不改。

2026-10-05 诊断完成：原生小范围 48–49 FPS、全屏 15 FPS；原包绘制平均 52.30 ms，其中 flush 提交仅约 1.74 ms，PNG 单次解码约 18.14 ms，GUI 等锁最大 227.21 ms。轻负载空 timer 实际 35.37 ms，原包约 83.02 ms。软件解码／绘制和负载下的调度是主要可见瓶颈，没有要求换硬件的故障证据；当前全屏显示路径也限制性能，尚不能承诺原包稳定 30 FPS。隔离 overlay 已清理并核对，设备恢复普通零缓存 a2df08485；本票保持未完成，可玩性未修复。

2026-10-05 用户授权按顺序执行优化。以已提交源码为基线，从 256 KiB PNG 缓存单变量对照开始，再推进 GUI 更新／布局、锁与调度、显示路径；真实失败、采纳条件与后续结果见[分阶段优化记录](../records/2026-10-05-runtime-optimization.md)。原包、生命周期、输入期限及 App-only 边界继续有效。

2026-10-05 分阶段优化继续：256／512 KiB 缓存、offset-only GUI、同域 strand、双 40→单 80 行、LVGL priority=10 已分别实测；单 80 行和优先级变化没有持续 RUNNING 收益，恢复双 40／priority=6。Shell 无变化 hint、隐藏 Launcher 与隐藏状态刷新跳过可明显降低空闲 App 队列阻塞；长前台压力又暴露 SetViewSrc 异步任务创建时内部 mutex 分配 abort。新增有序 source 背压候选继续完整构建和压力／截图／Apps 验收，生产 cache 仍为 0，Core／GUI 候选未推广，可玩性仍未通过。准确镜像与所有失败见分阶段优化记录。

2026-10-05 原包联合候选 fb7055e85 通过 108 跨模块 tests／全部 Owner checks、准确输入、App 构建、70 秒压力、两轮原输入、五图、完整 Apps 与重启后两次运行。声明预加载修复使预热后 PNG 解码为 0；滚动样本约 25–33 FPS，game timer 约 41–45 ms，尚不能承诺持续 30 FPS。默认选择 512 KiB、双 40 行、LVGL=6，纳入 GUI 预加载／offset-only 与 Core 同域 strand／source 背压；最终 canonical 构建复核继续执行。先前间歇自动息屏失败保留，包失效矩阵、物理路径及正式发行条件不随性能改善关闭。具体数据见分阶段优化记录。

2026-10-05 默认 production 的准确输入复核、完整 App 构建与最终统一检查通过，ELF／BIN 与已验收 fb7055e85 完全相同，设备保持该普通镜像。性能收益已交付；持续稳定 30 FPS、仍未完成的包失效矩阵和物理验收继续保留为本票未完成条件。


2026-10-06：继续 GUI 锁/布局/callback 分段与四线整合。布局约 1 ms，主要可见阻塞仍为 GUI lock 和同步 source；新增不透明 PNG、idle worker/ESP 等待时钟、有界 periodic slot 与异步诊断输出候选。完整运行窗口约 41–44 ms，峰值仍超过 100 ms，目标未通过。120 跨模块 tests/全部 Owner suites、完整 build、资源 staging/生成与文档 checks 通过；最终无临时探针镜像尚因串口访问审批阻塞未完成真机复验。准确失败和当前状态见[延迟记录](../records/2026-10-05-runtime-timer-latency.md)，未通过候选不算已完成交付。


2026-10-06 恢复独占验收后，f5f67952c 两轮稳态 game timer 35.416 ms/50.032 ms，queue 3.288 ms，达到本次 timer 工程门槛；含启动边界的 RUNNING 最高 68.063 ms。70 秒压力与运行截图通过。直接原因是同步 source 背压让 App strand 等待 GUI；以 8 项/32 KiB 的真实 Owner FIFO 恢复上游异步接受契约，同时保留顺序、容量拒绝和旧实例撤销。二值 alpha 原生格式也降低绘制负载；其他单变量失败保留。最终五图均实际查看通过，受控重启及完整 Apps 回归通过、结束点亮 Watch Face；持续 30 FPS、包失效矩阵及物理/正式发布条件保持开放，详见延迟记录。


2026-11-02：独立离线矩阵已在固定 develop 858a476221c37f36b9c359d4456ab6e9b79b0d40 执行既有 6 项与补充真实 Core 三入口组合测试，全部 PASS、0 skip；没有产品失败。原包失效、签名正向、真实队列／资源清理及设备条件仍按逐项证据保留。本轮将已执行的入口夹具正规化为可复用 host 测试，并补 seal/KV 故障分支；不从旧 unchecked 条目推断产品实现缺失，不改信任策略或 TTL。完整矩阵 `/private/tmp/espocket-00510-matrix-858a-20261101T155316Z/adr0019-owner-coverage-matrix.json` SHA-256 `ba529623b27afa10a8fdffac84c89c29f0fe8d9377af75af31d6904e38c8fe21`，代码／测试后继与真实设备验收分开回填。


2026-11-02 接续：真实排队Context隔离与真实Runtime资源token撤销两项有界原生proof已通过并收取，正在独立任务worktree正规化为两份Host回归。固定86b的独立静态review无findings，正式重验最终runner回执仍待收取；没有把作者通过或临时proof改写为整体失效矩阵/真实JS/GUI/Core epoch/正向RSA/设备通过。具体hash、原失败与后继见[本轮执行证据](../../039-parallel-delivery/records/2026-11-02-execution-frontier-and-device-diagnostics.md)。


2026-11-02：首个Core package Owner／Runtime admission test-only增量已经独立审查、串行集成及当前组合全量复验，通过753发现／750执行／3既有skip，交付[PR #10](https://github.com/JiyuShao/ESPocket-Private/pull/10)，固定34c68a4fc60b84ad64eecc65ffa16635979056e7。云CI用户停用，ci_passed=false，用户merge待办；不关闭本票完整验收。队列Context与真实Runtime资源两测试是独立后继，仍在全量复验。详见[当日执行记录](../../039-parallel-delivery/records/2026-11-02-execution-frontier-and-device-diagnostics.md)。


2026-11-02：队列 Context 与 Runtime 资源两测试已独立静态审查、正式源快照全量复验并串行集成。当前完整组合 `6b2cfdbb387c8696a87012c4d09c8547148147fa` 的 `check-ace69dca6e2d4665b1a075baee5901f5` 实际通过（755 发现／752 执行／3 既有 skip，raw exit 0）；日志 hash 已复核。同一 [PR #10](https://github.com/JiyuShao/ESPocket-Private/pull/10) 已快进更新至该 head、回读 open／非 draft 并登记两个 integration，等待用户 merge。云 CI 仍为 user_disabled／ci_passed=false。真实 QuickJS／GUI 生命周期、正向 publisher RSA、原票剩余矩阵与设备／物理验收仍未关闭；后续离线前沿继续推进，见当日执行记录。


2026-11-02 正向 RSA 前置已实测：固定328a源码的完整 Core package／package_validation／package_release_verify 三 TU，实际 pinned mbedTLS 4.0.0／TF-PSA-Crypto 1.0.0 的生产 PSA RSA-PSS 分支，通过官方 packager0.1.7 生成的临时测试签名包准入及六个负例（7/7）。Parent 已复核完整产物引用、宏／链接及源码输入；host独立配置不同于ESP生产sdkconfig，尚不代表安装事务／重启／设备或整票通过。准备将同一语义正规化为声明依赖的版本化Host回归；proof报告与限制见[当日执行记录](../../039-parallel-delivery/records/2026-11-02-execution-frontier-and-device-diagnostics.md)。


2026-11-02：固定84e029465ea63261c96213c87c3f552a0e52888c新增正规化真实PSA RSA-PSS Host回归及锁定依赖制备，作者完整760项／3既有skip通过；独立快照5项／0skip、真实三Core TU七个签名／准入条件全部通过，两轴无actionable findings。正式源快照check-01a16fac仍在执行，串行组合和同PR10更新为后继；不将Host证据升级为生产二进制／安装／物理或本票全部信任矩阵通过。证据见[本轮执行记录](../../039-parallel-delivery/records/2026-11-02-execution-frontier-and-device-diagnostics.md)。

2026-11-02 接续：上述正式源快照已经 raw exit 0 完成并接受。唯一串行集成 `integration-22887eabe4dd4356ba667c803c1c79ae` 固定 `46b0f2d453bf4de7210e214be864cea28df05015`，真实双亲为原 PR10 head 6b2 与源交付 84e029；八份交接 artifact hash 已核验，native 完成及无遗留写入后释放集成 claim。父启动该完整组合自身的固定快照检查，exec 93371；通过后才快进同 PR10，源检查不替代组合通过。真实 QuickJS／GUI、安装和失效完整矩阵及设备／物理条件继续逐项保留。

2026-11-02 20:14 UTC：当前组合 `check-e5fcef4975a84e64b8844426430fda0d` 五命令全部 raw0，完整760发现／757执行／3既有skip；五份日志及不可变记录hash已核验。同一 PR10 已普通快进至46b，受保护正文更新、真实open／非draft回读和三个integration登记均完成，等待用户merge；云CI为user_disabled／ci_passed=false。真实QuickJS／GUI输入前置已通过既有operation-e6b859与原生子Agent接续，只写独立临时快照，无公开API或设备变更；本票其余验收保持开放。


2026-11-02 真实组合红灯：固定46b的完整Core+Runtime+QuickJS+GUI及crypto闭包已编译／链接，实际Core调用hooks、实例／活动epoch、正常和throwing stop清理、token撤销、preload保留或卸载DOM与旧Promise隔离通过；两种preload策略下，实际旧GUI→Core排队事件在stop/restart后仍命中新Running Instance，actions=1而预期0。原始 `/private/tmp/real-owner-incremental-run.log` 保留，正在以一次发送／实际队列gate和新旧epoch固化因果反例，不能将临时前置proof或其他通过条件提升为整组合通过。当前Agent只写test-only范围；父将在固定red提交、原生／OS闭包确认后按同Owner的新窄Core补丁／manifest／回归合同接续，不在旧领取静默扩大产品范围。公开async服务API／250ms／设备物理条件仍保持独立。见[当日执行记录](../../039-parallel-delivery/records/2026-11-02-execution-frontier-and-device-diagnostics.md)。

2026-11-02 接续：red524e已固定并核验22项artifact，因果报告SHA5b72dc025d1e14ef0ea6bab4eba6e722b5dd46f1e73316a60418ee9c43e72e66证明同实例事件正控通过、每策略仅一次发送／队列pending1，旧instance3事件越过stop/restart到新instance4；不是fixture再发。旧test-only领取在实际原生／OS闭包确认后合法释放failed。新claim-a928从已验46b新分支接入原red回归，显式领取窄030 Core维护补丁／manifest和既定测试输入scope；同Owner实际probe／bind后执行实例快照发布／撤销和排队实例核对修复。最终green、独立review、正式源check、串行组合自身检查、production及同PR10后继尚未完成，不关闭整票。

2026-11-02 后继：c29 完整检查曾因 scheduler-candidate manifest 未同步 030 而失败，原失败保留；新领取从已接受 46b 恢复全部未接受增量并修复镜像元数据，固定 `608795037ae2d35573d3b832be5072b0542a8af1`。作者 761 项/3 个既有 skip 全部通过，真实 Core/Runtime/QuickJS/GUI 两 preload 的旧排队事件均拒绝、新实例正控通过；独立新归档 staging 38、canonical 1、related 4 均 raw0/0skip、两轴无 findings。父核验作者 67 产物/13 源文件及独立 41 引用后先登记 `delivery-f8b404f7adba4fa7a34f3dea5fe01aee` 再合法释放；正式源快照检查正在运行，接受、当前组合、新 production 和同 PR10 仍是后继。原包失效矩阵的下一真实离线缺口及 28 项证据对账见[覆盖对账](../records/2026-11-02-protected-package-coverage-map.md)，不将 030 正确性修复等同启动性能、持久化或物理验收。


2026-11-02 当前交付：上述608修复和433 protected recovery→discovery增量已经独立接受并串行整合为5704，当前production fresh-2 build-c0adc8a9真实通过。随后516a真实Core单处分配test-only前置独立接受、串行整合为4cab；其自身完整组合check-73996d已raw0（777发现／774执行／3既有skip）。同一PR10已普通快进4cab、protected正文更新及open／非draft身份回读／登记；已有production证据准确绑定5704，4cab未生成新二进制。Core/Runtime live update、Settings真实handler→DeveloperMode→poll→enforcement、uninstall完整链及物理／250ms条件仍逐项开放，公开async设计等待不阻塞这些独立离线proof。完整证据见[当日执行记录](../../039-parallel-delivery/records/2026-11-02-execution-frontier-and-device-diagnostics.md)。


2026-11-02 live-update环境前置：test-only scaffold固定2959c205fdadbc2ba3fc74646f315e06e084aaa3（基线为已接受4cab，未接受代码不能称为已通过交付）。两次完整native build均0，运行分别停在HostStorage缺GetFileSystems、非ESP package摘要固定拒绝，尚未进入liveupdate，非ESP产品red。真实完整package.cpp per-TU native头边界后选择ESP摘要代码，syntax／macro／preprocess和固定源码CMake配置检查0，算法与产品源码未替换。报告 `/private/tmp/espocket-live-runtime-update-stopped-20261102/report.json` SHA256 `cdbd1a15848d627020a5caa0a4ef7bfb500e9abbb6bcdfbb5815656bfdbe7074`；父复核23项产物和原生完成／实际进程闭包后释放旧claim031a为failed（环境前置未完成）。原attempt与输入均保留；以显式3GiB、同五文件scope的新合同接续全新完整attempt，不手改旧2GiB合同、不借旧archive、不计为安装或物理通过。


2026-11-02 live-update 独立审查：恢复作者固定6dacf11d1a5c48f11c051e59b791bbb60486621e（累计4cab后五文件，2959后两文件）；正式交付delivery-a964已登记并合法释放作者。独立报告 `/private/tmp/espocket-live-update-independent-review-20261102/report.json` SHA256 be09482c307b635096fe30d18d8ff80498e5cc72dacd0b952047422ba6960c22，父核验58项引用、实际干净Git与原生完成／OS闭包后释放review claim-dfe7。Standards／Spec无actionable findings；独立全新归档／prepare／198TU闭包与success／promotion-fault×preload共四控制全0、canonical1test／0skip。旧执行在目录commit前撤销，success版本2.0.0、rollback版本1.0.0且均为新Running Instance，private data保留，新GUI／Promise／timer正控全部通过。现已启动固定源全套check（session53381）；尚未接受／集成该增量。既有PR10已交付56b3八分配test-only组合；production仍准确绑定5704。Settings真实handler→save→poll→enforcement、live uninstall、性能和物理仍开放，不以本Host seam通过整票。


2026-11-02 正式源与交付谱系接续：固定6dacf的check-57b774039331440aad409c22ce6ea131四命令raw0、cleanup_unknown=false（778发现／775执行／3既有skip），父核验不可变记录939a4555与完整日志34ad801f。原a964基线2959不是当前56b3祖先，集成preflight在任何merge前停止；原两文件delivery与不可变失败保留。经新窄handoff合同，从已接受4cab普通FF到原样6dacf，登记累计五文件delivery-4d40dbe4adbe40c2a37f03d1fe0c9fd9。新独立快照check-1483655d980f47c8b99f38f49b91a11a实际核对2705个tracked Git blobs、原full57四日志与累计review58引用，raw0后接受；这只修复累计交付身份，不冒充full重跑。唯一serial claim-f848已真实probe／bind并GO，先累计merge再收敛原a964已包含交付；组合自身full与同PR10仍为后继，production仍只绑定5704，设备／物理／完整Settings和uninstall未验。


2026-11-02 累计串行集成已收：领取后追加进度造成的原票SHA漂移被入口raw1拒绝，未merge；确认native／OS闭包后合法failed释放并按当前原票新claim-2eb5重领，原失败保留且验收不变。累计4d40→integration-040b552137af4361aa10dfaf4cb8c274生成069c9e9da9df5939e1a981bf5f829028137ccb6b，真实双亲56b3／6dacf、仅五测试文件；之后原a964→integration-2afda81a40534b0e9d9fb34a881d25e0为Already up to date。父核验报告6a5fd026／15引用、两个不可变记录／日志及clean／native完成／actualps0后合法释放writer。069c自己的完整组合检查尚未运行；等待019独立正式源后可串行组合，再一次验证最终完整head，不能将源检查相加当组合通过。下一有界离线工作为完整真实Core／Runtime／QuickJS／GUI卸载成功和delete失败控制；Settings关闭DeveloperMode的真实handler／poll链继续独立排队。production仍只绑定5704，设备UNKNOWN不变。


2026-11-02 真实卸载作者交付固定9f0f3c7a77bbefe9517bd844815f7bcd655d40f6／tree d39990d4d1f835ae0f39240ad6d516db3cdfbbff，五个新测试文件；完整198TU、1test／0skip／188.689s，success／一次真实删除故障×两preload共四控制、8命令全raw0。实际Core卸载在删除前停止并撤销旧token／Promise／timer／一次旧GUI队列，删除故障后已停止的安装记录／目录保留、同AppId直接重试成功；不复活旧实例，新安装回调三正控保留。父核验report db1700a8／metadata6b615d4a、33引用和23814个输入文件、scope／clean／原票hash、nativecompleted／idle与actualps0后先登记delivery再合法释放作者。仅作者定向结果，独立审查／正式源full／串行／新组合full／PR仍待接续；Settings实际handler／poll、设备／性能／整票验收不升级。

2026-11-02 真实卸载增量9f0f独立复验完成：审查者native01a19931与作者不同，固定报告5884479e，Standards／Spec零可操作发现；全新198TU与success／一次delete故障直接retry×preload四组控制通过，1test／0skip，95项输入核验通过。父重新核对40唯一hash引用、prepare／directed原始0、干净固定源、实际nativecompleted及OS无子进程后合法释放review claim2698。现已沿既有integration check启动固定源的prepare／directed／完整scripts/check.py／diff正式检查，未冒用作者或独立directed替代源full。Settings真实handler链、全部005、生产构建适用性及设备物理验收仍独立开放。


2026-11-02 接续：完整3047组合自身check3423通过779发现／776执行／3既有skip，已普通FF更新同PR10、受保护正文及真实身份回读登记完成，production仍精确绑定5704。卸载9f0f源full的prepare与directed0，但全suite和最终immutable记录保存均遇ENOSPC，session86008原始1；旧check无完成对象、日志及父失败记录保留，actualps无后代后合法结束遗留operation9568。实际磁盘恢复后新源full为明确后继；不能借独立198TU或3047绿色替代。Settings真实handler→save→poll、完整矩阵／设备／250ms与物理门槛继续开放，详见当日执行记录。


2026-11-02 f106已发布：当前完整组合check27d977f3e87646cd95ba870cdf179309的prepare／统一scriptscheck／diff全部原始0，780发现／777执行／3既有skip，cleanup_unknown=false；record SHA543e0cb5c86ee37c7b14cf72d8474e528441953ca87fc13a91badc7e6d826a32、完整日志SHA39ffb1cb9ac1ed6349233eede06cdc888984d6e4f02a7fcd1cbb0e7e26a2943f已核验。同PR10已普通FF至f106、受保护正文及新鲜open／非draft／base858a身份回读登记；ci_passed=false／user_disabled，用户merge待办。f106相对production5704的19路径全为Host测试，未新建二进制或部署。Chat最终源full checka5a130在途；Settings实际handler／save／poll／Core enforcement独立前沿已准备3047分支，待磁盘余量恢复后领取，不将设备UNKNOWN误作全局代码阻塞。


2026-11-02 Settings固定交付：6f1c480858b75e2b99e56b6dc9f146c90ad80323／treefd638e5fd1ce3576e64f593873a61c879670d081，parent3047，仅6新增测试文件／521行。作者attempt4真实Settings订阅callback与handler、System开发者bridge／poll、完整DeveloperMode两TU、真实Core／Runtime／QuickJS／GUI闭包共200TU、8控制／1test／0skip通过，旧保存失败不改变enabled策略，正常和throwingstop分别Stopped／Error并保留last_error，到期poll重试不复活旧执行。父复核34引用、26104SDK文件、2710旧tracked blobs/modes、clean／nativecompleted／actualps0；先登记delivery-fc6bb再合法释放。两条diff环境缺失的原raw1拒绝保留，父精确补跑后仅规范化元数据，报告cbb14b56和代码未变。独立审查／源full／串行／组合与同PR10为后继。Settings全类／完整System poll、Runtime/USB真实Storage调用方及原票余下矩阵和物理验收仍未覆盖。


2026-11-02 Settings独立审查完成：固定6f1c在新归档中独立200TU／14命令／8控制全部raw0，1test／0skip／203.518s；Standards0／Spec0，147项source／native核验通过。报告SHA256178af1f2809eb9b7124c4102ea7ff6e871c1309f979b6ee180b0f4ff9f8c7592，父逐hash复核76引用、clean及nativecompleted／actualps0后合法释放review。保存失败是在Running状态执行，Paused维度覆盖成功关闭DeveloperMode，不冒称Paused保存失败矩阵。当前已启动正式固定源prepare／定向／完整scriptscheck／diff；未接受或集成此增量，原票完整矩阵与物理门槛保持。


2026-11-02 Chat完整组合3e774核验完成：同一check-83a4e99fa44647c490da4f93444f0096在磁盘恢复后继续至原始0，prepare／staging38／完整scriptscheck／diff全0；统一suite实际782发现／779执行／3既有skip，cleanup_unknown=false。不可变record SHA256 c0fbd6261250f49096965a00370ca95bd2517bb98f236e3b352a868e9c52421c、完整log SHA25690f978836335e8ce2615088e7a587ec66a63ae571e91199f9efa5aace6688f47及四日志逐项匹配，源clean／tree／f3修复谱系复核通过。父证明`/private/tmp/espocket-3e774-combined-parent-verified-20261102.json` SHA256576074ab7cf17414a28715ad31729be69feb2356573a3cc687b696863fd3b69e。随后正常预约新production输入准备；全新构建／manifest和同PR10仍待执行，不关闭250ms、设备或物理条件。


2026-11-02 新production真实失败：精确3e774／batch6bb的fresh-1 build-17560cad5b3a4bab9774f2ff8987acdd在目标GCC编译host_bridge.cpp时raw1，cleanup_unknown=false，没有candidate。同步start_service的ServiceRecord聚合初始化遗漏新增async_start成员，触发-Werror=missing-field-initializers；不是Host绿灯或云CI故障。不可变record SHA256be84b27ef067debf97452c13f860c6ca2ea01e61c6d178feb74a0d073d52ee55，原log SHA256a63800462767195118dcecedfe139d8e27492c8e6a70e6ef3416224106586ecc均已父核验；失败workspace／命令／日志保留。下一窄范围为031补丁显式空初始化与manifest/scheduler镜像hash同步，目标同命令最小red/green、既有canonical/Chat/staging、独立review、正式源full、当前组合和全新production仍须接续。原候选不发布，不更改用户批准API或250ms门槛；Settings源full独立继续。


2026-11-02 Settings正式固定源检查已通过并接受：check-7bb8cab2daea4da8a9ec1f066b956e72的prepare／定向／完整scriptscheck／diff四命令全raw0，780发现／777执行／3既有skip，cleanup_unknown=false。不可变record SHA256a798c4c44e7d6b5b29a50e19fc61a9e5406054685ef52c7d3e2ee925ee3aa8d0及四日志、clean6f1c源均父复核；以真实独立review owner和报告178af1f接受delivery-fc6bb。父证明`/private/tmp/espocket-settings-formal-source-parent-verified-20261102.json`。下一实际步骤为独立trust-owner集成目录中的唯一六路径串行，再自身完整组合检查；Chat目标GCC初始化修复在另一原生worker执行，原失败production保持失败，完整005／Paused保存失败／物理条件不升级。


2026-11-02 最新远端核实：PR10／11均已由用户合并，develop=f39f907bd91e6c2833800386212921b5ce7c4052；合并SHA、未发布固定后继及生产／设备边界见[合并与后继记录](../../039-parallel-delivery/records/2026-11-02-pr10-pr11-merged-successors.md)。本轮最新指令明确保持UNKNOWN设备占用，现场释放暂停；受限入口实现和独立复验继续，原业务验收不提前关闭。收费云CI保持用户禁用／ci_passed=false。


2026-11-02 当前组合接续：Settings6f1c真实handler／保存／poll／Core撤销的独立源交付已接受，并与Chat异步服务ad270及目标编译修复09daa、Cards02930、启动诊断978f和受控释放c611串行组成cb33aa3ff422550b857defa31164a182f6dccc06。当前head自身check-0f378805ef7a4a2c845f530391b3c3f5仍在执行prepare／完整scripts/check.py／完整backend／diff，独立Python固定littlefs-python0.19.0以实际覆盖旧环境skip。fresh REST回读develop=f39f907、open PR为空；完整结果／新production与manifest／新PR继续，不将源检查相加当组合通过。现场UNKNOWN占用HOLD，无设备命令；性能／物理及整票条件保持未验。详见[同日审查与集成记录](../../039-parallel-delivery/records/2026-11-02-device-release-r1-review.md)。


2026-11-02 recovery remove后继已独立接受：固定4b34e7ac35f13a472708177067f145d84afbf5e0仅一个Host测试文件，保留原5正向／4负控，新增5种remove失败、5个独立冷重试及5个skip-recovery负控。Standards／Spec独立报告688288ec无阻断；父核验825引用、真实native完成及实际OS无遗留后释放review，正式check522f67三命令全部0、0skip、cleanup_unknown=false，reviewce85fa接受delivery97a033。完整Core三TU恢复／发现链的删除故障缺口已补；Storage／注册／crypto仍为显式协作者，不扩大为Runtime／USB真实Storage调用链、RSA、物理断电／重启或性能证明。串行集成及其自身组合／production／PR仍为后继。[日期证据](../../039-parallel-delivery/records/2026-11-02-device-release-r1-review.md)。


2026-11-02 恢复复验：cb33完整组合原重试check71ada已实际raw0，prepare／统一Host306／完整backend359／diff全0、无skip，四日志及实际OS闭包已核验并登记明确组合后继。最终remove增量0f0f自身check3804e健康在途，仍欠新production／manifest与新PR；现场UNKNOWN释放暂停、真机／物理及原票未验条件保持。完整证据见[当日接续](../../039-parallel-delivery/records/2026-11-02-device-release-r1-review.md)。


2026-11-02 最新用户已明确放行全部待办，继续原验收及受限设备收尾；此前现场 UNKNOWN 释放 HOLD 不再作为暂停依据，合法条件未齐仍不释放。原始 UNKNOWN 保留。最终 0f0f 组合 Host306通过，但后端359中1项 prepare 拒绝，完整 gate失败，修复／独立复验／新组合及新 production、manifest、PR仍待。授权来源与失败后继见[最新继续执行记录](../../039-parallel-delivery/records/2026-11-02-all-frontiers-resume-authorization.md)。云CI用户停用，ci_passed=false。

### 2026-11-02 用户作废决定

用户明确决定：Application Ecosystem 的未完成范围不再继续；已完成和历史失败证据保留，未完成 tickets 以 wontfix 终止。 未完成验收不再执行；原有历史记录保留，不能据此声称功能已实现或通过。
