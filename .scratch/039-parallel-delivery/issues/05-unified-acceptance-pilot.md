# 05 — 统一验收试运行

**Status:** wontfix
**Blocked by:** None. 用户取消本Effort，未通过项不再进入039派工。

## Scope

用两项边界清晰的业务工作演练 [Spec](../spec.md)。本票只验协作机制，业务验收条件仍由原票持有。

## Implementation Plan

1. 沿 Matt 流程选定两项真实业务工作、原验收条件和本次授权范围。优先选写入范围分离、共享接口稳定的工作；先记录主机与设备的已知基线。
2. 主会话生成任务包并领取，分别在独立 worktree 分派两项原生子任务。记录开发／检查的重叠；以额外排队任务验证预算满、写入冲突和审查占用时的等待。上调／下调预算时验证独立任务准入或安全收敛，并始终遵守当前运行时硬上限，用户能从主会话和概览理解原因。
3. 在演练中受控提出一次范围／设计调整，检查原 Spec／ticket 更新、受影响任务重排和其余独立任务继续；固定交付经复验与组合检查后冻结批次。
4. 完成全新 production 构建后由唯一预约持有者执行真机批次；验证竞争入口拒绝、一次受控中断／恢复、必要自动与人工路径、最终状态和释放。
5. 证据回填原业务票，dated Markdown 事实记录到本 Effort 的 records；记录并行收益、协调等待、设备等待、冲突与返工，据此决定是否扩大并发。

## Acceptance Criteria

- [ ] 演练用户通过 Matt 提需求／设计，经澄清分诊形成就绪任务，再执行与回填；一次受控范围／设计变更回到 Matt 处理，受影响工作重排且冻结批次不被静默改写。
- [x] 两项真实开发／检查存在可追溯的时间重叠，独立领取与交接，共享冲突不会双写。
- [ ] 验证可配置并发、总 Agent 名额和预算调整，额外任务的等待／准入原因可见；完成主 Agent 中断接管演练，旧代次不会重复分派或改写共享状态。
- [ ] 精确组合 host checks、全新完整构建和批次索引完整，统一候选关联原验收条件。
- [ ] 唯一设备预约覆盖预检至恢复，其他命令被拒绝；完成一次受控中断／恢复，保留用户数据和失败。
- [ ] 用户能区分离线／构建／各类设备结果，看到失败与人工待办；最终设备状态和释放明确。
- [ ] 按真实证据回填原业务票，记录等待、吞吐、设备占用和返工的第一份测量基线。

## Resolution

需要选定首轮原业务票、候选输入、设备条件与人工范围。机制离线实施不替代本票真实业务和物理演练；进展见 [实施记录](../records/2026-10-19-agent-execution-rollout.md)。

## 2026-11-01 device gate update

The fixed production candidate was written to the app partition and read back
byte-for-byte, but the final bounded hello probe timed out with no RX after a
hard reset. The managed recovery monitor completed with matching chip identity
and zero writes/erases. Automatic functionality, physical acceptance and final
restore/release therefore remain open. See
[the dated diagnostic record](../records/2026-11-01-device-hello-diagnostic.md).

用户随后明确授权接受当前恢复基线。新的受管整机 backup/verify 均通过，现有 `promote` 接口已在同一 lease 更新恢复证据，UNKNOWN 保留；原先“本轮排除账本状态转换”的限制已被该授权取代。独立复核后的 task-local payload 已完成受管 preflight，bootloader/App 已在同一 Device Operator 内受管写入并逐段校验，其他保护区域未变；hello 仍超时，自动功能未执行。recovery monitor 已通过但 UNKNOWN 保留，物理及最终恢复／合法释放保持未验，详见[当前基线与受管验证记录](../records/2026-11-01-fresh-baseline-managed-validation.md)。

收费云 PR checks 按用户决定禁用，`ci_passed=false`；本机检查、独立 review、完整组合、production、设备／物理与用户最终 merge 仍保持原门槛。

单 handle 新诊断已取得候选 `dfe600f18` 的真实正常启动日志；hello 请求发生于初始化期间而超时，后继等待协议就绪后再单次核查。该结果是启动诊断进展，未提升为功能或物理通过，仍见同一[受管验证记录](../records/2026-11-01-fresh-baseline-managed-validation.md)。

随后等待双就绪标记后真实 hello `dfe600f18` 已通过，但重新连接时确认 preflight 观察到 ROM banner 而失败。已完成受管 recovery，当前需要区分单会话稳定性与重开口边界；全部功能 suite 仍未执行，不将一次 hello 通过提升为产品稳定性通过。


最新后继：显式 reset／双 ready 后受管 preflight 与 deploy 确认已通过，Navigation 与 Runtime-confirm 自动测试通过；Cards 保留配置夹具不匹配 FAIL，Surfaces 保留旧 Settings 入口坐标 FAIL，校准独立审查与其余独立 suite 正在推进。上述均为合成测试，不替代物理结果。全局设置精确保留尚缺值读回，最终 restore_ok／合法释放仍未满足；以同一[当前受管记录](../records/2026-11-01-fresh-baseline-managed-validation.md)的后继段落为准。


