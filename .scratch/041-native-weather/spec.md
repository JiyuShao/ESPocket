# Weather 原生迁移与紧凑交互

当前图标固定交付、独立退回及窄修复接续见[2026-11-07 独立审查记录](records/2026-11-07-launcher-icon-independent-review.md)。

城市／刷新固定交付、实际暂停搜索失败与窄修复见[2026-11-07 城市复验记录](records/2026-11-07-city-refresh-delivery-review.md)。

详情06和实际System单行导航注入已通过完整17路径独立源码复验；原[导航接线边界](records/2026-11-07-details-navigation-wiring-boundary.md)保留历史范围。

06已[固定d6b88／49e72并完成独立正式源码接纳](records/2026-11-07-details-fixed-delivery.md)；后继与04／09的完整组合、production和设备验收分别保持开放。

当前已[真实交付草稿PR18并固定累计67](records/2026-11-07-pr18-weather-increment.md)，组合独立定向复验通过；旧aead完整gate通过且4skip保留，67自己的完整检查在途，normal production／设备等其余门槛未通过。

Sequence: 041

Status: active
Blocked by: 无设计阻塞；原包核对、迁移、构建与设备验收由 tickets 执行

## Problem Statement

用户反馈现有 Weather 性能不佳，希望参考圆屏天气图片重做简洁交互，并迁移成 Native App。

## Solution

沿用现有 JS Weather App 的天气图标与已有功能，调整信息组织和交互形式；不将“功能简洁点”解释为重新开发城市能力或自动删除现有功能。以真实源包核对功能、资源、许可及可复用数据逻辑，再确定迁移清单。

## User Stories

1. 用户打开天气时，可在参考图式的紧凑圆屏界面查看主要天气信息。
2. 现有天气能力迁移至 Native App，复用原天气图标。

## Implementation Decisions

- 用户已选定 Native App 执行模型，保留共同 System Core 生命周期与导航契约。
- 用户明确天气内容图标可使用现有 JS App 资源；后续补充要求 Calculator 与 Weather 的 Launcher 入口 logo 重绘成现有几何线条风格，见[图标补充决定](records/2026-11-03-launcher-icon-addendum.md)。
- 用户已确认首页／详情分屏，参考 Launcher 的左右滑动、松手提交交互；不加入连续滑页动画，滑动不得误触城市或其他按钮。
- 首页采用参考图式的城市、图标、大温度、最高／最低、湿度和小时预报；既有其他信息移至详情分屏。首页／详情为同一天气浏览任务，按共同 App 导航契约处理，不将翻屏创建为无限 Back 栈。
- 界面跟随 Launcher 的系统明暗主题，原天气图标保留颜色；不新增背景图、阴影或持续动画。
- 点击城市名称承接原城市操作；刷新、缓存、数据字段与城市能力先核对原包，再保持已有语义。原包不存在的能力不凭此前建议新增；发现实际功能删减、数据语义或兼容性变化时明确提交决定。
- 设备替换由对应 ticket 保留旧城市／设置与其他用户数据，核对资源来源与许可；不自动卸载旧包或重写远程 Catalog。

## Testing Decisions

- 当前云 PR checks 按用户决定 `disable-paid-pr-checks-20261029-01` 保持 `user_disabled`、`ci_passed=false`；不启用、不重跑或等待付款额度。本机测试、独立 review、完整组合、适用 production 构建、设备／物理验收及用户最终 merge 保持。见[决定与证据](../039-parallel-delivery/records/2026-10-29-disable-paid-pr-checks.md)。

- 实施后运行 firmware 统一检查；对应 ticket 明确构建、功能、启动与交互性能、物理验收边界。
- 当前源码、独立Host与组合交付见顶部最新records；PR18保持draft，当前67完整检查与适用production仍待，尚无该版本设备或真机性能通过结论。

## Out of Scope

本次不恢复已终止的 005 历史工作，不改变其他 App 的执行模型，不自动授权发布或删除设备旧数据。

## Tickets

- [01 — 原包核对、Native Weather 与紧凑交互](issues/01-native-weather.md)
- [02 — 候选设备验收与迁移核对](issues/02-device-acceptance.md)
- [03 — 原生天气首页跑通](issues/03-native-weather-home.md)
- [04 — 城市选择与刷新闭环](issues/04-city-and-refresh.md)
- [05 — 紧凑小时预报](issues/05-hourly-forecast.md)
- [06 — 天气详情与 Launcher 式翻页](issues/06-weather-details-and-paging.md)
- [07 — 设备迁移与性能验收](issues/07-device-migration-and-performance.md)
- [08 — Calculator Launcher 图标统一](issues/08-calculator-launcher-icon.md)
- [09 — Weather Launcher 图标统一](issues/09-weather-launcher-icon.md)

