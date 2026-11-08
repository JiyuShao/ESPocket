# 09 — Weather Launcher 图标统一

**What to build:** 在 Launcher 中以与其他系统／Native App 一致的白色太阳与云图标显示 Native Weather，正常打开天气首页。

**Blocked by:** PR18 已于 2026-11-07T14:01:35Z 合并至 develop（merge `dcea769afd44bf3003c190dff3b7411abfc71f46`）；当前67树与合并后的 develop 树一致。剩余07设备／实际联网／视觉触摸及原未验条件。不重复派发已验源码或集成，性能按用户优先级集中收尾。

**Status:** ready-for-agent

2026-11-07 用户明确要求04／09已接受增量先准备可审阅PR，不等待05／06全部或设备／性能。本轮仅准入唯一集成线组合固定05de与4f、处理历史Launcher摘要断言并补实际组合门槛；入口图标实现已接受，不重做设计。不纳入未复验小时a4c5，不修改运行中的0f batch／production。07设备条件及未完成PR门槛保留，草稿未满足ready条件不得标ready。

2026-11-07 源码阶段已接受：完整4f45c8fbd358613d3d5bcf010631077471ee6463／delivery-d269369f4a434bb5ae58c89f16599a4d经不同作者联合复验和正式check-e2f805654e09480f93ee19a738df8a74三命令exit0，review-7a041f6a97a94431b90ea3c06cca7fa1接受。原988共享测试空白失败保留，未改PASS；完整组合／production及07设备项保留。见[固定来源与复验](../records/2026-11-07-launcher-icon-independent-review.md)。

2026-11-07 用户优先级：性能问题后置，不能阻塞功能开发。03 的源码已独立接受、集成并进入当前固定0f；本票代码阶段不再等待03整票的设备／物理／性能验收关闭。保留03的联网、数据和生命周期基本正确性与许可限制，保留本票全部原验收；当前开发基线可使用等价develop源码。Weather共享源码写入按04→05→06串行，09图标可在独立资源范围并行；实际准入仍遵守现有预算与唯一集成线。

- [ ] 使用[图标补充记录](../records/2026-11-03-launcher-icon-addendum.md)中的 Weather SVG 设计，匹配现有 64×64、3.5px 白色圆端线条与透明底风格；实际缩小后清晰可辨。
- [ ] 图标归 Native Weather 自有资源与 manifest 声明，通过现有 Core／Launcher preload 与 release 生命周期加载；不增加 Shell 的应用身份特判。
- [ ] 接入既有可重现生成链与摘要／尺寸校验，正式 SVG 与输出可追溯；不改变其他既有图标，重新生成不回退本图标。
- [ ] 仅 Launcher 入口图标重绘，天气首页、小时预报与详情中的原天气图标及颜色继续保留；明暗主题均完整可辨，启动仍进入同一 Native Weather。
- [ ] 适用资源检查、完整 firmware 检查、隔离构建和独立审查通过；设备视觉与实际启动交给 07，不自动修改旧 Store 安装包或用户数据。
