# 上游源码补丁

本目录保存已经接受的上游源码修改。自有兼容头文件与编译适配放在[compat](../compat/README.md)；managed_components 是依赖解析产物，不手工修改。

GUI Interface 0.8.2 的[预加载资源归属补丁](espressif__brookesia_gui_interface/0.8.2/001-preserve-declared-image-preloads.patch)已纳入默认 `production`，`gui-candidate`／`scheduler-candidate` 保留为兼容入口。动画切帧保留文档声明的 `preload: true` 资源，普通自动加载资源仍按引用释放，文档卸载仍释放全部资源。真实资源更新／释放方法的主机回归验证 200 次切帧无重复加载、非声明资源释放和失败回滚；构建及真机联合门槛见 [005/10](../../.scratch/005-m5-application-ecosystem/issues/10-reduce-runtime-startup-blocking.md)，原包联合回归与默认构建采纳结果见该工作票。

## 当前清单

MCP Utils 0.8.0 的[工具 Context 捕获补丁](espressif__brookesia_mcp_utils/0.8.0/001-capture-custom-tool-invocation-context.patch)让已复制的 handler 持有当次不可变 Custom Tool，不再通过 `this+name` 查找重注册后的新 Context。真实工具 lambda 的 ASan/UBSan 回归在原实现 RED、候选 GREEN；Provider 仍自行退休 registration lease，SDK 补丁不构成调用授权或网络重传去重。系统工具及真实云端门槛见 [009/08](../../.scratch/009-ai-native-foundation/issues/08-connect-a-voice-provider.md)。

Display 0.8.2 的[提交前取消检查补丁](espressif__brookesia_service_display/0.8.2/004-guard-backlight-request-before-hal-write.patch)在已有输出 draw mutex 与 Display 状态 mutex 内检查可信 request revision，再修改实际背光。普通 PWR 仍走同一 Owner 锁；新 PWR 先退休旧请求，已 claim 的旧写则在后续 PWR 写前完成。生产方法 RED/GREEN 回归覆盖等候输出 IO 时旧请求退休，另保留帧/背光 IO 串行化测试；不宣传 Storage 事件发布顺序已整体重构。联合真机门槛见 [009/09](../../.scratch/009-ai-native-foundation/issues/09-connect-accepted-system-capabilities.md)。

ESP Boost 0.6.0 的[可监听唤醒描述符补丁](espressif__esp-boost/0.6.0/002-use-selectable-esp-eventfd.patch)用 ESP-IDF 原生 eventfd 替换无法进入 Asio fd_set 的虚拟 pipe。沿用有界 worker 等待，不改成无限等待；注册结果仅尝试一次，避免锁定版 IDF 注册失败保留内存后被反复重试。描述符耗尽即使 errno 未设置也返回有效错误，不回退无效 pipe；实际 ESP 选择头、生产实现与 host select 回归覆盖并发首次构建、唤醒、清空、关闭及失败。IDF 首次注册的分配失败路径仍属上游限制，设备网络、Timer 和 stop 验收由 [028/12](../../.scratch/028-badge-native-app-migration/issues/12-super-mario-nes.md)持有。

Audio 0.8.2 的[Decoder 控制依赖补丁](espressif__brookesia_service_audio/0.8.2/002-bind-playback-controls-for-decoder.patch)让 Decoder 输出活动期通过 ServiceManager 现有依赖绑定持有 AudioPlayback 控制 Owner。持久静音和音量在首次获取 Decoder HAL 前恢复；不复制设置、不永久持有音频接口。该修复与 HAL 013 的 codec open 强制恢复 PA 目标互补。真实 Decoder 构造及 Manager bind／unbind／ServiceBinding 的主机回归覆盖依赖失败、重试、引用共持有和关闭顺序；静音图标不等于物理输出验收，真机首帧与反复打开门槛由同一工作票持有。

Audio 0.8.2 的[共享输出预约补丁](espressif__brookesia_service_audio/0.8.2/003-reserve-shared-output-at-owner.patch)在真实 AudioPlayback Owner 内统一 URL Playback 与 Decoder 的原子准入。锁定 HAL 的默认 Playback 与 Decoder 实例 0／输出 0 共用 `AudioProcessorCore`；URL 延迟、排队、暂停及中断等待均保留预约，Decoder 的准确 source 释放、注销、启动失败和 Service 停止解除对应预约，迟到释放不撤销新 source。仅映射这条已核实的默认物理路由；非默认实例／输出保留独立预约，任意自定义 HAL 物理映射不在本补丁保证范围内。HAL 或调度失败按真实剩余播放状态释放或保留；不会把仍在播放的失败 Stop 当成空闲。

