# ADR-0017: Shell 仲裁 Overlay 输入，Core 保持请求所有权

- Status: `accepted`
- Recorded: 2026-10-04
- Origin: System Super 参考审计访谈，用户接受 Q6–Q8 推荐

## Context

键盘、确认弹窗与 Loading 可同时存在，按 GUI 对象创建顺序决定输入会让更新改变前后关系。为解决此问题复制 Core 请求队列或暂停真实请求期限，会引入第二份生命周期事实，并可能在息屏后恢复已经失效的请求。

## Decision

2026-10-08 用户要求所有页面／场景可下拉 Quick Settings，重新打开本决策的呈现优先级：Quick Settings 作为用户主动打开的临时系统覆盖优先显示；其余情况下确认弹窗优先，键盘可暂停输入并保留草稿，Loading 优先级最低。Core 继续持有请求身份、Dialog 队列与完成/失效事实，Shell 不新增请求队列或通用 Overlay 生命周期管理器。

同一处理周期中的 PWR 优先于未提交选择；已提交结果仍由真实 Owner 核实。息屏只暂停提示自动关闭的呈现计时，不暂停操作期限、授权或 Owner 生命周期。收起 Quick Settings 或唤醒后，恢复键盘或提示前检查原请求仍有效；临时覆盖不延长任何原请求期限。

## Consequences

- 键盘期间 Back 是取消输入，不改变底层 App 页面栈。
- GUI 更新、暂停与恢复不能改变 Owner/request identity，也不能授予 Permission。
- 系统提示不被等同为前台 App 请求；Home 后可保留，PWR 保持已有导航/显示语义。
- 实际用户行为要求由 [系统交互模型](../design/product/03-interaction-model.md) 持有；审计决定见 [018](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F018-system-super-reference-audit%2F%22)，实现与验收由 [019](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F019-system-shell-remediation%2F%22) 的后续工作定义。
