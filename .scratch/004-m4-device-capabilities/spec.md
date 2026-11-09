# Device Capabilities

Sequence: 004

Status: resolved
Blocked by: [003/02 Runtime lifecycle 与共存](../003-m3-runtime-app/issues/02-prove-runtime-lifecycle-coexistence.md)（已完成）；剩余依赖见各 ticket。
Historical basis: 2026-09-29 根据已完成工作与未关闭的 M4 gate 重建；已接受结果属于历史，未解决 gate 保持当前状态。

## Problem Statement

ESPocket 需要在圆形目标设备上提供官方 Settings 与真实设备 capability，同时不复制上游 App，也不启用超出产品边界的硬件功能。

## Solution

通过 Brookesia 集成官方 Settings 与必需 Service，提供产品 keyboard seam，验证可用硬件 capability，并让尚不受支持的 playback-only Audio 保持 fail closed。

## User Stories

1. 作为用户，我希望 Settings 页面能在圆形屏幕上正常工作。
2. 作为用户，我希望 Wi-Fi、brightness、time、battery 与 device information 反映真实状态。
3. 作为 Settings App，我希望系统 keyboard 具备正确 masking 与 completion 语义。
4. 作为 product owner，我希望提供 playback-only Audio，同时不静默启用 recording。
5. 作为测试者，我希望每项未验证 capability 都明确保持开放。

## Implementation Decisions

- 复用官方 Settings 与 Audio component，不 patch managed component。
- ESPocket System 持有 keyboard provider；Circular Shell 持有其 transient Overlay。
- Wi-Fi 初始化必须满足目标设备真实 buffer 与 NVS 行为。
- Audio 原先因官方接口不支持 playback-only composition 而 blocked；2026-10-03 根据 ADR-0016 采用受维护的 HAL 修复，实际验收见 04。默认 production 配置的合入不由候选验收自动完成。
- 获得真机检查前，Storage 与 Developer 保持开放。

## Testing Decisions

- 区分 host build/static evidence 与真机语义。
- 验证官方资源与 clean staging。
- 验证 Settings layout、capability page、keyboard behavior、Wi-Fi reconnect 与 SNTP。
- Sound/Volume 以真实播放、音量变化和退出停止验收，不以构建或 volume 日志代替听感。

## Out of Scope

私有 Settings 实现、私有 Audio framework、启用 recorder，以及对未测试 Storage/Developer 行为作出结论。

## Tickets

- [01 — 在圆形目标设备集成官方 Settings](issues/01-integrate-official-settings.md)
- [02 — 证明 keyboard、Wi-Fi 与 status capability](issues/02-prove-keyboard-wifi-and-status.md)
- [03 — 验证 Storage 与 Developer control](issues/03-verify-storage-and-developer.md)
- [04 — 采用官方 playback-only Audio path](issues/04-adopt-playback-only-audio.md)
- [05 — 修复官方 Settings 控件渲染](issues/05-fix-settings-controls-rendering.md)
- [06 — 系统确认弹窗](issues/06-support-settings-message-dialog.md)
- [07 — 修复 playback 退出时重复关闭 I2S](issues/07-fix-audio-playback-teardown.md)
- [08 — 修复 Settings 亮度滑块卡死](issues/08-fix-settings-brightness-freeze.md)
- [09 — 核对并统一产品主题消费](issues/09-unify-product-theme-consumption.md)
- [10 — Home Space 主题与紧凑弹窗](issues/10-refine-shell-theme-and-dialog-layout.md)

## 已接受结果

| Gate | Result |
|---|---|
| Official Settings integration | Settings 0.8.3 与 Audio service 0.8.2 解析、构建和 staging 通过 |
| Hardware UI | Settings 466×466 smoke、Wi-Fi、Brightness、Time、Battery、Device info 与 Home 通过 |
| Keyboard | Host build、一次 matching open/close 与项目所有者确认的屏上语义通过 |
| Wi-Fi/SNTP | 10 个静态 RX buffer、保留 NVS reconnect 与 SNTP 同步有脱敏真机证据 |
| Framework boundary | 未复制 Settings/Audio framework，未修改 `managed_components/` |

## 剩余工作与完成条件

[04 playback-only Audio](issues/04-adopt-playback-only-audio.md) 的受维护候选验收已完成；默认 production 配置尚未合入。[03 Storage/Developer 真机检查](issues/03-verify-storage-and-developer.md) 已完成；剩余检查由 06 系统确认弹窗和 07 playback teardown 承接；不重做已经接受的 Settings、keyboard、Wi-Fi 与 status 工作。

## 记录

- [2026-09-28-acceptance-report](records/2026-09-28-acceptance-report.md)

后续实际缺陷由 06 系统确认弹窗与 07 playback teardown 承接；04 的候选物理验收已经通过，整个 Effort 仍保持开放。

2026-10-03：用户在后续检查发现 Settings 亮度卡死与官方 App 白色主题，新增 08/09 独立缺陷；不改写此前 Sound/Storage/Debug 的已接受范围。

2026-10-03：06 系统确认弹窗、09 产品主题与 011 返回字形已通过当前修正版验收；当前剩余工作由 07 playback teardown 与 08 亮度卡死独立承接。

2026-10-03 后续反馈：弹窗布局和浅色按钮仍需改进，Home Space 需要适配 Light；由 10 承接，不把此前深色 App 验收扩展为整个系统已验收。08 新增“主题选择 → 取消 → 拖亮度”的实际失败序列。

2026-10-03 亮度最小化回归：08 已定位同一 LCD SPI IO 的背光/刷屏并发，Display 候选补丁完成构建与 100 次自动滑块/Back/Home 回归；当前仅待一次有限实体触摸观察，不重复主题循环。

2026-10-03 实体验收：用户确认 e15f52712 亮度修正版正常，08 关闭。当前后续工作为 07 Audio teardown、10 Home Space 浅色/弹窗视觉与 Runtime Card 新包验收，以及受维护候选进入默认 production 的独立合入门槛；不重复此前已通过的硬件检查。

2026-10-04 收尾：07 I2S teardown 的真实 Owner 修复与两轮 Play/Home/replay 自动门槛通过，10 紧凑弹窗及部署后的 Runtime Card 有限视觉门槛通过，均关闭。用户授权的默认 production 组合已完整构建、准确组件/配置校验及普通 App 回归通过；收尾与普通镜像恢复见 [默认构建记录](records/2026-10-03-production-followup.md)。017 主题变量迁移由另一聊天独立持有，未纳入此次产物，不据此关闭其他 Effort 或正式签名发布门槛。

### 2026-11-02 用户完成决定

用户确认早期设备能力回溯已完成，后续不再继续；既有历史验收和证据保留。 Spec 进入 resolved 终态；未完成票不再派工。记录：[用户完成决定](records/2026-11-02-user-completion-decision.md).