Service Manager 0.8.2 的[原生准入参数补丁](espressif__brookesia_service_manager/0.8.2/001-native-nonpreemptive-playback-policy.patch)为类型化 `AudioPlaybackOperationConfig` 增加 `only_if_idle`，默认 `false` 保留显式 Decoder source 切换；不扩展普通 App JSON SDK。Agent Manager 的[非抢占输出补丁](espressif__brookesia_agent_manager/0.8.2/003-request-idle-output-for-agent.patch)将会话输出请求设为 `true`，首次空闲启动无需等待旧 Idle 事件，忙碌失败由真实 Owner 回滚新 source 及绑定。生产 Registry／Provider／Decoder 与 URL Playback 方法的 host 回归覆盖竞争、回滚和关闭；物理静音及设备联合验收由 [036/02](../../.scratch/036-assistant-system-capabilities/issues/02-design-invocation-contract.md)与 [028/12](../../.scratch/028-badge-native-app-migration/issues/12-super-mario-nes.md)持有。

Agent Manager 0.8.2 的[会话阶段录音初始化补丁](espressif__brookesia_agent_manager/0.8.2/001-defer-capture-until-conversation.patch)将 capture DataFlow 的获取从服务启动移到会话启动。账号激活可以在 playback-only 产品上运行；实际会话仍要求真实录音接口，不伪造输入或吞掉缺少接口的错误。默认 production 精确选择该补丁；验收由 [005/13](../../.scratch/005-m5-application-ecosystem/issues/13-xiaozhi-and-launcher-performance.md)持有。

同一 Owner 的[音频队列所有权补丁](espressif__brookesia_agent_manager/0.8.2/002-own-queued-agent-audio-packets.patch)通过官方 DataFlow `write_copy` 将 Opus 包交给现有有界 Decoder 队列。旧同步借用路径把 200 ms 消费延迟误判为流故障并重置 Decoder；复制后调用者可安全归还输入，实际消费仍由 Audio Owner 管理。保留原队列容量和 20 ms 入队超时，满队列、关闭和写入失败继续报告，不增加另一套音频队列。真实 ingress 方法回归覆盖延迟消费、输入复用、Home 清理、准入失败及半双工条件；完整播放与退出门槛由 [005/15](../../.scratch/005-m5-application-ecosystem/issues/15-enable-xiaozhi-voice-conversation.md)持有。

2026-10-07 的正式产品语音装配由 [005/15](../../.scratch/005-m5-application-ecosystem/issues/15-enable-xiaozhi-voice-conversation.md)持有：独立构建启用官方 Recorder／AFE，准确选择 ES7210 MIC1/MIC2 的双通道配置，既有 playback-only 与会话阶段 capture 补丁仍保留。该装配使用官方 Opus／Agent DataFlow，不另建录音或云协议实现。

XiaoZhi 0.1.2 的[动态音频任务释放补丁](espressif__esp_xiaozhi/0.1.2/001-release-dynamic-audio-task-stacks.patch)修复官方动态／PSRAM 任务创建后仍调用普通 `vTaskDelete` 的不匹配。正常退出和无效参数退出统一匹配 `vTaskDeleteWithCaps`；静态模式仍使用原 API。真实退出函数的 host 回归覆盖 32 次释放、空参数和静态模式；同一 [005/15](../../.scratch/005-m5-application-ecosystem/issues/15-enable-xiaozhi-voice-conversation.md)持有真机会话及反复 Home 门槛。

Lib Utils 0.8.2 的[定时器生命周期补丁](espressif__brookesia_lib_utils/0.8.2/003-serialize-timer-scheduling-and-cancellation.patch)修复周期回调决定再次排队后，取消／移除任务并释放 timer 导致的 LoadProhibited。每个任务拥有短时 timer 锁，统一保护排队、取消、暂停／恢复、restart 和 shutdown；回调运行时不持该锁。timer／promise 完成初始化后才发布 task handle，已取消或关闭中的任务不重新排队。执行真实 delayed／periodic／cancel／remove 方法的并发回归，在 expiry 与 async_wait 之间强制取消，原版失败、修复通过；普通镜像联合 App／语音退出由 [005/15](../../.scratch/005-m5-application-ecosystem/issues/15-enable-xiaozhi-voice-conversation.md)持有。

ESP-SR 2.4.4 的[模型头校验补丁](espressif__esp-sr/2.4.4/001-reject-empty-or-invalid-model-header.patch)在读取模型数量后、分配与 mmap 前拒绝空、读取失败或超出分区头预算的模型；失败不增加初始化引用计数。真实 mmap／init 方法的 host 回归覆盖零模型、擦除、短分区、读取失败、超预算、缺失分区、设备残留旧镜像头以及有效模型复用。不会写模型分区；未请求 WakeNet／命令检测的官方 AFE 可以继续无本地模型运行。故障回溯与真机门槛由同一 [005/15](../../.scratch/005-m5-application-ecosystem/issues/15-enable-xiaozhi-voice-conversation.md)持有。

