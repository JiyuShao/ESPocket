# 主题、渲染、电源与启动 Owner 整改

Sequence: 023

Status: active

2026-11-04：Settings preparing 独立复验已拒绝固定efe8c250，偏好读取前Wi-Fi副作用、Owner同步debug读取和首次缺键失败须按既有准备态批准修复；详见[04原票](issues/04-phased-app-start.md)及[实际审查后继](../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md)。250ms和设备验收继续开放。
Blocked by: 无独立功能开发全局阻塞；设备基本正确性、数据／备份／回退和发布门槛仍由原票持有，性能优化与测量后置集中收尾。

## Problem Statement

022 审查发现 Chat 普通颜色固定、System 直接管理 LVGL decoder，以及按 Chat ID 决定常亮；启动 Loading 后同步等待也阻碍系统输入。用户批准分四步整改。

## Solution

主题资源和动态绑定留在 App；解码缓存行为回到 GUI backend；System 消费 Core 已验证的 App 常亮声明；Core 持有分阶段启动、取消和回滚，System 只发起请求并提供维护节拍。

## User Stories

1. Chat 支持产品两主题，导航选中态与文字配对。
2. System 通过窄接口配置缓存预算与读取统计，不依赖 decoder 私有结构。
3. 任一执行模型可声明前台常亮，退出实例后不保留豁免；显式 PWR 与 Home 不受影响。
4. 启动请求返回后继续处理输入，取消或失败不能晚提交 Running 或恢复旧页面。

## Implementation Decisions

- Chat 更新为 0.1.3，普通界面用已注册语义变量；保留 Runtime 包资源归属。
- GUI LVGL 008 持有全局 decoder/cache hook，配置前检查完整 decoder 集合，失败不部分替换，释放不覆盖较新的 Owner。
- Core 024 增加严格 bool `package.keep_screen_on`，缺省 false；由原包信任路径验证内容，不新增权限或安装通道。
- Core 025 请求启动进入原 AppRecord 的 pending phase；重复同实例请求幂等，其他并行请求拒绝。现有同步 start_app 接口保留。
- 同步与分阶段启动共用 Core 私有准入、Runtime start、lifecycle、Running 提交与 GUI／Runtime 清理操作；调度方式保留，准入失败统一沿用原操作提示。见[共享回归](records/2026-10-08-core-start-sharing.md)。
- GUI 准备使用真实 GUI task 与 future，Owner 非阻塞轮询；Runtime load/start 与 lifecycle 分不同节拍。App Record 在 GUI 完成前不得卸载或替换，取消先标记、回滚后完成；stop/deinit 必须 drain。
- Chat 0.1.4 将 Agent discovery、网络探测与启动前 Agent 配置改为原异步桥；按 Running Instance epoch 撤销旧结果。Core 可开启启动阶段 Owner 耗时日志，定位剩余同步阶段。
- Chat 0.1.5 进一步异步读取 AppData 配置与 Coze 私钥；剩余服务绑定、Runtime 和 GUI 同步路径的事实及处理方向见[路径审计](records/2026-10-08-startup-storage.md)。
- 单个阶段内同步包准入、Runtime/Native callback 和 GUI parse 仍不能被强行抢占。250ms 与长阶段的治理保持单独未完成，不能因分阶段关闭响应要求。

## Testing Decisions

- 当前云 PR checks 按用户决定 `disable-paid-pr-checks-20261029-01` 保持 `user_disabled`、`ci_passed=false`；不启用、不重跑或等待付款额度。本机测试、独立 review、完整组合、适用 production 构建、设备／物理验收及用户最终 merge 继续有效。见[决定与证据](../039-parallel-delivery/records/2026-10-29-disable-paid-pr-checks.md)。

- 两主题真实 GUI parser 与实际 JS refresh；原包 trust gate 对 missing/true/false/错误类型声明的回归。
- 真实 decoder policy 生命周期、容量拒绝、超预算、不足连续内存与统计 reset。
- 真实 Core 进度方法验证慢 GUI 等待、重复请求、取消／失败／回滚、重启与清理。
- 统一检查、Markdown、隔离构建及 BPK 逐成员匹配；真机视觉、性能、顶部手势与 PWR 响应另外验收。

## Out of Scope

- 不部署，不访问设备或改变 Store Catalog。
- 不新增 App manager、显示偏好缓存或第二套 trust gate。
- 不宣称任意阻塞 Native callback 可安全抢占。

