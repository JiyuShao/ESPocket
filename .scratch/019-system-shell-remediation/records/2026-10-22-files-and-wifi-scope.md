# 2026-10-22 Files 与 Wi-Fi 设置范围调整

## 用户决定

用户在任务盘点后的侧聊明确“完整 Files 文件管理器直接不需要做了”，并在讨论手机配网后置、现有 Wi-Fi 页面优化的区别后要求“改原票吧，还有设置不是打算重写了？”。本次授权为原票及相关范围说明的本地文档更新。

- [019/11](../issues/11-design-files-integration.md) 转 `wontfix`：取消完整文件管理器，不再索取目录保护与专用导航例外决定。历史未完成条件保留，已有 Storage、包信任和 FileAccessPolicy 不作代码删除。
- [019/14](../issues/14-design-phone-wifi-provisioning.md) 保留 `needs-info` 并明确后置：手机连接设备热点、网页配网的产品增量暂不派工，恢复时再确认范围与策略。当前不等待用户补答触发、取消或旧网络恢复问题。
- 现有 Wi-Fi 页面的圆屏样式、网络与连接状态、密码输入及错误提示优化，应沿用产品 Settings；具体增量按实际缺口确定，不能作为手机配网实现或验收的替代。

## Settings 当前归属

[035/01](../../035-035-product-settings-app/issues/01-product-settings-app.md) 已记录产品自有 Settings 组件的源码交付；当前 [组件说明](../../../firmware/components/espocket_settings/README.md) 确认它基于锁定的 ESP-Brookesia Settings 0.8.3 改造，通过 ProductSettingsBridge 接入 System，产品固件使用该组件。

因此后续页面优化在现有产品组件上推进，不回到生成的 managed_components，也不另起完整重写。[035/03](../../035-035-product-settings-app/issues/03-settings-long-text-layout.md) 已持有长文本和标题布局交付，[035/02](../../035-035-product-settings-app/issues/02-unified-build-device-acceptance.md) 持有统一构建与设备验收。新增 Wi-Fi 页面优化不追加入既有固定交付或已验条件；需要实施时先核对实际缺口和任务边界。

## 执行与证据边界

本次只修改原票、019 范围及相应产品／架构／接口说明，不启动业务执行或修改运行账本，不合并 PR、不操作设备。取消或后置均不表示旧验收通过；Settings 已有源码交付与未完成的物理验收分别保留。

## 扩展模块提示取消

同日用户明确“019/15 扩展模块提示 不需要”。[019/15](../issues/15-design-expansion-notifications.md) 转 `wontfix`，不再安排该功能的依赖升级、接口扩展、提示实现或支持硬件验收。同步路线图、产品与接口说明；原始未完成条件继续保留，不据取消决定宣称硬件能力或验收通过。