HAL 0.8.4 的[活跃播放关闭回调补丁](espressif__brookesia_hal_adaptor/0.8.4/003-separate-playback-callback-from-close-lock.patch)把 playback callback 存储与 acquire／release 生命周期锁分开。关闭仍串行等待真实音频 worker；最终 STOPPED 回调可完成，不等待关闭线程持有的生命周期锁。真实 close／release／event 方法的并发主机回归和小智播报中 Home 真机回归由同一 [005/13](../../.scratch/005-m5-application-ecosystem/issues/13-xiaozhi-and-launcher-performance.md)持有。

已接受 [Runtime JS 0.8.3 异步栈配置补丁](espressif__brookesia_runtime_js/0.8.3/001-configure-async-stack.patch)，由 [ADR-0015](../../docs/adr/0015-runtime-async-stack-patch-exception.md)限定授权。manifest 锁定完整原始源码与补丁 hash，上游问题尚未提交。构建与设备验收状态以 [008/04](../../.scratch/008-m8-app-contract/issues/04-resolve-runtime-async-stack-overflow.md)为准。

Core 0.8.4 的 failed-stop、键盘 Owner 与 queued event 补丁依据 [ADR-0016](../../docs/adr/0016-maintained-upstream-fixes.md)维护；源码回归、完整构建与尚待设备门槛见 [005/07](../../.scratch/005-m5-application-ecosystem/issues/07-isolate-runtime-keyboard-results.md)。

Lib utils 0.8.2 的 [worker dispatch 公平性补丁](espressif__brookesia_lib_utils/0.8.2/001-bound-worker-dispatch.patch)限制连续 ready queue 的单轮调度并给 Idle 留运行窗口；源码与补丁 hash 由 manifest 固定。真实 worker block 的主机回归已通过，Store 安装无 watchdog 的设备门槛仍由 [005/06](../../.scratch/005-m5-application-ecosystem/issues/06-adopt-online-store-stability-fix.md)持有，证据见[生命周期记录](../../.scratch/005-m5-application-ecosystem/records/2026-10-04-launcher-and-lifecycle-acceptance.md)。

HAL 0.8.4 的 HTTP cooperative cancel 与 playback-only 差异当前属于候选，尚不在默认产品构建清单；状态分别见 [005/06](../../.scratch/005-m5-application-ecosystem/issues/06-adopt-online-store-stability-fix.md)与 [004/04](../../.scratch/004-m4-device-capabilities/issues/04-adopt-playback-only-audio.md)。

Core 的 embedded-theme GUI task seam 与 Settings 0.8.3 的当前圆屏内容布局候选见 [004/05](../../.scratch/004-m4-device-capabilities/issues/05-fix-settings-controls-rendering.md)。Settings 布局仅加入 audio-candidate，未采纳为默认生产补丁。

## 组织约定

HAL 0.8.4 的 [PSRAM 显示暂存补丁](espressif__brookesia_hal_adaptor/0.8.4/010-stage-external-display-dma.patch)修复 Generic panel 直接从外部内存执行 DMA 时的 TX underflow。真实 Panel Owner 延迟分配一个内部 DMA 缓冲，当前 466px RGB565 配置为 8 KiB，按完整行传输；内部 LVGL 缓冲直接走原路径。只有末条带交付整帧完成，先前 GUI 完成保持有效；整帧共用 deadline，超时后保留尚由 DMA 使用的暂存，迟到完成不冒充整帧成功。完成整帧、提交失败或无在途 DMA 的 deadline 退出会立即释放缓冲；真实 DMA 超时仍保留缓冲直到后续安全回收或 panel 销毁、底层 IO 结束。真实提交／同步／ISR 方法的 host 回归覆盖像素、分配失败、旧完成、超时保留、失败后重试及安全回收；真机结论由 [028/12](../../.scratch/028-badge-native-app-migration/issues/12-super-mario-nes.md)持有。

```text
patches/
└── <registry-component>/
    └── <upstream-version>/
        ├── manifest.json
        ├── 001-<change>.patch
        └── 002-<change>.patch
```

例如 registry component 可使用 `espressif__brookesia_runtime_js`。采用上述布局。[独立副本准备工具](../../scripts/firmware/prepare_patched_component.py)已实现完整源码与补丁 hash 校验、准确应用及失败清理；独立构建入口为 [build_patched_firmware.py](../../scripts/firmware/build_patched_firmware.py)，使用工程副本及 Component Manager override_path，原始缓存和 lock 不参与写入。工具验证见[008 记录](../../.scratch/008-m8-app-contract/records/2026-10-03-patch-preparation-tool.md)。

