# 03 — 增加本地 Assistant 入口

**What to build:** 由系统控制的 single-turn 本地入口，可将已确认用户目标映射到 brightness semantic Action，不选择 network 或 voice Provider。

**Blocked by:** [02 — 构建 brightness semantic Adapter](02-build-display-brightness-adapter.md)；10-18 分工与最小可信交接公开契约待用户确认，BOOT 接线与采样待核实。

**Status:** needs-triage

- [ ] 直接 brightness goal 可以执行并报告结果。
- [ ] “我看不清”等模糊目标在任何 Action 前请求澄清。
- [ ] 入口持续响应 PWR，且不依赖 model/network。
- [ ] UI 是最小真实产品入口，不预建通用 Overlay framework。

## Comments

2026-11-02：02 已 resolved，本轮将短文本前置规范为原票链接；接口分工提案、BOOT 实证和 AI 写入准入仍按下述原决定保留。依赖格式修正不授权固件入口实施。前沿复核见[本轮记录](../../039-parallel-delivery/records/2026-11-02-execution-frontier-and-device-diagnostics.md)。

2026-10-18：全局入口的目标设计已在 [036](../../036-assistant-system-capabilities/spec.md) 接受，见 [ADR-0023](../../../docs/adr/0023-assistant-uses-dedicated-runtime-key.md)：正常运行时 BOOT 复用为 AI 键，PWR 保留原职责，Quick Settings 备用；不新增顶端按住或底部手势触区。本板 BOOT 接线与采样需在实施前核实，不能直接假定 GPIO0；本票继续持有本地入口实施，不复制另一张验收相同的票。控制面板与音频细节继续由 036 收敛。

2026-10-18 控制规则已接受：已有会话打开控制时暂停语音，关闭不自动开麦；控制提供继续说话、查看历史、结束会话。QS、业务确认或键盘期间 AI 键不抢占、不排队，PWR 原职责保留。具体验收以 [INT-037–039](../../../docs/design/product/03-interaction-model.md) 和 [AIN-025–027](../../../docs/design/product/02-ai-native.md) 为准；语音与 Display 接入依赖 08 的真实 Owner seam，不为本地入口复制 Provider 或音频 Owner。

2026-10-18 分工提案：本票持有全局 Assistant 的本地入口、Shell 交互及呈现绑定，系统会话/Provider 仍由 08 持有，授权/确认由 04 持有。交接行为见[调用契约](../../../docs/development/ai-capability-contract.md#首轮实现分工边界提案)。提案未更改当前 blocker 或授权开放 AI 写入。

### 2026-11-02 用户暂缓决定

用户明确暂缓该 Assistant 范围。该票移出当前派工，不代表已实现或已验收；未来重新启用时恢复具体 triage。

### 2026-11-09 当前契约边界

本票只处理查询亮度与设置绝对亮度：整数百分比，越界拒绝；查询失败返回 `Unavailable` 且不读缓存；设置后必须读回 `requested`、`effective`、`observed`，无法确认返回 `Uncertain`。Display Service 是唯一亮度 Owner，不新增 Assistant state 或 HAL 直连。06/07 仍暂停。

### 2026-11-10 统一 Owner 语义决定

按[统一 Owner 语义决定](../records/2026-11-10-unified-owner-semantics-decision.md)，本票的 Assistant 只是调用方；System 只做系统准入和一次性请求关联，Invocation 由 Display Service Owner 执行。BOOT source mapping 仍是实现前置证据，当前 `needs-triage` 不变；不派发设备、Provider、Native/Runtime capability 或 remote write。