## Further Notes

- [用户决定与待决问题](records/2026-11-03-design-interview.md)
- [前期网上方案核查](../005-m5-application-ecosystem/records/2026-11-03-lightweight-weather-research.md)
- [共同 App 契约](../../docs/adr/0003-native-and-runtime-share-the-system-core-contract.md)


2026-11-03 执行已开始：08 Calculator图标独立领取并实际原生绑定后进入小型实现；03首页原无阻塞文字仅规范为tracker可读的None，原范围与验收不变。03及后继迁移尚未实现，图标未部署，不提前报告功能／设备结果。接续及资源边界见[执行接续记录](records/2026-11-03-execution-frontier.md)。

- [Weather review provenance correction](records/2026-11-03-weather-review-provenance-correction.md)
- [Weather real review rejection](records/2026-11-03-real-weather-review-rejection.md)
- [2026-11-04 源交付与剩余门槛](records/2026-11-04-source-deliveries-and-remaining-gates.md)：Calculator 源接受并进入草稿 PR14，Weather 累计装配后继进入独立审查；原包溯源、完整组合、production 与设备门槛仍开放。
- [原包恢复与功能映射](records/2026-11-04-original-package-recovered.md)：官方0.2.0下载与历史固定摘要匹配，默认上海、城市搜索／收藏／持久状态、刷新与内存缓存、小时／逐日／AQI及有色PNG已由真实源码核对；许可归属仍未核实，设备数据未读写。

2026-11-04 执行状态：Native Weather首页累计源码已独立审查、定向检查并串入PR14；原图许可来源未证明，城市迁移／完整组合／production／设备门槛继续开放。云CI按用户决定禁用、ci_passed=false；本轮证据见[协调记录](../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md)。

2026-11-07 用户优先级（Tech Lead转交）：“性能问题不要阻塞开发，最后解决”“告诉 main，让 main 加快进度吧”。启动耗时、Loading流畅度、Water／页面帧率和性能比较保留到集中收尾，不作其他已授权独立功能前置；崩溃、死锁、数据完整性及基本功能正确性继续处理，单串口、当前候选、备份／读回／回退门槛保持。Weather04／05／06／09已解除对03整票设备／性能关闭的等待，仅复用已接受的03源码前置；04→05→06共享代码串行，09独立资源任务按容量补位。

2026-11-07 039协作体系已由用户取消／退休；本业务不等待039机制开发、演练、自动接续或整体验收。既有业务源码、失败记录和验收条件保留，继续按实际功能依赖、当前完整检查／production候选、唯一设备数据备份／读回／回退与基本正确性推进。性能优化／测量集中收尾，不阻塞独立功能开发。

2026-11-07 当前67完整检查617ee已正式passed，370tests／4原skip与进程清理核实；已按六交付及实际19条原验收冻结闭环batch7e060，进入当前67首次normal production。PR18保持draft，独立manifest、设备及物理未验条件继续保留；详见[真实PR18接续记录](records/2026-11-07-pr18-weather-increment.md)。

2026-11-07 12:09UTC后继已收取：固定67 normal production4d1e4c与独立phase2候选核验均实际通过，175artifacts及镜像内Weather资源匹配；PR18已通过受支持接口真实转为ready供用户审阅，未合并或晋升main。完整Host370tests／4原skip保留，19原验收与07设备／联网／物理、许可及性能未验项不关闭，云CI禁用／false。factory镜像余134416字节须由后续方案保留容量意识，不擅自改分区；固定0f候选不变。详见[交付与最终回执](records/2026-11-07-pr18-weather-increment.md)。

2026-11-08 合并回执：TL实时只读核实PR18已于2026-11-07T14:01:35Z合并，merge/develop=`dcea769afd44bf3003c190dff3b7411abfc71f46`，其父包含Weather67，tree=`0e835e603c4bff73666bc7881a49d047a2f70185`，与已验67 tree一致。PR18的用户合并阻塞已移除；不重跑相同树的Host／production／manifest检查。设备、联网、物理、许可与性能边界保持未验，云CI仍`user_disabled／ci_passed=false`。详见[PR18合并重算记录](records/2026-11-08-pr18-merged-reconcile.md)。