manifest 记录原始组件版本、源码 commit/hash、按顺序排列的补丁文件及其 hash、上游问题/修复链接、负责验证的工作票和删除条件。未提交的问题应链接本地草稿并明确该状态。

正式应用工具应先验证上游身份，再复制到构建目录、准确应用补丁，并让构建使用该副本。版本/hash 不匹配或补丁不能准确应用时停止，不做模糊匹配；副本和中间产物不提交 Git。工具实现与 Component Manager override 的验证由实际接入工作票负责，不把这里的目标流程写成已实现。

依赖升级时一起审查版本锁、补丁适用性及对应测试/构建/真机证据；上游提供等价修复后移除本地补丁。源码差异持续扩大时，单独决定是否维护 fork，不在补丁目录内复制整套组件源码。

Display 0.8.2 的同一输出背光与刷屏 IO 串行化补丁属于 `display-candidate`，实际 API 并发回归、完整构建和 100 次纯滑块自动设备压力验证已通过，剩余实体触摸观察由 [004/08](../../.scratch/004-m4-device-capabilities/issues/08-fix-settings-brightness-freeze.md)持有；不得因主机通过宣布设备修复。

## 默认组合合入

2026-10-03 用户授权将已验收候选纳入默认产品构建。默认 `production` 组合包含 Runtime/Core、HAL HTTP 与 playback-only、Settings 圆屏布局、Display IO 串行化，以及 Board Manager I2S teardown 修复。`baseline` 保留此前 Runtime/Core 组合，其他显式 candidate 为诊断子集。Audio 补充依赖仍准确绑定相邻清单中的版本/hash，原 registry lock 不改写；生产构建同样校验 Recorder/AFE 关闭与 DAC 输出格式。此次完整构建、设备与视觉结果见 [收尾记录](../../.scratch/004-m4-device-capabilities/records/2026-10-03-production-followup.md)，未通过的门槛不能因默认值已切换而关闭。

### Store Service completion 的 App Owner 边界

Store 0.8.2 的 `004-owner-service-completions.patch` 将 Storage/Device/HTTP 异步返回与 HTTP events 的 App 状态处理移到 App timer。每个 Running Instance 持有独立 mailbox，退出先关闭并丢弃结果；重进创建新 mailbox，旧 Service callback 不能访问已停止会话。真实 cached-index 回调主机回归验证旧版 worker 访问失败、候选 Owner 交接、停止丢弃与重进隔离。移除条件为锁定上游提供等价 Owner delivery 并通过相同主机与快速 Store 退出设备回归。故障与设备判定见[应用生态验收记录](../../.scratch/005-m5-application-ecosystem/records/2026-10-04-launcher-and-lifecycle-acceptance.md)。

Store `005-avoid-local-scan-during-remote-refresh.patch` 保留 startup/Local 的扫描，远程 index Refresh 不启动重复本地扫描；真实 deferred-refresh 方法回归覆盖三个 tab。Core `006-bound-recursive-package-removal.patch` 仅将递归目录删除的等待期限设为 30 秒，stat/read 保留 5 秒，并继续核对删除后目录不存在。主机真实 filesystem helper 覆盖慢后端、超出上限、目录仍存在与空路径拒绝；设备完整删除仍需独立门槛，不把延长期限等同成功。上游提供等价边界并通过相同回归后移除。

Storage 0.8.3 的 [单次元数据读取补丁](espressif__brookesia_service_storage/0.8.3/001-read-file-metadata-once.patch) 将每条类型／时间／大小查询合并到同一次 VFS lookup，保留 file-clock 和软链接语义；Core `007-count-package-admission-in-startup.patch` 将包校验纳入真实启动计时。完整校验保留，性能设备门槛由 [005/10](../../.scratch/005-m5-application-ecosystem/issues/10-reduce-runtime-startup-blocking.md) 持有。移除条件为上游等价实现通过相同元数据语义、包信任和设备性能回归。

GUI LVGL 0.8.5 的 [图片内部滚动补丁](espressif__brookesia_gui_lvgl/0.8.5/001-skip-relative-layout-for-image-offsets.patch) 已纳入 `production`，`gui-candidate` 保留为同组合入口。仅 ImageOffsetX/Y 更新跳过相对布局重算，图片来源、文字、几何与混合更新保持原路径。真实 Backend 方法 host 回归覆盖两条路径；原包性能、截图和 Apps 真机联合门槛已通过；持续流畅性仍由工作票验收。结果由 [005/10](../../.scratch/005-m5-application-ecosystem/issues/10-reduce-runtime-startup-blocking.md) 持有。

