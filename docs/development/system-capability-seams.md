# 系统能力兼容 seam

此文档描述目标接口约束，不声称接口已实施。锁定版本差异与源码证据由 [019 核查记录](../../.scratch/019-system-shell-remediation/records/2026-10-04-compatibility-design.md) 持有；未决产品规则仍由对应 ticket 持有。版本升级必须同次核查 manifest/lock、兼容测试、资源和必要设备证据。

## 状态与采样

当前界面只投影 Owner 的有效值或未知结果。Wi-Fi Idle/Inited → Off、Started/Disconnecting → On、Connecting → Connecting、Connected → Connected，读取失败与未识别值 → Unavailable；不凭 Started 猜连接失败。Battery 有有效 percentage 才显示百分比，其余显示 `?`，不保留旧值；absence 与读取失败的实际原因留在 Owner／诊断中，不扩展界面状态。时间沿现有 SNTP/时间 Owner 的有效性结论显示，失败或无效为 `--:--`；断网不另行清空有效时间，也不在 Shell 新增离线保时或跨 stop 缓存。IsTimeSynced 不是跨重启 RTC 可信声明。现有 Surface 与 Quick Settings 足够承载本范围，不另建 peek 或数据年龄详情。

先订阅、再首次读；首次读与并发 event 的顺序用采样/request generation 核对。每个 Owner 至多一个在途刷新，事件合并为最新有限呈现输入，定时器只在显示需要时刷新。调用失败可再读，不自动发起 Wi-Fi 重连或改时区。停止后旧 callback 不准触达 GUI。相关实现/验收由 [06](../../.scratch/019-system-shell-remediation/issues/06-design-status-validity-and-presentation.md) 持有。

## Settings 与调试

保留 Settings 自有导航与 Debug 业务。准入检查必须覆盖页面进入、动作、启动时持久偏好恢复和开发模式关闭；仅在 Adapter 的 on_action 拦截不能防止 Settings on_start 自动恢复采集。优先增加官方 Settings 的 admission hook；若公开 seam 不足，按真实 Owner 维护有 hash 的限定补丁并核查授权范围，不能以资源隐藏代替准入。

Utils 的 start/stop 与 SetDebugConfig 是共享全局行为。目标为 Utils 内 session/lease 或等价的 caller ownership seam：返回 token，释放只影响该 Owner；独立观察已有采集不调用 Stop。仅记录「我看到 stopped 后调用 start」不能避免竞态。配置阈值也需所有权/冲突结果。Settings Back/Home 退出后，当前用户开启的调试浮层可保持；Developer Mode off 和 System stop 使该产品 session 失效并释放。不能新增另一套 Profiler。

Shell 从 DebugStateChanged、MemoryDebugSnapshotUpdated、ThreadDebugSnapshotUpdated 及首次 GetDebugSnapshot 建立有限呈现；显示 timestamp age，不把空/旧缓存当实时。采用上游 1000 ms 内存、5000 ms 线程间隔和 1000 ms 线程采样默认值，保留 Settings 有效范围及阈值。实际支持同时由 Utils capabilities 和有效编译配置判定。UI 采集开销与输入响应必须实测；USB 导出另有 DEV-003 协议边界，不在本次设计默认加入。

## 环境刷新

当前交付按英语界面验收，保留已有字体与语言资源。字体在 App 文档加载前 register_font_file；根据实际注册资源设置 default font 与 language，回退语言必须受实际资源支持。文件字体 backend 未启用时不可宣告支持，英语界面不取消用户内容的已有字形支持。

主题沿现有 Settings 的 Light/Dark 选择路径保存偏好、提示重启，并在启动时恢复；临时默认回退不覆写保存值。当前不追加全产品翻译、语言切换或不重启即时刷新，也不要求为它们新增 Core 事务 seam。

若以后重开 [09 多语言](../../.scratch/019-system-shell-remediation/issues/09-design-language-and-font-support.md) 或 [10 即时主题](../../.scratch/019-system-shell-remediation/issues/10-design-live-theme-switching.md)，再核对 change hook 对 Shell 文案、Launcher 投影与原生 Overlay 字体／颜色的刷新，验证实际应用、部分失败与持久保存的不同结果。即时刷新需保留对象、Page、草稿、selection 和 request identity；App literal text 仍由真实 Owner 更新。已有 hook 不是全产品即时刷新的完成证据；这些扩展约束不作为当前英语界面与重启生效主题的交付前置。

