# 2026-10-29 — 服务绑定 Owner 的真实方法故障矩阵

## 结论与范围

023/04 的同步服务绑定仍是开放路径。本次在隔离 Host 夹具中编译 16 个完整真实 C++ 方法，9 个场景执行其中相关路径并通过研究断言，证实冷绑、状态等待、引用回收和 HostBridge 登记／释放的实际关系。没有实现产品修复，没有新增公开 API，也没有量测设备冷绑或关闭 250ms 条件。

固定源码基线 `977cd2103f8f12c3ade3e126bd8ea941a17dec11`；独立分支 `feature/02304-service-binding-owner-diagnosis-20261029`。只新增本记录，原票、Spec、主账本和生产源码由协调者持有。

输入与原始执行证据位于 `/private/tmp/service-binding-owner-diagnosis-evidence-20261029/`。`inputs.json` 记录从保留依赖读取的 7 个文件、182736 字节、原始与补丁后 SHA256；原始 hash 匹配前次接受的依赖 inventory，有限副本应用当前维护补丁后逐文件匹配 manifest 的 `patched_files`。没有写入另一作者的依赖，也没有安装 SDK 或整套依赖。

## 实际执行与边界

`build_fixture.py` 从有限副本提取完整方法体，不重写 bind、unbind、start、stop 或资源登记／释放逻辑。`extracted-methods.json` 保存每段来源、起始行和 SHA256。编译命令：

```text
clang++ -std=c++23 -pthread -O0 -g0 /private/tmp/service-binding-owner-diagnosis-evidence-20261029/owner_fixture.cpp -o /private/tmp/service-binding-owner-diagnosis-evidence-20261029/owner_fixture
```

实际编译退出 0。执行命令：

```text
python3 -B /private/tmp/service-binding-owner-diagnosis-evidence-20261029/run_matrix.py
```

实际 9 个独立进程全部退出 0、无跳过；每个场景最终断言所有服务引用为 0、状态为 Stopped，自有线程全部 join。每次 argv、cwd、退出值、原始输出和 SHA256 单独保存。

真实方法包括 ServiceBinding 的 move／assignment／release，ServiceManager 的 bind／unbind，ServiceBase 的 start／start_internal／stop／stop_internal／Impl::stop_internal，HostBridge 的 start_service／stop_service／release_app_resources，以及 Native 参数转换方法；另直接使用真实 ServiceBinding 类定义与析构。夹具的声明只提供这些方法所需成员，没有另写绑定状态机。

明确替身：Boost 锁／条件变量使用标准库原语适配，服务调度器配置与取消为空边界，具体 provider 的 on_start/on_stop 是可阻塞／失败的回调替身，RuntimeFunctionBridge 身份与权限 policy 为替身，heap trace／事件外围简化。条件变量等待计数仅用于确定已进入真实方法的等待点。没有链接完整 ESP-IDF、QuickJS、FreeRTOS、HAL 或 GUI；不能升级为真实多 Owner 整机或 provider 线程安全通过。

## 故障矩阵与已证事实

| 场景 | 实际方法与观测 | 证据限制 |
|---|---|---|
| cold | HostBridge → bind → ServiceBase::start → on_start；回调被 latch 阻塞时 future 不完成，state=Starting、refs=1、尚未登记 handle；完成后才登记。on_start 线程就是 bind 调用线程；最终 on_stop 是 cleanup 调用线程 | 不宣称实际 Device 本来就有长耗时 |
| starting | 两个真实 bind 竞争；第二个进入 transition_cv 等待，只有一次冷启，完成后 refs=2；释放为 2→1→0，最后一次才 stop | 标准库 CV 适配，不是 Boost/FreeRTOS 性能测量 |
| stopping | 最后一个引用释放，真实 unbind 置 Stopping 后执行慢 on_stop；新 bind 等待，旧 stop 完成后才再启动 | 回调耗时由 latch 注入 |
| dependency-failure | 第一依赖成功、第二依赖失败；先前依赖 RAII 回收，失败 ServiceBase 的 stop guard 执行，父服务未启动 | 具体硬件 provider 为替身 |
| parent-failure | 依赖成功后父 start 失败，父预留引用归零，依赖释放；失败 start 的清理路径被实际执行 | 未覆盖抛异常、服务移除或完整 deinit |
| host-cleanup | HostBridge 拒绝另一 App 的 handle；两个 App 共享绑定时 release_app_resources 只释放所属引用，仍有引用则不停止 | policy 判定本身没有在此重新验证 |
| access-denial | 真实 HostBridge 在调用 manager.bind 前检查准入；拒绝时没有 start、引用或登记 | 拒绝值由 policy 替身注入，不宣称权限全矩阵通过 |
| unsafe-offload-late | 有意把现有 start_service 与 release_app_resources 并发：清理时绑定仍在 start，resume 后真实 HostBridge 仍会插入旧 App 的 handle。观测后再次清理，最终 refs=0 | 这是“直接后台化会怎样”的故障实验，不宣称当前串行 teardown 已存在此产品 race |
| discard-staged-binding | 在测试驱动中只持有真实 manager.bind 返回的局部 ServiceBinding；撤销后不登记，离开作用域即执行真实 RAII/unbind，refs=0。start 与 stop 均在该 worker | 仅证明真实 RAII 能回收；测试驱动的撤销 flag 不是实现好的生产请求／提交协议 |