Core [同域队列候选](espressif__brookesia_system_core/0.8.4/010-share-task-domain-strands.patch) 已纳入 canonical manifest，同目录 `scheduler-candidate.json` 保留相同补丁组合；显式 `--patch-set scheduler-candidate` 在 GUI 候选上使 App／App Input、GUI／GUI Input 各共用一个 strand，保留原 gate 和 callback context。真实 group callback 与 Boost strand 回归验证独立 timer 的进展；原包压力、截图和完整 Apps 回归通过后已纳入默认 manifest。显示缓冲实验另用 `--display-buffer-height 80 --display-single-buffer`，保持默认 40 行及原双缓冲选择；实验配置和源码身份随 patch-inputs 保存。两项状态由同一工作票持有。

Core 图片来源背压候选 [011](espressif__brookesia_system_core/0.8.4/011-bound-image-source-dispatch.patch) 已纳入默认 manifest：`SetViewSrc` 通过既有同步 GUI Owner 队列按序完成，避免周期 App 在 GUI 变慢时持续创建任务／promise。真实 call site 和 run_task_sync 模板覆盖慢 Owner、有界任务、全序更新与错误传播；真机 mutex 分配 abort 回溯及候选状态仍由 005/10 持有，原包联合回归通过后已纳入默认 manifest。

Core 0.8.4 新增[Overlay 请求有效性查询](espressif__brookesia_system_core/0.8.4/013-overlay-request-validity.patch)，由 [019/03](../../.scratch/019-system-shell-remediation/issues/03-arbitrate-overlay-input-and-deadlines.md)持有。该隔离实施候选只读取真实请求 Owner，不复制队列；查询在恢复呈现或提交结果前执行，调用不得持有 GUI 锁。源码/构建证据与尚待集成和真机门槛见[实施记录](../../.scratch/019-system-shell-remediation/records/2026-10-04-overlay-isolated-implementation.md)，不以加入 manifest 代替设备验收。


Core 019 整合补丁 012–014 分别处理 partial initialization 清理、真实 Overlay 请求有效性与 staging 同步删除旧成员；前序性能补丁保留，准确应用/hash、源码回归及尚未完成门槛见[019 联合整合记录](../../.scratch/019-system-shell-remediation/records/2026-10-05-joint-integration.md)。

esp_lv_decoder 0.4.3 的[不透明 PNG 原生 RGB565](espressif__esp_lv_decoder/0.4.3/001-copy-opaque-png-as-rgb565.patch)只在首次解码确认所有 alpha=255 后转换，透明 PNG、非 RGB565 display 与分配失败保持原格式；同时按实际 stride 解码 padding 行。Lib utils 的[空闲 worker 即时唤醒](espressif__brookesia_lib_utils/0.8.2/002-wake-idle-worker-on-task.patch)保留逐项 dispatch 和 busy 后 1 ms 让步，空闲等待可被入队任务/到期 timer 唤醒。真实调用点回归、单变量真机测量与最终组合结果见[延迟优化记录](../../.scratch/005-m5-application-ecosystem/records/2026-10-05-runtime-timer-latency.md)，不得以 host 通过代替性能及 watchdog 门槛。


esp-boost 0.6.0 的[ESP 条件变量等待时钟补丁](espressif__esp-boost/0.6.0/001-match-esp-condition-wait-clock.patch)匹配该平台默认 CLOCK_REALTIME 的条件变量初始化，保留其他平台的原路径。它是即时唤醒候选在真机启动失败后定位的前置修复；原失败、真实等待方法 RED/GREEN、设备结果和采纳边界同见延迟优化记录。

Core 的[诊断输出降优先级](espressif__brookesia_system_core/0.8.4/017-lower-timer-diagnostic-priority.patch)在 ESP 上只在输出 timer 样本期间将当前 worker 降至最多 2，并通过作用域 guard 恢复原优先级。诊断仍保留有界发布与丢窗标记；真实输出调用点回归验证输出期间优先级及结束后恢复，性能收益仍须原包真机测量。

Decoder 的[二值 alpha PNG 原生绘制](espressif__esp_lv_decoder/0.4.3/002-copy-binary-alpha-png-as-rgb565a8.patch)只在 RGB565 display、alpha 全为 0/255 且 LVGL 支持 RGB565A8 时转换，alpha 平面保持半个 RGB stride；半透明、未启用目标格式和分配失败均保留 ARGB8888。原包无需改变，格式、padding、像素与 fallback 回归通过后仍须真机计时和截图验收。

