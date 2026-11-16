# 03 — 原生天气首页跑通

**What to build:** 从 Launcher 打开 Native Weather，实际联网显示当前城市、原天气图标、大温度、最高／最低和湿度，并能在系统明暗主题下正常 Home、重开。

**Blocked by:** 当前a8a完整组合与build905651新production／manifest及独立候选身份核验已完成；设备工具修复独立复验与实际加载后，继续唯一设备的真实联网首页、Home／重开验收。源码离线证据保持，不等待收费云CI。

**Status:** ready-for-agent

2026-11-04 执行回执：累计源码与 Product 装配后继 `5dc4b0e8bf17339afbe5098c7d03099f293b204d` 已登记 `delivery-0705ce617326419698791957b552e6a5`，Weather 5 项、GUI 2 项和资源探针 1 项通过；独立审查已按完整 c20b79f..5dc4b0e 范围实际绑定。旧完整检查因磁盘预算中止 raw137，后68项 Host 未执行，不能借定向通过关闭本票。原包、图标许可与默认城市溯源、完整组合、production 和设备验收仍待。详见[本轮交付与验收边界](../records/2026-11-04-source-deliveries-and-remaining-gates.md)。

2026-11-04 新后继回执：原包精确恢复后，独立审查发现的原图标／实际48字号／上海默认三项已固定bc643e8，登记delivery-6612027ed3994ec288264e89f0d83ed2。Weather5、Host2、资源探针1通过；将按完整c20b79f..bc643e8重新独立审查，完整组合／production／设备／许可与后继城市功能门槛均保留。详见[恢复与实际后继](../../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md)。

- [ ] 核对原 Weather 包的版本、摘要、图标来源与许可，记录完整功能映射，供后续票保持既有能力；不能凭历史截图假定实时数据或城市／缓存功能。
- [ ] Native App 接入共同 System Core 生命周期，由 Launcher 正常发现和启动；以原实现的当前／默认城市完成真实天气请求与首页呈现，不新增定位能力。
- [ ] 首页适配 466px 圆屏，接近已确认参考图的信息组织，沿用原天气图标及颜色，跟随系统明暗主题，无背景图片、阴影或持续动画。
- [ ] 网络不阻塞 GUI；加载、失败、缺失字段与演示数据准确呈现。Home、停止、重复打开与异步返回不会更新旧实例或遗留资源。
- [ ] 交付可运行的完整纵向链路与有意义的业务／生命周期回归；适用统一检查、文档检查及隔离完整构建通过，记录固定版本和独立审查结果。

2026-11-04 正式共同基线源码回执：真实cc7bb145..bc643e8完整29路径登记delivery-bf4b012d08274d25acfcf6c7e629ce4a，不同身份全量审查及正式check-ee9436c582f3481d89918994a072b240通过，已接受源码交付；后续同PR14串行集成因活动Settings共享System范围等待合法释放。尚无完整组合／production／许可／联网设备／物理验收通过，原清单保持未完成；证据见[本轮执行记录](../../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md)。

2026-11-04 许可来源核查：官方Store只证明精确0.2.0包字节，未给有效作者／源码／六张原图许可；官方框架根许可没有这些资产的来源映射。只读报告7115c884已收取，原许可勾选项仍开放；继续保留原图而不编造许可。详见[本轮记录](../../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md)。

2026-11-04 发布回执：Weather完整29路径固定bc643已串行进入PR14，当前累计head684eb6e另含Runtime共享D增量。原图许可来源核查尚无可绑定权利人／来源条款；完整当前组合／production／联网设备与物理仍未通过。云CI持续user_disabled／ci_passed=false，草稿等待其余门槛而非付款额度。详见[本轮交付记录](../../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md)。

2026-11-10 Host 后继：定向 Native Weather home/parser 与图标/font 证据见[Host follow-up](../records/2026-11-10-weather-host-followup.md)；只覆盖 Host/source 层，不改变真实联网、设备或物理验收状态。