`unsafe-offload-late` 的 PASS 仅表示成功观察并清理预期的不安全方案，绝非产品修复通过。此前真实 Chat on_start 注入 Device500ms 的红灯仍有效；那是同步调用检测，不是设备耗时测量。

## 线程契约不能从注释推断

锁定 ServiceBase 头文件对 on_start/on_stop 注释称“若 scheduler 可用，由 scheduler worker 调用”；但实际 `ServiceBase::start` 只持 state_mutex 后调用 start_internal，后者配置任务组后直接调用 on_start，没有 dispatch。实际 stop 同样直接调用 on_stop，再停止 scheduler 或取消任务组。夹具实际执行这些方法并比较线程 ID，结果是调用线程。

来源：`inputs/espressif__brookesia_service_manager/include/brookesia/service_manager/service/base.hpp` 的生命周期注释，以及同组件 `src/service/base.cpp` 的真实方法；原始／最终 SHA 和提取行号随证据保存。这是源码行为与注释的不一致，不在本研究中擅改公共契约。

因此，“放到某个后台线程”会实际改变 provider hook 的执行线程。局部 ServiceBinding 被丢弃时又会同步执行 on_stop；虽然 manager／HostBridge 锁在调用 hook 时已释放，cleanup 所在线程仍会被 hook 占用。当前证据不能证明任意 worker 对真实 Device、AgentManager、AudioPlayback 及其依赖安全，也不能证明 stop/drain 有界。不能以 RAII 回收成功代替线程亲和性、重入、资源停止及预算证明。

## 私有方案的可行边界

已有公开 `start_service(name)` 同步返回有效数值 handle，服务冷启成功后才登记；on_start 同步 bool，manifest services 只是可用性／版本准入。若某个实际 hook 阻塞超过预算，同时要求同一调用线程同步等待其有效 handle，则仅增加私有 pending 标记不能让这次调用无阻塞。必须实际减少该工作、改变执行调度，或引入异步获取契约；不能通过改名或延后到 timer 消除阻塞。

可以直接继续、且不需要先增加公开 API 的内部工作：

1. 把真实 Owner 故障矩阵变成原 023/04 的持久回归，补齐抛异常、依赖循环／服务移除、deinit 与停止中竞争的实际回收行为；同时保留现有慢 Chat 入口红灯。本次研究夹具可供独立复验，无需重装依赖。
2. 记录被 Chat 实际请求的具体 provider 及依赖 hook 的线程／回调／同步等待要求，先找可在真实 Service Owner 内有界化的耗时。只修真实慢 hook 能保持当前公开同步语义；本次没有证明某一个设备 hook 已是瓶颈。
3. 若后续需要异步 prepare，先实现并验证私有的“请求身份—暂存 ServiceBinding—新鲜性核验—原 HostBridge 提交”边界和 Owner 清理路径。结果未提交时由局部真实 binding 持有引用；撤销后不插 handle；丢弃必须交到经核验可执行 on_stop 的 Owner。不能把 binding 当成无副作用的值，也不能在锁内析构它。

第三项是可评估的私有基础，不是已证明可以无公开改变地治好 Chat 绑定：同步调用期间仍需要就绪来源。Core 现有 pending start可以承载等待／取消，但它不知道运行时 JS 将动态请求哪些服务；把 manifest 列表全部自动预启会改变声明语义及副作用时刻，明确排除。System 全局预热／长期持有引用也会改变资源和服务 lifetime，不能作为本票常规实现。

把整个 Runtime callback 调度到独立执行 Owner，理论上可保留 JS 同步语义，但仍需证明 Runtime context串行访问、Core 重入、锁顺序、停止与旧实例提交安全；本夹具未执行真实 Runtime callback 调度，不将其报告为可立即落地的修复。

## 如需公开异步绑定，必须决定的具体契约

备选草案，仅供决定，不是实现或既定 API：在保留旧 start_service 的前提下提供异步获取，成功仍产生由当前实例持有的 handle。需要明确：