Core 的[有界异步 source 队列](espressif__brookesia_system_core/0.8.4/018-bound-asynchronous-image-source-queue.patch)取代 011 的同步等待，恢复上游 SetViewSrc 的异步提交契约：返回值表示接受，实际 GUI source 失败仍由 GUI Owner 报告。每个 App/document 待处理批次最多 8 项、32 KiB，保留所有已接受 source 的 FIFO 顺序，不合并或静默丢弃换帧；最多一个批次执行、一个后继 GUI task 排队。队列满或调度失败立即拒绝；停止／卸载／重启（包括保留同一 DOM）撤销旧 buffer。旧实例不能把已排队内容应用到新实例。回归同时验证非阻塞、容量、顺序、失败和撤销，仍须原包计时与长期压力验收。


Core `026-revoke-input-requests-on-system-stop.patch` 在正常 stop 的 App Owner drain 中撤销剩余系统输入请求、队列和 Dialog handler，不交付已停止 Owner 的旧结果，不重置请求身份。调度失败保留错误诊断并阻止直接 start，旧输入结果失效；显式 deinit 清理后才允许重新初始化。同步 host 回归不替代实际 callback/GUI 竞争。缺陷复现、验证和移除条件由 [019/02](../../.scratch/019-system-shell-remediation/issues/02-complete-stop-and-normal-restart.md)及[本轮核对](../../.scratch/027-reliability-closeout/records/2026-10-09-reliability-audit.md)持有。

## Native App 自绘与多点输入

LVGL 9.5.0 的[索引图压缩逐行解码补丁](lvgl__lvgl/9.5.0/001-partial-compressed-indexed-images.patch)允许 `RAM_LOAD=0` 的原生 RLE 索引图保留调色板／索引图，按需转换一行 ARGB；不全局展开全部索引图。[变换完整图补丁](lvgl__lvgl/9.5.0/002-complete-indexed-map-for-transforms.patch)让缩放／旋转绘制按需请求完整 ARGB，避免单行源图在变换中读取错误坐标；未变换图片继续逐行绘制。输出长度、短 header、失败清理、实际软件渲染像素与真实 decoder 回归由 [031/12](../../.scratch/031-chronos-dials-research/issues/12-unified-companion-acceptance.md)持有。上游提供等价能力并通过同组回归后移除；完整候选与设备门槛单独记录。

精灵像素表盘通过 GUI Interface 的[图像采样字段](espressif__brookesia_gui_interface/0.8.2/006-declare-image-antialias.patch)和 GUI LVGL 的[采样保持补丁](espressif__brookesia_gui_lvgl/0.8.5/010-preserve-image-sampling.patch)，显式选择最近邻放大。`imageProps.antialias` 默认 true，保持既有文档行为；source、尺寸和相对布局更新不再强制覆盖该选项。字段类型、默认兼容和真实 Backend 调用点回归由 [031/11](../../.scratch/031-chronos-dials-research/issues/11-pokemon-companion-implementation.md)持有。上游提供等价逐图采样配置并通过同组回归后移除；真机显示门槛不由 host 结果替代。

GUI Interface、GUI LVGL 和 Core 的 App 所属自绘补丁沿既有节点生命周期管理挂载，Core 选择调用 App 的 document，LVGL 负责 thread guard、失败清理和销毁前撤销。输入复用 MultiTouchPointerManager 的缓存，产品 Shell 提供覆盖、息屏和系统手势的取消代次；不新增输入采样器或 GUI Manager。Core 的新公共类型要求所有构建组合共同选择 GUI Interface 补丁；scheduler-candidate manifest 与 canonical manifest 保持一致。API 与限制见 [开发契约](../../docs/development/native-content-api.md)，源码/构建证据由 [028/10](../../.scratch/028-badge-native-app-migration/issues/10-native-content-and-pointer-seam.md)持有；上游提供等价公开能力并通过同组回归后移除补丁。


2026-10-18 的产品 Settings 统一验收在两次 reset 中发现触摸 I2C probe 发生于 chip factory 复位之前。Board Manager 0.5.15 第二个补丁按声明的 reset pin／极性先复位再探测，并清理新增失败资源；未声明 reset pin 的设备保留原流程。生产初始化器原始失败／补丁成功测试为 `firmware/test/host/test_touch_probe_reset.py`，构建与设备门槛由 [035/02](../../.scratch/035-035-product-settings-app/issues/02-unified-build-device-acceptance.md) 持有，不能仅凭 host 通过认定硬件原因已验证。


