# ADR-0022: Assistant 唤起保留顶端中央触区

- Status: `superseded`
- Superseded by: [ADR-0023](0023-assistant-uses-dedicated-runtime-key.md)
- Recorded: 2026-10-18
- Origin: 036 方案 Q6a，用户对“顶端中央短按住、松手唤起；Quick Settings 备用”明确回复“同意”

## Context

用户要求比下拉 Quick Settings 再点按钮更快捷的全局入口。PWR 双击会延迟单按或先执行 Home/息屏；右上弧段滑入增加与 QS、Edge Back 的方向和起点仲裁。顶端短按住可使用一次连续触摸，但如果只在长按达标时触发 Assistant，底层 App 可能同时收到长按。

## Decision

以正常亮屏页面的顶端中央窄区作为 Assistant 主入口：静止按住达标后提示，Release 才提交唤起。Quick Settings 按钮为备用，两个入口进入同一系统会话与音频准入路径；不改变 PWR、息屏触摸或现有顶部下拉 QS 的职责。

该窄区从 Press 起明确分配给 System/Shell，App 的交互触区避开它。未达标轻点无动作，不在判定结束后向 App 回放触摸。移动取消静止候选，向下达到既有条件仍打开 QS，同一序列只能产生一个系统结果。

本决策部分替代 [ADR-0020](0020-shell-navigation-commits-on-release.md)中“普通 Long Press 归 App”的边界：新增明确的系统保留区例外；该 ADR 的 Release 提交和取消不补交原则继续有效。保留区外仍由原 Owner 处理。精确区域、时长与容差由实际触控验证确定；约 400ms 是方案初值，不是已测响应保证。

## Consequences

- 入口识别必须先保证序列所有权，不能只在现有点击过滤器上增加一个长按 timer。
- 表盘选择长按明确排除该区域；App 布局可绘制至该处，但有效交互触区需要避让。
- 达标提示不开始收音；Release 后依真实 Service/音频状态呈现准备与聆听。已有会话只聚焦，不重复启动。
- 面板收起、息屏会话策略和音频冲突仍由后续产品选择定义，本决定不提前接受它们。

参见 [系统交互模型 INT-023、035–038](../design/product/03-interaction-model.md)及 [036 方案](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F036-assistant-system-capabilities%2F%22)。

## Subsequent decision

[ADR-0023](0023-assistant-uses-dedicated-runtime-key.md) 替代本决策：用户接受 PWR 保留原职责、正常运行时 BOOT 复用为 AI 键，取消顶端按住主入口及其触摸保留区。上文保留原选择理由，不再表示现行入口；ADR-0020 的 Release 提交与取消原则继续有效。