- 名称和返回：例如 `start_service_async(name, timeout_ms)` 返回 Promise<handle>；reject 的错误分类沿用准入／不可用／启动失败，并新增超时／实例撤销的明确区分。不得把0、已启动服务对象或请求ID混作成功handle。
- 生命周期：发起时捕获真实 Running Instance／启动尝试身份；后台完成只暂存binding；Owner提交时再次核验同一身份和准入资格。停止／重启先撤销请求，晚到成功直接释放，不能插入新实例，也不能因旧完成清除新请求。
- 取消／超时：默认只能撤销结果及引用资格，不能强杀任意 provider::on_start；晚到副作用仍需完成后回收。若要求取消硬期限或强制中止，是额外 provider 契约与验收决定，不能承诺虚假的可抢占性。
- 并发／引用：重复调用是各自绑定还是 single-flight 后分配独立引用，需要固定；跨 App 共用真实ServiceManager state/ref_count，不能另建服务缓存或第二个生命周期 Owner。
- 执行与清理：bind、on_start、最终unbound on_stop各在哪个可接受Owner执行，Runtime Promise只能在既有 completion pump内完成；Core stop/deinit如何等待或保留尚未结束的清理。不能让 Promise取消隐藏资源占用。
- App语义：保持 on_start成功表示UI实例启动、远端Agent就绪另算；新增异步服务准备时，哪些 UI 控件不可用、失败呈现及重试由谁持有。如果要改为“服务全就绪才算启动成功”，必须单独决定，不能暗中改变现行bool含义。

相对替代方案，这条路径让动态服务获取显式让出线程，但增加公开SDK与应用适配／错误处理责任。只有内部有界化或私有调度无法满足原语义时才选择；本研究不替用户作该决定。

## 后继与未验项

推荐协调者先接受本记录并独立重放9场景，随后按原票分派单一“真实 provider 线程约束与耗时定位”前置，或范围清楚的私有暂存／撤销／提交回归工作。公开 API 新增、manifest自动启动、服务全局持有与启动成功含义变化须经过具体设计决定；授权内的内部回归／调研不因此全部阻塞。

尚未验证：真实 provider hook、Boost与FreeRTOS调度、Runtime上下文、真实Core取消／deinit串联、异常和动态服务移除，以及实际冷／热绑定耗时。没有产品构建、设备访问、物理 PWR／顶部下拉证据；原250ms、每场景三次与视觉／电源条件不变。只读基线与当前原票有历史文本差异时，仍以主checkout当前原票为权威；本记录不改写任何验收。

所有测试子进程结束，所有显式线程 join；无后台子进程。只使用普通受管 heartbeat 续报本领取，没有自行释放 claim 或更改调度／设备状态。资源、精确检查、失败与限制见独立交付 metadata；父协调者接收并复核后释放。

## 检查与来源

`python3 scripts/docs/check.py --markdown` 实际退出1：独立worktree没有整套managed_components，历史文档依赖链接缺失；本记录尚待协调者从原票／Spec建立入链，discoverability亦报未被引用。这不是完整文档通过；本次单记录的局部链接检查、diff空白检查单独报告。协调者整合索引并在完整检查环境复验，不能把父检查或历史绿灯算成本记录自检通过。

源码与范围依据：[原023/04](../issues/04-phased-app-start.md)、[前次路径审计](2026-10-08-startup-storage.md)、[当批共享重构范围](2026-10-08-core-start-sharing.md)、[Core维护manifest](../../../firmware/patches/espressif__brookesia_system_core/0.8.4/manifest.json)、[ServiceManager维护manifest](https://github.com/JiyuShao/ESPocket-Private/blob/858a476221c37f36b9c359d4456ab6e9b79b0d40/firmware/patches/espressif__brookesia_service_manager/0.8.2/manifest.json)、[分层证据ADR](../../../docs/adr/0025-layered-testing-and-evidence.md)。临时证据的16段提取hash绑定到这些manifest认可的最终源码，不把测试声明替身视为上游实现。


## 协调者文档门禁后继

原fadb研究与失败检查完整保留。协调者在独立后继中补原票真实入链，并恢复当前主票10-19已迁入的三条验收和原说明，未降低现行验收或改变生产代码；文档链接需要的51个实际依赖目标（约1.4MB）按已接受完整inventory逐文件校验原始字节／SHA256后物化。目标输入与当前源码仅差已独立接受的touch Host测试，依赖准备脚本与其余固件输入保持相同；没有制造空目标、跳过检查或宣称完整SDK准备。原始79处缺链接报告对应去重后的51个目标。

未改动的全仓Markdown检查现通过610文件；首次helper把整个firmware树差异当成依赖漂移而拒绝，已保留该失败，后继只允许精确93e已审Host测试差异并继续严格拒绝其他漂移。研究夹具在新证据目录从已核有限源副本重建与重放，原作者目录和原始失败不覆盖。独立审查、固定交付与组合自身门禁仍由后续记录持有；这不是产品修复或物理验收通过。

独立审查后纠正：旧快照原票未带当前主票的三项10-19验收，后继恢复这些既定条件；“16方法”仅表示编译了完整生产方法，9场景执行相关路径，不声称make_success、成功stop_service或move assignment均已执行。原独立7cbb复验的9场景、3故障变体和51输入核验保留，不将措辞修订冒称新增运行覆盖。