NES 0.8.2 的[输出字节序补丁](espressif__brookesia_emulation_nes/0.8.2/001-respect-visual-output-byte-order.patch)消费真实 Display 输出的 `byte_order`，只在载入时编码 256 项 RGB565 调色板；Native、Swap16 与明确大小端输出均由实际转换函数回归覆盖，屏幕和 buffer 输出不按产品名称特判。HAL 的[条带批量补丁](espressif__brookesia_hal_adaptor/0.8.4/011-batch-external-display-dma.patch)将延迟内部 DMA 暂存增加到 8 KiB，347×304 画面从 152 次减为 28 次提交，并让内部 GUI 缓冲跳过板级总线查询。保留原完成、deadline 和迟到 DMA 生命周期语义；上游提供同等安全输出、正确字节序及相同回归通过后移除，真机性能结果由 [028/12](../../.scratch/028-badge-native-app-migration/issues/12-super-mario-nes.md)持有。


NES 的[外部栈关闭补丁](espressif__brookesia_emulation_nes/0.8.2/002-honor-disabled-external-worker-stack.patch)修复 ESP Kconfig n 不生成宏时被错误解释为默认 1：ESP 上未定义即为 0，非 ESP 的原默认值与显式覆盖保留。真实生产头文件的 host 编译回归分别覆盖 n、y、portable default 和 explicit override。产品配置使用已有的 NES 专用 scheduler、两个 8 KiB 外部栈和 priority 7；内部栈未获得足够收益且挤占音频 DMA 内存，因此不作为产品默认。较低优先级实测让模拟速度退化，因此保留已测的 7；构建入口纠正旧配置并验证 numeric core 0。运行性能与资源门槛仍由 [028/12](../../.scratch/028-badge-native-app-migration/issues/12-super-mario-nes.md)持有；上游正确消费 Kconfig n 并通过同组回归后移除此补丁。

NES 的[可选 CPU IRAM 补丁](espressif__brookesia_emulation_nes/0.8.2/003-allow-cpu-interpreter-in-iram.patch)让 ESP 构建可将既有 CPU interpreter 热点放入内部指令 RAM。组件默认关闭，产品构建显式选择；不改变 CPU 指令语义、PC 默认值或画面分辨率。真实 CPU 源码回归验证开／关时的 section 和小程序执行，内部内存与性能验收见 [028/12](../../.scratch/028-badge-native-app-migration/issues/12-super-mario-nes.md)。

NES 的[超时 cadence 补丁](espressif__brookesia_emulation_nes/0.8.2/004-avoid-extra-idle-after-frame-overrun.patch)保留正常期限，严重超时仅将期限钳制到当前时刻，移除额外完整帧周期的 idle。原生产调度控制流在可控时钟下复现失败，修复后覆盖提前、正常、轻微迟到和长耗时。另以[Panel 完成计数](espressif__brookesia_emulation_nes/0.8.2/005-count-panel-frame-completions.patch)区分真实显示完成与 producer enqueue，性能结论必须分别报告模拟、绘制与完成率。

HAL 的[完成即回收补丁](espressif__brookesia_hal_adaptor/0.8.4/012-release-completed-display-staging.patch)避免游戏退出后继续占用 8 KiB 内部 DMA 内存。回收只在没有在途传输时进行；提交失败不会留下虚假的在途序号阻止后续帧，首次分配日志不随每帧重复。真实 HAL 回归覆盖完成回收、deadline 回收、超时保留和失败重试；蓝牙与音频的设备内存验收见 028/12。

Display 0.8.2 的[独立执行补丁](espressif__brookesia_service_display/0.8.2/003-opt-in-dedicated-display-workers.patch)提供可选的两个专用 scheduler worker，默认仍使用共享 scheduler。两个 worker 让持续 render loop 与触摸任务可分别推进；产品选择 PSRAM 栈、priority=8、两个 worker 均固定 core=0，NES 的两个 worker 在当前对比候选均选择 core=1；此前同绑 core1 的 v28 曾触发 Idle 看门狗并被拒绝，当前候选包含 pthread 默认初始化修正，仍须重新通过稳定性与性能验收，不能由配置推定安全。真实构造函数回归覆盖默认共享、显式独立、ESP 布尔选项未定义时的内部栈选择。产品 GUI 实际条带另在 System 装配处设为 8 行，给 BLE 运行后的 codec DMA 重建留出内部内存；构建配置的 GUI 默认高度不覆盖这个显式值。设备门槛见 028/12。

NES [006 内存访问补丁](espressif__brookesia_emulation_nes/0.8.2/006-place-memory-accessors-in-iram.patch)让既有 CPU IRAM 选项同时覆盖高频读写函数，保留设备 handler、镜像和跨页访问语义；真实函数主机回归同时检查 section 与行为。一次性 frame worker 日志核对实际线程、核心、优先级与栈位置，配置选择不能代替执行证据。

