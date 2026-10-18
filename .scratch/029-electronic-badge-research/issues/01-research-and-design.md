# 01 — 开源调研与设计草案

**Status:** resolved
**Blocked by:** None.

## What to build

在只读核查基础上形成 ESP32 电子吧唧项目对比和 ESPocket App 设计建议，遵守用户“先给设计，先不要动代码”的范围。

## Acceptance Criteria

- [x] 查找相关开源仓库，以作者 README、固定源码与许可作为主要证据。
- [x] 对比圆屏展示、BLE/USB/HTTP 导入、手机客户端和动图处理，明确未完成或未核验部分。
- [x] 核查 ESPocket 已有能力与真实接口缺口，不覆盖当前 028 与 firmware 未提交改动。
- [x] 提供板端页面、手机编辑流程、首版及后续建议；暂定假设与未确认选择明确标注。
- [x] 运行 Markdown 检查并记录结果。
- [x] 根据用户后续反馈统一展示与互动，以作品状态和事件规则更新设计，并区分状态与动画帧。

## Resolution

调研与设计见[同日记录](../records/2026-10-17-electronic-badge-research.md)。推荐重点参考 `btls4258/electronic-badge` 的手机/BLE 导入链路与 `nbtca/CABadge` 的展示/壁纸库设计，动画参考 `Glebka/esp32-animated-badge`；结论不等于任何仓库已在本板验收。仅交付设计，实施尚未开始。

验证：`python3 scripts/docs/check.py --markdown` 通过，共检查 386 个 Markdown 文件。本次没有运行 firmware 构建或设备测试。

## Comments

2026-10-17：用户明确希望展示与互动采用同一种体验，并提出“一个状态则不切换，互动通过多个状态表达”。草案已改为作品 → 状态 → 事件切换规则，单状态静图、多状态静图和后续状态内动画共享结构；轻点交给角色、长按打开管理，解决旧草案轻点工具栏与角色回应冲突。仅更新设计文档。
