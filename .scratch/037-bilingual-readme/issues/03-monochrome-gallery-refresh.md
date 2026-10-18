# 03 — 黑白系统样式图集更新

**What to build:** 按用户引用会话已部署的黑白系统样式，重新生成中英文 README 图集与操作说明。

**Status:** resolved

**Blocked by:** 无；使用引用会话已有设备截图，不连接其正在使用的串口。

## Acceptance Criteria

- [x] 读取引用会话，核对新版 Launcher、Quick Settings 与表盘选择的实际交付。
- [x] 用已部署候选的设备帧替换旧版主界面、App 与静态表盘截图。
- [x] 补入已存在的 App Store、Native Hello 与 Runtime Hello 真实截图。
- [x] 更新中英文六宫格、底部分页和控制中心的描述。
- [x] 保留 Chronos 独立来源链接与第三方许可边界。
- [x] 撤下尚无新版截图的旧配色设置详情与 Overlay；保留陪伴样例并注明较早版本。
- [x] 双语图片、命令、来源及像素检查通过；本地桌面和手机宽度预览通过。

## Resolution

当前两份 README 共用 35 张截图。替换 19 张、新增 6 张，撤下 12 张旧配色详情与 Overlay；保留 10 张较早陪伴交互／角色画面。新版主图和八个 App 来自已验收 `77f910e7c`；Store 与两个 Hello 来自同系列黑白样式 `61831bd6f`，不冒充最新候选重新采集。来源摘要、检查与边界见[刷新记录](../records/2026-10-18-monochrome-gallery-refresh.md)。本轮不操作设备，不改变 firmware 或第三方许可结论；剩余补拍继续由 [02](02-remaining-captures.md) 持有。