Lib Utils [004 线程默认配置补丁](espressif__brookesia_lib_utils/0.8.2/004-initialise-pthread-defaults.patch)从 ESP pthread 默认值初始化全部字段，避免未初始化 `inherit_cfg` 改变后代线程配置。真实 `ThreadConfig::apply` 在确定性未初始化内存填充下复现并验证，移除门槛记录在 manifest。HAL 012 另外保证提交失败后不抑制下一次 GUI 完成；超时后真实在途传输仍保持抑制与缓冲生命周期。

产品的 Lib Utils 002 保留有界等待兼容基线，生产另以 [005 idle 等待补丁](espressif__brookesia_lib_utils/0.8.2/005-block-idle-until-selectable-work.patch)在真实可监听的 ESP Boost eventfd 上执行 `run_one`，每个 callback 后仍保留一毫秒公平窗口。原虚拟 pipe 上的无限等待候选曾失败并撤回；修复唤醒源后的 v41 已通过启动、Wi-Fi、IP、交互及三轮取消／重开，但 Mario 性能仍未达门槛。二者不得混用结论，运行与设备门槛见 [028/12](../../.scratch/028-badge-native-app-migration/issues/12-super-mario-nes.md)。

HAL [013 功放恢复补丁](espressif__brookesia_hal_adaptor/0.8.4/013-restore-pa-state-after-codec-open.patch)修复 codec enable 外部改变 PA GPIO 后缓存仍显示关闭的问题。每次 codec open 强制恢复目标状态，恢复失败关闭 codec；真实 open／close 方法回归覆盖静音重开、正常播放、失败重试与无 PA 控制设备。

NES 的 [007 PCM 合包](espressif__brookesia_emulation_nes/0.8.2/007-batch-queued-pcm-without-waiting.patch)最多合并四个已排队源帧，保留 borrowed release，分别计数源帧／字节／写入；[008 feed 清理](espressif__brookesia_emulation_nes/0.8.2/008-quiesce-audio-feed-before-release.patch)串行真实 flush 与 stop，不将取消的任务 handle 当作 callback join。[009 完整回调退役](espressif__brookesia_emulation_nes/0.8.2/009-drain-retired-frame-and-audio-callbacks.patch)由每次运行的 epoch 覆盖整段 frame/audio callback，控制事务退役并实际等待旧回调后才恢复／卸载，拒绝 callback 内同步生命周期控制；Runtime 保护完整模拟／转换，Display 超时只诊断，借用帧仍等实际 HAL release。ServiceBase 的 stop/deinit 仍要求外部 Owner 调度，HAL 永不 release 时 stop 不会被伪报完成。实际生产函数与 ASan 回归覆盖旧版 PCM、视频 UAF、跨 stop/reload 的状态／调度污染、迟到 callback 和并行 flush；对应上游具备同等安全语义、主机与真机门槛均通过后移除。性能、声学及实机可玩性仍由 [028/12](../../.scratch/028-badge-native-app-migration/issues/12-super-mario-nes.md)验收。


LVGL 9.5.0 的 [pinned cache 生命周期](lvgl__lvgl/9.5.0/003-preserve-pinned-image-cache-lifetimes.patch)与 [compact indexed map 缓存](lvgl__lvgl/9.5.0/004-cache-compact-indexed-maps.patch)沿既有图像缓存 Owner 修复：退休 entry 后等待最后一个 descriptor 释放，平面压缩索引图缓存 compact map 并为每次 open 重建独立行状态；参数不同不混用。GUI LVGL 的 [representation 预算](espressif__brookesia_gui_lvgl/0.8.5/011-account-compact-bin-cache-representation.patch)仅对实际 partial BIN 使用索引体积，不扩大产品预算。真实 LVGL／Policy／PNG open-close host 回归与故障注入见 [cache Owner 测试](../test/host/test_image_cache_owner.py)；测试边界、失败证据和真机 A/B 状态由 [009/09](../../.scratch/009-ai-native-foundation/issues/09-connect-accepted-system-capabilities.md)持有。锁定上游提供等价行为并通过相同像素、参数、pin/drop/resize/OOM 回归后移除。

HAL 0.8.4 的 [Settings 临时广播取消补丁](espressif__brookesia_hal_adaptor/0.8.4/015-stop-mouse-advertising-only.patch)为既有 MouseIface 增加默认返回失败的 `stop_advertising_only()`；实际 BLE backend 将广告意图、GAP 回调和 host-sync 启动串行化。此操作不终止连接、不关闭接口、不删 bond，旧 disconnect／close 行为不变。System 为 [Settings](../../.scratch/035-035-product-settings-app/spec.md) 的临时请求持有私有 epoch；退出只撤销匹配的排队／活跃意图，新 Remote 请求与已完成连接不受旧取消影响。上游提供等价操作并通过同样竞争回归后移除；production、真实广播及电脑互操作仍需独立验收。
