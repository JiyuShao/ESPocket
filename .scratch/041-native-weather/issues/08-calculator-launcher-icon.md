# 08 — Calculator Launcher 图标统一

**What to build:** 在 Launcher 中以与其他系统／Native App 一致的白色几何线条计算器图标显示 Calculator，正常启动原应用。

**Blocked by:** 源码与资源已独立接受并进入当前941，check4ffd及同firmware tree的production905已完成；07持有的Calculator两主题真实显示／透明边缘与实际启动设备条件仍待，未部署不称已替换。

**Status:** ready-for-agent

2026-11-04 执行回执：固定 `30750470cfd2943548b0cc4f2daa6d775616aba6` 经独立资源／包／幂等审查及 formal check 接受，已串行集成到 `d4b88b7c4679685232a2a8d3f09036f6471d3c31` 并交付[草稿 PR14](https://github.com/JiyuShao/ESPocket-Private/pull/14)。该新组合未通过完整检查、production 或设备视觉／启动验收，原票不关闭；云 CI 为 user_disabled／ci_passed=false。详见[交付证据与未验门槛](../records/2026-11-04-source-deliveries-and-remaining-gates.md)。

- [ ] 使用[图标补充记录](../records/2026-11-03-launcher-icon-addendum.md)中的 Calculator SVG 设计，匹配现有 64×64、3.5px 白色圆端线条与透明底风格；无白色外框底图，实际缩小后清晰可辨。
- [ ] 接入既有可重现图标生成及资源摘要校验链，保存正式源设计与输出，避免重跑生成器回退图标或改写其他既有图标。
- [ ] 通过 Calculator 自有图标声明和现有 Core／Launcher 图标链加载，必要时更新对应 Runtime 包及资源元信息；源与包逐成员一致，不在 Shell 中按应用身份覆盖图案。
- [ ] Calculator 的身份、执行模型、计算功能、设置与生命周期不变，图标完整显示且可启动原应用；两主题对比与透明边缘正确。
- [ ] 适用资源／包检查、完整 firmware 检查、隔离构建和独立审查通过；设备视觉与实际启动交给 07，未部署不宣称已替换。


2026-11-05 14:18：当前941完整check4ffd及对应firmware tree的production905／173manifest已通过，PR15已更新同941。此前组合未通过只属当时历史；设备视觉／启动仍由07持有，原票未关闭。云CI保持user_disabled／ci_passed=false。见039当日执行record。