2026-11-01 最新：Navigation、Runtime-confirm、Resources 及校准后的 Surfaces（22/22 原断言）已通过合成测试；Cards 配置夹具与 Apps 首次 Launcher 启动的原 FAIL 保留。全局设置读回尚未执行（stock esptool 连接存在 RTC 写副作用，正在审查更窄 ROM 方案），物理与最终恢复／合法释放仍未通过。详见同一[当前受管记录](../records/2026-11-01-fresh-baseline-managed-validation.md)。


2026-11-02 接续：校准 Surfaces 22/22 和 Apps 两个定向 A/B 均已实际完成，但原 Apps/Cards FAIL 不改。完整历史76后的 no-RTC NVS只读诊断失败：16项配置相等，唯一未分类的 pet_v1 包含交互日记录变化，因此 settings_restored=false。正常重启/hello/serial cleanup 成立，预约 recovery与历史UNKNOWN保留；尚无最终Home/全局设置恢复、物理或合法释放证明。[实际失败与最小恢复前沿](../records/2026-11-02-execution-frontier-and-device-diagnostics.md#设置读回实际失败与修复前沿)。


2026-11-02 用户明确决定（accept-pet-progress-retention-20261102-01）：接受保留宠物进度，继续其余恢复验证。对应已读回的精确例外为pet_v1.current_id133→7及id133互动日1→15；16项配置、其余live NVS已读回一致的事实保留。此决定解除原保留／回退选择待办，不把全NVS改报相等、不授权原始NVS／Flash回写、不改原失败或自动释放历史UNKNOWN。后继为唯一Device Operator沿现有operation132028／lease generation1准备并独立审查完整80历史与最终Home／display／input／screenshot清理恢复包，再执行适用受管恢复与合法状态转换；当前settings_restored=false、restore_ok=false和UNKNOWN继续保持。决定及原证据见[同日记录](../records/2026-11-02-execution-frontier-and-device-diagnostics.md)。


2026-11-02 用户明确批准：Cards当前失败按过期测试配置修复，更新fixture／映射并重跑，不改产品契约。用户现在可进行屏幕／触摸／音频／蓝牙／250ms及实际Cards交互人工验收；须先完成新候选、manifest、组合与自动门槛。保留历史UNKNOWN，先不释放预约。具体范围、覆盖保留及候选边界见[决定记录](../records/2026-11-02-cards-fixture-and-physical-readiness-decision.md)。本票因此恢复ready-for-agent，不提前勾选尚未满足的验收。

2026-11-02 Cards源增量已接受：固定02930a83beb3ed01822479b8d5eeda7ef5aa52ce仅3个测试／profile路径，Standards与Spec独立审查均无发现；声明39及追加4项审查测试原始0／0skip，554引用父重哈希一致、9已记录PID无残留。正式check-b821659af7b04e87981cc46fdf1097ea在精确独立快照执行声明39与diff全部0；首次快照权限失败及审查漏依赖失败保留。原36样例和普通16断言分别验证，不改产品默认。完整组合、全新production／manifest、实际自动Cards及物理验收仍未完成；旧FAIL不改。详情见[同日审查记录](../records/2026-11-02-device-release-r1-review.md)。


2026-11-02 当前组合接续：Cards02930配置夹具修复及其独立接受交付已串行进入最终cb33aa3ff422550b857defa31164a182f6dccc06；原36样例及16普通断言均保留。当前组合自身check-0f378805ef7a4a2c845f530391b3c3f5仍在途，固定littlefs-python0.19.0执行完整检查，production／manifest／新PR和真机自动／物理条件仍开放；现场UNKNOWN占用HOLD。详见[本日记录](../records/2026-11-02-device-release-r1-review.md)。


2026-11-02 当前组合结果纠正：cb33首次check0f378已终态failed，四命令0/1/0/0；Host306项中真实异步服务fixture复制Boost输入遇ENOSPC，backend359项0skip与diff通过。失败不追认。已完成仅逐文件hash／mode一致的旧ignored依赖缓存容量恢复，新的原四命令完整快照重试exec86561／operation7292c46在途；本轮尚无新production／PR／设备或物理验收通过。原失败、用户停用云CI和现场UNKNOWN释放HOLD均保持，详情见[同日证据](../records/2026-11-02-device-release-r1-review.md)。


本日正式检查观察窗口的测量基线见[试运行观察记录](../records/2026-11-02-pilot-observed-baseline.md)。该有限窗口不足以确认独立worker并行或吞吐改善，原试运行条件不提前勾选。


2026-11-02 原生身份补证：既有023/04编译修复与019/01启动诊断两个实际开发回合在独立worker／worktree／scope中重叠658秒，固定交付09daa／978f及六份引用已核验。补足先前check窗口缺少的原生身份，仍不宣称净提速、完整接管演练或设备条件通过，详见[本日观察基线补证](../records/2026-11-02-pilot-observed-baseline.md#原生回合窗口补证)。

2026-11-03 当前已发布增量：[PR12](https://github.com/JiyuShao/ESPocket-Private/pull/12)固定2f0baf8c8d944ece399a42415b895a7bbf50fd1c，自身check39c39通过，全新production build0e31原始0／cleanup_unknown=false、169产物与manifest再次核验；真实open／非draft身份已回读并pr-record关联4项待发布integration，云CI user_disabled／ci_passed=false，等待用户合并。Product594仍因正式SOURCE资源失败未接受、不在此head；原UNKNOWN、单missing例外待决定、设备未释放／未部署及原业务物理门槛保持。证据见[本日接续记录](../records/2026-11-03-controlled-release-and-shell-cleanup.md)。

2026-11-03 并行条件单独核验：原SOURCE a5e1138与production0e31的实际命令区间重叠1193.0秒，分别使用594独立snapshot与2f0冻结构建workspace，既有唯一owner／generation2与同一Store，未双写tracked输入。因此只勾选两项真实执行重叠条件；SOURCE最终失败／cleanup_unknown保留，不能以并发条件成立称演练、原生后台唤醒或物理通过。原始时间／结果与限定证据 /private/tmp/espocket-pr12-overlap-first-baseline-20261103.json；其余条件继续逐项核对。

2026-11-03 补充审计：28项验收动作已逐项回链四张原票，PR12六个中间祖先的直接索引遗漏已由父修复。补充窗口17项终态SOURCE为9passed／8failed，当前17a不入完成分母；精确排队、CPU忙时及净加速缺证，不将elapsed当返工工时。范围变更、预算和接管证据仍部分支持，第1、3、7项不完整勾选。当前完整SOURCE、设备和正式release条件分别继续，见[验收前沿与补充基线](../records/2026-11-03-acceptance-frontier-and-observed-baseline.md)。


2026-11-03 用户批准唯一旧报告缺失例外：固定ef1a／seq3384的原7899字节报告保持missing，以固定来源投影保留全部已知执行者约束；其他漂移、缺失或活动仍拒绝。原设备释放批准继续有效，此具体决定不再等待；现转入窄实现、独立审查、完整组合和实际空闲核查／受管释放，尚未解锁、未证明历史闭包或物理通过。见[单项决定](../records/2026-11-03-single-missing-observer-release-user-decision.md)。


2026-11-03 当前恢复收尾已实际完成：原设备lease及operation1320均released，受控释放receipt8b8b7已exact replay且原始0；保留旧UNKNOWN、精确单missing和批准宠物进度，physical_verified=false，不称完整业务或物理验收。固定312afa完整组合检查通过并发布PR13；云CI用户禁用／ci_passed=false，待用户merge。当前GUI95完整SOURCE、Runtime共享D修复和01902同对象前置正在原生执行，Settings准备态与新production／manifest／自动设备及人工条件尚有后继，不以恢复解锁勾选其他演练条件。详见[本日执行回执](../records/2026-11-03-complete-nonhuman-execution-receipt.md)。

2026-11-07 用户决定 [GOAL-GEN11-TWO-READS-USER-APPROVED-20261107](../records/2026-11-07-gen11-two-read-user-decision.md) 已收取并应用：用户选择“采用推荐方式，保持连接读两遍”，接受移除两阶段硬件采集的进程／串口重连边界。沿[同连接双采集与独立核验契约](../../../docs/agents/device-lab.md#同连接双采集与独立核验)，原 gen11 operation5de789 内准备两遍真实32MiB全覆盖、不同文件／独立计数摘要、同一ROM、另一作者受管离线核验和正常启动恢复。报告分别标注 acquisition 与 offline attestation；不伪称verify重连采集，既有数据／候选／回退门槛不变。此刻仅决定已应用，短校准／完整双读／独立核验未完成，原验收框不勾选；历史失败与recovery占用保留。

2026-11-07 授权边界 [GOAL-GEN11-CURRENT-BASELINE-BOUNDARY-20261107](../records/2026-11-07-current-device-baseline-boundary.md) 已应用：用户早已批准“32 MiB baseline 如果找不到就直接以当前设备重新建立基线”，现又明确批准同连接真实双读。旧a5dd整机文件缺失只限制历史LittleFS回溯／旧比较器，不作为当前只读新基线采集的等待用户项。双32MiB采集已获用户授权，仍须独立审查／双短校准、身份、资源与正常恢复技术准入。A/B一致只证明当前新基线一致；历史内容未知、最新可用gen10 NVS及后续写入的数据保留／回退门槛分别记录，原验收框不提前勾选。

## 用户取消（2026-11-07）

用户明确终止039协作体系建设，后续自行重建。本票按取消／退休关闭，不是交付或机制验收成功；原未通过清单不补勾，全部历史结果与失败保留。不再新增039机制开发、演练或修复。业务候选、设备数据安全与恢复由原业务票持有，不等待本票关闭，也不因取消释放未知预约。见[整体取消记录](../records/2026-11-07-user-cancelled-effort.md)。
