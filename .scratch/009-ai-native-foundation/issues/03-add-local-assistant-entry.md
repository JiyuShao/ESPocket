# 03 — 增加本地 Assistant 入口

**What to build:** 由系统控制的 single-turn 本地入口，可将已确认用户目标映射到 brightness semantic Action，不选择 network 或 voice Provider。

**Blocked by:** [02 — 构建 brightness semantic Adapter](02-build-display-brightness-adapter.md)；10-18 分工与最小可信交接公开契约待用户确认，BOOT 接线与采样待核实。

**Status:** needs-triage

- [ ] 直接 brightness goal 可以执行并报告结果。
- [ ] “我看不清”等模糊目标在任何 Action 前请求澄清。
- [ ] 入口持续响应 PWR，且不依赖 model/network。
- [ ] UI 是最小真实产品入口，不预建通用 Overlay framework。

## Comments

2026-10-18：全局入口的目标设计已在 [036](../../036-assistant-system-capabilities/spec.md) 接受，见 [ADR-0023](../../../docs/adr/0023-assistant-uses-dedicated-runtime-key.md)：正常运行时 BOOT 复用为 AI 键，PWR 保留原职责，Quick Settings 备用；不新增顶端按住或底部手势触区。本板 BOOT 接线与采样需在实施前核实，不能直接假定 GPIO0；本票继续持有本地入口实施，不复制另一张验收相同的票。控制面板与音频细节继续由 036 收敛。

2026-10-18 控制规则已接受：已有会话打开控制时暂停语音，关闭不自动开麦；控制提供继续说话、查看历史、结束会话。QS、业务确认或键盘期间 AI 键不抢占、不排队，PWR 原职责保留。具体验收以 [INT-037–039](../../../docs/design/product/03-interaction-model.md) 和 [AIN-025–027](../../../docs/design/product/02-ai-native.md) 为准；语音与 Display 接入依赖 08 的真实 Owner seam，不为本地入口复制 Provider 或音频 Owner。

2026-10-18 分工提案：本票持有全局 Assistant 的本地入口、Shell 交互及呈现绑定，系统会话/Provider 仍由 08 持有，授权/确认由 04 持有。交接行为见[调用契约](../../../docs/development/ai-capability-contract.md#首轮实现分工边界提案)。提案未更改当前 blocker 或授权开放 AI 写入。

2026-10-19：QS、跨页控制与 Chat 绑定源码已接入；本地 attach/detach 不开麦，控制关闭不自动恢复语音。GPIO 接线未核实路径默认禁用，真实 PWR/触摸/键与静音设备门槛仍待独占候选验收。 见[集成记录](../records/2026-10-19-system-capabilities-integration.md)；代码、host、构建和真机分别判定，本票不提前关闭。
