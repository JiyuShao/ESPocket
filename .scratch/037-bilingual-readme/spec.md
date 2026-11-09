# 中英文 README 与分类界面图集

Sequence: 037

Status: resolved
Blocked by: 02 的剩余补拍等待设备验收会话释放串口

## Problem Statement

项目缺少英文优先的中英文公开入口，原预览仅三张截图，无法看出表盘、系统设置、Runtime、游戏和系统控件的覆盖范围。第三方软件、字体、表盘和角色素材也需要明确来源与许可边界。

## Solution

提供相互链接的英文 README 与中文 README，按功能分类组织真实设备画面，并将 Chronos 目录和四张表盘的原始分享页直接放在图集及第三方说明中。详细依赖与素材边界由根目录 THIRD_PARTY_NOTICES.md 持有。

## User Stories

1. 新读者能用英文或中文找到项目定位、主要界面、构建入口和开发文档。
2. 读者能从每张静态表盘追溯 Chronos 分享页，并区分来源致谢与再发行许可。
3. 维护者能区分已有设备截图、缺项和真机验收结果，避免将菜单或 Launcher 入口当成功能完成证据。

## Implementation Decisions

- README.md 为英文主入口，README_CN.md 为中文对应入口，命令保持一致。
- 使用设备渲染帧；只裁去圆形屏幕外区域并遮盖私人网络名称，不制作假 UI。
- 按 Home Space、表盘、陪伴交互、设置、游戏、工具和系统控件分类；八角色和额外设置以可展开区域呈现。
- 不抢占引用会话的串口，不为截图刷新固件或修改资源。

## Testing Decisions

- 文档修改运行 `python3 scripts/docs/check.py --markdown`。
- 检查两种语言的图片序列、来源链接和构建命令一致；所有图像为 466×466，记录原始文件来源。
- 用浏览器检查桌面和手机宽度的本地图集预览；该预览不等同 GitHub 服务端截图。

## Out of Scope

不改变 firmware 行为，不删除现有素材，不作出再发行已获授权的结论，不公开发布或提交代码。

## Tickets

1. [双语入口、来源与分类图集](issues/01-readme-and-gallery.md)
2. [主要功能缺项补拍](issues/02-remaining-captures.md)
3. [黑白系统样式图集更新](issues/03-monochrome-gallery-refresh.md)
4. [收录第三方许可证与版权声明](issues/04-third-party-license-bundle.md)

## Further Notes

- [图集整理与检查记录](records/2026-10-18-readme-gallery.md)
- [黑白样式图集刷新记录](records/2026-10-18-monochrome-gallery-refresh.md)
- [第三方许可证收录记录](records/2026-10-18-third-party-license-bundle.md)
- [README](../../README.md)、[中文 README](../../README_CN.md)、[第三方说明](../../THIRD_PARTY_NOTICES.md)
- [宝可梦素材核查](../031-chronos-dials-research/records/2026-10-18-pokemon-ip-review.md)

### 2026-11-02 用户作废决定

记录：[用户作废记录](../037-bilingual-readme/records/2026-11-02-user-scope-retirement.md)

用户明确决定：双语 README 图集剩余补拍需求作废；已完成文档和许可证交付保留。 该状态是范围终止记录，不表示未完成条件已通过。