## Tickets

- [01 — Chat 主题资源](issues/01-chat-theme.md)
- [02 — GUI 解码 Owner](issues/02-image-decoding-owner.md)
- [03 — 前台常亮声明](issues/03-foreground-screen-policy.md)
- [04 — Core 分阶段启动](issues/04-phased-app-start.md)

## Further Notes

- [2026-10-08 离线整改结果](records/2026-10-08-offline-remediation.md)

- [前置审查](../022-loading-code-audit/records/2026-10-08-review.md)
- [分层](../../docs/design/architecture/02-layered-architecture.md)
- [维护补丁](../../docs/adr/0016-maintained-upstream-fixes.md)


2026-11-02 用户批准Chat先呈现准备中、后台取得Device／AgentManager／AudioPlayback后开放操作，保留旧同步API并安全取消／回收。新增start_service_async及限定provider lane属于本次明确批准的023/04范围；不扩大到任意provider或全部Native／Runtime／GUI callbacks，不引入全局服务预热／缓存。独立生命周期／时序回归与原三次250ms物理验收继续分别执行，见原04票及当日启动审计。决定approve-chat-async-service-start-20261102-01，直接答复及范围JSON保存在当前执行证据。


2026-11-02 当前离线进展：用户批准的Chat后台服务准备已固定ad270累计12文件，独立213TU proof与仅两元数据字段修复的独立复核通过；最终源full受支持权限重试在途。串行后的完整组合、新production／manifest与同PR10发布仍待接续；250ms及物理条件不以Host结果替代。见[04原票](issues/04-phased-app-start.md)及[当日执行记录](../039-parallel-delivery/records/2026-11-02-execution-frontier-and-device-diagnostics.md)。


2026-11-02 接续：Chat累计ad270的最终正式源full a5a130已通过并接受（781发现／778执行／3既有skip），已准备在f106唯一串行线上组合；组合自身full、新production／manifest、同PR10及物理250ms仍为后继，不能借源绿灯。见[04原票](issues/04-phased-app-start.md)。


2026-11-03 023/04 GUI私有读取／解析拆分在新claim29d的fresh594工作树继续：原3eea未完成checkpoint8d36及失败保留，范围交接增加Host reference CMake PRIVATE include。Native准备态、Runtime总时限待其具体决定；用户已批准的Chat方向与原250ms／物理门槛保持。见[收件与范围交接](../039-parallel-delivery/records/2026-11-03-product-source-acceptance-and-gui-handoff.md)。

2026-11-03 后续用户已明确批准 Runtime 共享启动总时限与 Settings 准备态；上段及历史记录中的对应“待决定”已解除。当前执行边界以[两项启动政策决定](records/2026-11-03-startup-policy-user-decisions.md)和[04 原票](issues/04-phased-app-start.md)为准：共享 D、超时后真实 Owner 回收与 UNKNOWN、Settings 异步读取及迟到结果撤销均须实施和独立复验；目标设备阈值、原三次 250 ms 与人工物理条件保持。批准无需重复取得，尚未实施不能记为完成。

2026-11-04 执行状态：Runtime共享D累计源码已独立审查并串入PR14；目标设备正阈值、完整组合与production及原250ms／物理条件保持未完成。云CI按用户决定禁用、ci_passed=false；本轮证据见[协调记录](../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md)。

2026-11-07 用户优先级（Tech Lead转交）：“性能问题不要阻塞开发，最后解决”“告诉 main，让 main 加快进度吧”。启动耗时、Loading流畅度、Water／页面帧率和性能比较保留到集中收尾，不作其他已授权独立功能前置；崩溃、死锁、数据完整性及基本功能正确性继续处理，单串口、当前候选、备份／读回／回退门槛保持。Weather04／05／06／09已解除对03整票设备／性能关闭的等待，仅复用已接受的03源码前置；04→05→06共享代码串行，09独立资源任务按容量补位。

2026-11-07 039协作体系已由用户取消／退休；本业务不等待039机制开发、演练、自动接续或整体验收。既有业务源码、失败记录和验收条件保留，继续按实际功能依赖、当前完整检查／production候选、唯一设备数据备份／读回／回退与基本正确性推进。性能优化／测量集中收尾，不阻塞独立功能开发。
