# 04 — Core 分阶段启动

**What to build:** 原 Core 持有启动进度与取消／失败回滚，GUI 等待释放 App Owner；明确单阶段阻塞与 250ms 尚未完成。

**Blocked by:** None.

**Status:** ready-for-agent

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