## Files 接入

完整 Files 文件管理器已取消，[11](../../.scratch/019-system-shell-remediation/issues/11-design-files-integration.md) 保留历史接口方案和未验条件；当前不新增官方组件依赖、目录策略接口、导航例外或文件管理界面。已有 Storage／Core 的包与私有路径准入继续由真实 Owner 执行。

## 显示源与 Expansion

优先使用锁定 DataFlowRegistry.open_visual_operation、VisualOperation.get_sources/get_active_source、set_active_source_role/set_active_source_named；source name 只表示路由名称，需要配合 operation identity 与 Running Instance。恢复失败保留可用 GUI，报告恢复失败并使 continuation 失效。provider revoke/source removal 后不自动重建 source；输出、buffer 和 producer 的停止由真实 Owner 处理。

Expansion 模块提示已取消，历史接口与提示方案保留于 [15](../../.scratch/019-system-shell-remediation/issues/15-design-expansion-notifications.md)；当前不新增 API、采样 timer、提示或依赖升级。

## 手机配网

手机 SoftAP／网页配网已后置，以下约束仅用于将来恢复 [14](../../.scratch/019-system-shell-remediation/issues/14-design-phone-wifi-provisioning.md) 时复核，不作为当前实施前置。现有 Wi-Fi 页面优化沿用 [035 产品 Settings](../../.scratch/035-035-product-settings-app/spec.md) 的组件与真实 Wi-Fi Owner，不新增 portal。

锁定 API 为 TriggerSoftApProvisionStart/Stop、Set/GetSoftApParams、GetGeneralState、GetConnectAp、GeneralEventHappened/SoftApEventHappened。System 会话归属独立于 Shell 页面；Back/Home 的会话行为待 [14](../../.scratch/019-system-shell-remediation/issues/14-design-phone-wifi-provisioning.md) 确认。复用官方 portal/DNS/Web 页面，不新建 server。

Start/Stop 是操作提交；启动中、AP ready、连接中、取得 IP、portal 已停和持久化结果分别观察。只能展示由 Owner 确认的 AP SSID/密码/地址，不将二维码加入 AP 等同提交家中 Wi-Fi 凭据。不得在日志、USB 快照或未来 Context 中导出密码。恢复原 target 的强保证需要 Wi-Fi/HAL 会话 generation、停止投递/在途任务与保存终态 seam，不能在 Shell 简单 SetConnectAp 冒充事务回滚。

## Exposure Decision

| Capability | Decision / Owner | 未来语义、authority、risk 与 lifetime |
|---|---|---|
| 状态 | deferred；Service/System | 未来 Context 明确 freshness/validity，Wi-Fi/Time/Battery Event 来自 Owner；只读低风险，按 caller/字段准入；订阅随消费方实例结束，06 持有后续设计 |
| 调试 | unexposed；Utils/System | 内存、线程名、阈值和测试控制只在 Developer Mode；不向 Assistant 注册采集/USB Action，避免扩大 DEV-006 |
| 语言/主题 | deferred；Core/System | 当前英语界面与已有重启生效主题不新增 Assistant 接口；未来环境 Context／显式 Set Action 需 User Intent/Scoped Grant，结果区分显示与保存。09/10 扩展已后置，不是当前交付前置 |
| Files | unexposed；Storage/Core | 完整 Files 已取消，当前不新增文件浏览、rename/delete Context 或 Action；11 保留取消与历史范围记录 |
| 显示路由 | unexposed；Display/System | 内部 source arbitration 不作为 Assistant raw source/HAL Action；App 暴露具体产品能力时另审 |
| 配网 | deferred；Wi-Fi/System | 未来 session 状态 Context、显式 Begin/Cancel Action；网络中断风险需当次 User Intent，密码不读取，操作已提交时不假报撤销；14 持有 |
| Expansion | unexposed；Device/Shell | 模块提示已取消，不新增模块 Context 或插拔 Event 暴露；15 保留历史范围记录 |

Deferred 项在上述工作票中保留决策记录；退出当前队列不等于开放 Assistant 调用。这里不实施 009 Provider/Agent Manager。
