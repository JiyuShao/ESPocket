# 启动政策：Runtime 总时限与 Settings 准备态已批准

用户已分别明确批准两个具体方案，均进入实现与验证，不再等待同一决定。GUI私有读取／解析修复与Chat已批准接口保持各自交付及验收边界。

## Runtime 共享总时限

决定编号：`accept-runtime-startup-shared-deadline-20261103-01`。用户答复“同意，按方案实现并验证回收”，批准[共享启动总时限方案](2026-11-03-runtime-startup-deadline-proposal.md)。初始GUI准备后、第一次Runtime启动／入口执行前建立唯一截止D，入口、on_start、嵌套调用、Promise及本次失败的JS回滚共用D，不在清理时重置。超时本次失败、不自动重试、撤销旧实例提交资格，用可信C++原因状态识别。JS finally／on_stop可被截断或跳过；真实Owner必须独立回收服务引用、异步结果、GUI、旧实例等，无法核实的外部副作用保留UNKNOWN。

阈值须由目标设备测量确定，既有100／200ms只属Host实验；不承诺同步native／GUI／C++provider收尾受D约束，不扩展为任意线程迁移或输入取消API。原PWR识别至Watch Face250ms、各场景三次、顶部下拉及物理门槛保持。后继为共享D真实入口红绿、锁定维护补丁与生命周期／失败回归、独立审查、正式源／组合、新production及设备自动验证，人工体验单列。

## Settings 准备态

决定编号：`accept-settings-startup-preparing-20261103-01`。用户答复“同意，按准备态方案实现”，批准[Settings准备态方案](2026-11-03-settings-startup-preparing-proposal.md)。页面先显示准备中，沿现有Storage异步读取；当前Owner接收成功后才开放依赖操作，不将默认值当已读值或覆盖存储。失败／超时提示重试或退出，PWR／顶部下拉可用；退出、卸载、重启先撤销提交资格，迟到结果不更新新实例。保持导航事实源、schema和旧公开API，不新增通用线程。

Core可在偏好未齐时把此Settings实例视为Running，应用内部仍在准备。实现须有生命周期／失败／竞态回归、独立审查、正式源／组合、production及目标设备验证；原250ms和人工验收不提前通过。

两决定补齐原票[023/04](../issues/04-phased-app-start.md)的具体内部前置，不恢复005等用户退役的长期任务。本记录是批准及后继，不表示源码已实现或资源回收已验证。
