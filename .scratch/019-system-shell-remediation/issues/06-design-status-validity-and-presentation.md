# 06 — 简化系统状态显示

**What to build:** 复用现有 Watch Face、Card 与 Quick Settings，按真实 Owner 显示最小 Wi-Fi、时间与电量状态，核对未知值和失败降级，不新增状态详情页或独立 peek。

**Blocked by:** 当前a8a新production候选、manifest及独立身份核验已完成，等待受管设备工具修复独立复验／实际加载与唯一设备新鲜前置；真实像素、Owner恢复与物理条件仍未验。

**Status:** wontfix

- [x] 核对现有 Wi-Fi、SNTP、Device 的读取、订阅与失败路径，只补与下述最小规则不符的分支，不建立全局状态缓存。
- [x] Wi-Fi 使用 `Off`、`On`、`Connecting`、`Connected` 和 `Unavailable`；未知枚举、不可用或读取失败不得显示为 `Off`。
- [x] 电量有有效 percentage 时显示百分比；缺失、未知或读取失败显示 `?`，不保留旧百分比冒充当前值，不增加充电／故障详情。
- [x] 时间由现有时间 Owner 判定有效后显示；未同步、不可用或失败显示 `--:--`。断网本身不覆盖 Owner 的有效性结论，不新增离线时钟缓存或跨 Service stop 保时承诺。
- [x] 沿用现有 Surface 和全局 Quick Settings 入口，界面文案先按英语验收；不新增状态栏展开、独立 peek、age 标签或状态详情中心。
- [ ] 产品与开发契约同步；只在真实代码、构建及设备证据分别成立后记录相应结果，不因规则已确定而关闭实施验收。

## 兼容设计与执行单元

历史扩展草案见[源码核查](../records/2026-10-04-compatibility-design.md#06-状态有效性与状态栏)；当前范围由用户 2026-10-19 的“状态显示从简”收敛，产品规则见 [SCA-001–002](../../../docs/design/product/08-system-capability-alignment.md)。展开详情、独立 peek、可见数据年龄和新增离线保时均退出本票，不再等待这些设计选择。

1. 复用 `shell_status.cpp` 的 Service binding 和有限呈现值。Wi-Fi Idle/Inited 为 `Off`，Started/Disconnecting 为 `On`，Connecting 为 `Connecting`，Connected 为 `Connected`；未识别的值为 `Unavailable`，不凭 Started 推断连接失败。Disconnecting 仍属已开启，不误报正在建立连接。
2. Device 的 absence、读取失败和未知 percentage 可统一显示 `?`；诊断保留实际原因。有效电量格式和现有时间服务保持，时区变化只重格式化，不重设导航。
3. 全局 Quick Settings 的手势、App 恢复和 Overlay 竞争继续由 [021/01](../../021-global-quick-settings/issues/01-global-pull-overlay.md) 与 [024/01](../../024-shell-overlay-presentation/issues/01-overlay-presentation.md) 持有，不在本票重建入口或复制它们的验收。
4. Exposure Decision 仍为 deferred；本票不增加 Assistant 状态接口。未来只读状态的 validity/freshness 另按[开发 seam](../../../docs/development/system-capability-seams.md#状态与采样)设计。

### 实施前置与验收

- [x] 对最小显示映射做定向回归，覆盖合法值、未知枚举、空／错类型、断网、读失败和恢复；在真实状态路径上验证，不另写一套镜像实现。
- [ ] GUI 更新采用共同停止安全方案；callback/锁/迟到结果的共同门槛引用 [01](01-close-initialization-cleanup-gaps.md)、[02](02-complete-stop-and-normal-restart.md)，不另建 Service cache。
- [ ] 修改 firmware 后运行统一 host checks 与独立完整构建；不修改的现有能力引用已有证据，不重复开发。
- [ ] 最终统一设备候选验证现有 Watch Face、Card、Quick Settings：无网络冷启动、有效时间后断网／时区变化、有效电量与未知／读取失败后的显示恢复，记录 Owner 事实和实际显示。物理条件尚未验收，故障注入不冒充真实电池结论。

## Comments

2026-10-04 隔离兼容设计：补充锁定 API、真实 Owner、圆屏/资源、停止安全、Exposure Decision 与执行单元；仅文档核查，不计实施/构建/设备完成。详见[核查记录](../records/2026-10-04-compatibility-design.md)。

2026-10-19：用户要求状态显示从简。本票改为上述最小显示与未知降级核对，移除额外详情／peek 和保时策略选择，转 ready-for-agent；当前只确定范围，尚未修改 firmware 或勾选实施／真机条件。

2026-10-19：累计固定交付 `531f3e51349c5f3179ba612001200785e5cdb751` 已通过独立全新快照统一检查。首次复验拒绝 `499a492` 的小数电量截断；最终在真实解码前验证原始整数类型及 0..100，增加清旧值／恢复矩阵。GUI 回调改为现有 tick 消费 dirty 标志，受控替身回归不代表物理锁时序验收。完整构建、PR、真机结果分别绑定实际版本；本票设备条件保持未完成。[本批证据与真机清单](../../035-035-product-settings-app/records/2026-10-19-first-batch-offline.md)。

2026-10-19 最终复验退回：普通 bitmap Watch Face 电量未知仅隐藏数字层，没有明确显示 `?`，此前电量复合条件的全勾选过宽，已撤回。该软件缺口仍属本票，先复用现有反馈 label 补齐未知／恢复回归，再重新组合检查；真机预约不阻塞软件修复，物理条件仍未验。

2026-10-19 bitmap 修正：`282ab1aafc9b7c5e3a0f4b6cdcbd77e41ca86f19` 复用原反馈 label 显示 `Battery: ?`，时间同时未知则显示 `--:--  Battery: ?`，保留错误／notice优先。真实 poll、恢复数字、清问号、selector竞争与失败重试回归通过，独立固定源检查通过且 parent 负控失败；作者统一检查真实退出 0。电量软件条件恢复勾选，物理几何及新候选设备条件保持未完成。

### 2026-11-02 Core/生命周期范围决定

用户明确只保留 Core/生命周期修复；该扩展范围不再继续。原有设计、失败和限制证据保留。
