# 02 — 主要功能缺项补拍

Sequence: 02

**Status:** wontfix

**Blocked by:** 设备验收会话 01a114fb-f84e-7ae0-88a7-c2f345cd9ef8 释放串口；AI Chatbot 自动启动 Agent 与当前静音验收约束的兼容方式待确认

## Scope

补齐现有截图中缺少的 App Store、AI Chatbot、左右 Card、星球浏览和两个 Hello Reference App 根页面。黑白样式更新后，详细设置页与系统 Overlay 也需要相应版本画面。

## Acceptance Criteria

- [ ] 引用会话结束设备操作后再连接串口，不在测试进程之间的空隙抢占设备。
- [x] 取得并展示黑白样式的 App Store、Native Hello 与 Runtime Hello。
- [ ] 采集 Battery Card、Brightness Card、Earth viewer。
- [ ] 补齐新版详细设置页与系统 Overlay。
- [ ] 明确 AI Chatbot 的联网与音频约束后取得真实画面，不用伪造截图补位。
- [ ] 更新双语图集、来源记录和缺项说明，再运行 Markdown 与图像检查。
- [ ] 保留设备设置；最终回到 Home，不刷写固件、重置、配对或播放音频。

## Progress

补拍工具已在本地 `build/readme-gallery-20261018/capture_missing.py` 准备，包含串口占用检查、镜像身份握手、截图 cache 释放及 Home 恢复。工具尚未运行，不构成设备采集或验收证据。已有 41 张截图的交付不依赖该工具。图集明确标注 App Store、AI Chatbot、左右 Card 和星球浏览尚缺截图。

2026-10-18 后续：用户要求按引用会话的新样式重新生成。[03](03-monochrome-gallery-refresh.md) 已从该会话真实设备 artifact 取得 App Store、Native Hello 与 Runtime Hello，加入两份 README。它们来自黑白样式候选 `61831bd6f`；Store 是加载完成后的导航观察，不是启动延迟通过证据。剩余项目继续开放。原补拍工具使用旧版环形坐标，后续若要运行须先更新为六宫格坐标并重新核对当前镜像身份，不得直接执行旧脚本。

### 2026-11-02 用户作废决定

用户明确决定：双语 README 图集剩余补拍需求作废；已完成文档和许可证交付保留。 未完成验收不再执行；原有历史记录保留，不能据此声称功能已实现或通过。
