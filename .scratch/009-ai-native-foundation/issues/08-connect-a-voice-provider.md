# 08 — 单列 Agent Manager 与 XiaoZhi 接入

**What to build:** 独立设计并验证 Brookesia Agent Manager 与 XiaoZhi Provider 接入同一 Assistant 和 authorization path，保持现有 Conversation、Owner 与授权边界。

**Blocked by:** [05 本地 Assistant 语义](05-verify-cancellation-and-result-semantics.md)；已锁定 Provider dependency；[004/04 playback-only Audio](../../004-m4-device-capabilities/issues/04-adopt-playback-only-audio.md)。

**Status:** needs-info

- [ ] Provider dependency 与 API 存在于锁定 Platform Baseline。
- [ ] Voice input 映射到现有 User Intent 与 Action contract。
- [ ] Audio、cancellation 与 PWR 行为通过 hardware acceptance。
- [ ] 不引入第二套 capability registry、permission system 或 Conversation Owner。

## Comments

2026-10-04：用户要求 Agent Manager / XiaoZhi 单列。继续由本票持有依赖、会话/音频/MCP 映射及准入设计；不混入 019 的 Files、手机配网和开发诊断计划。本轮只登记归属，不选择模型或新增实施授权，独立完整设计仍待本票收敛。

2026-10-18：用户在 [036](../../036-assistant-system-capabilities/spec.md) 明确选择跨页面系统 Assistant，见 [ADR-0021](../../../docs/adr/0021-assistant-session-survives-page-navigation.md)。本票继续持有既有 AgentManager / Provider 的会话接入与 Chat view 解绑设计；不得由 Chat 停止隐式结束系统会话，不建立第二个 Conversation Owner。全局入口、息屏及音频冲突行为仍由 036 访谈收敛，本次仅同步设计依赖，不表示 firmware 已实施。

2026-10-18 后续：用户选择底部紧凑语音状态、AI Agent 音频优先和最近 x 个会话历史。接入设计需补真实 Owner 暂停/释放/有条件恢复音频 seam，以及系统会话归档与 Provider 连接身份的可靠关联；现有历史查看不等于可恢复旧云端会话。数量、跨重启持久性和继续方式仍由 036 收敛，不新增第二个 Conversation Owner 或借 SetVolume 实现全局临时降音。

2026-10-18 历史范围收敛：用户接受默认最近 10 个会话跨重启保存、按历史文字继续聊天和息屏暂停/唤醒主动恢复。Provider 文字上下文接入、原会话连接身份区分和旧授权不恢复作为本票接入设计条件；底部交互入口仍由 036 的 Q6c 选择。

2026-10-18 入口收敛：用户接受 [ADR-0023](../../../docs/adr/0023-assistant-uses-dedicated-runtime-key.md) 双键分工，AI 键接入同一系统会话与音频准入路径；已有会话打开其控制，不创建第二会话或重复工具请求。胶囊只作状态反馈，顶端按住与底部手势候选已替代。控制期间的语音暂停、更高输入层仲裁及交谈时自动息屏继续由 036 的 Q10–Q12 收敛；本票不直接监听 GPIO 或持有第二套入口状态机。

2026-10-18 控制规则收敛：用户接受 Q10–Q12，见 [AIN-025–027](../../../docs/design/product/02-ai-native.md)。本票接入需验证控制打开时真实停止收音/播报并释放音频、关闭不重开麦、明确继续重新准入、迟到事件隔离；实际语音临时抑制自动息屏，无输入退出或异常释放后撤销抑制，思考/工具等待不持有常亮资格，PWR 随时可息屏。具体无输入时限、历史字节预算、上下文接入与可信 session/turn/call seam 均作为实施前置，不假设当前 Provider 已提供；历史逻辑会话保留不要求协议连接永久驻留。

2026-10-18 契约提案：参考 [系统能力调用契约](../../../docs/development/ai-capability-contract.md)，仅在 Provider seam 转换白名单 schema 与具体 Owner 类型；可信 session/轮次/连接代次/内部 request 由接入建立，tool-call ID 不作为授权或断电去重凭据。确认和长操作以异步进度/结果映射，不能同步阻塞 GUI 等待或把 accepted 当成功；外部 schema 不接受 Caller、Permission、confirmed。资源和在途请求有界，不复制全局 registry 或 Owner 状态。

2026-10-18 分工提案：本票持有全局 Assistant 的系统会话接入、Provider 协议边缘、音频及有界历史；接收功能执行路径的真实进度/结果，不自行决定 Permission。见[调用契约](../../../docs/development/ai-capability-contract.md#首轮实现分工边界提案)。边界接受后将依赖 05 的范围细化到真实工具联调，先允许用替身独立验证会话与跨页；真实 Provider 选择/锁定及音频硬件前置保留，当前 blocker 未变。

2026-10-19：复用锁定 AgentManager/XiaoZhi MCP callback 接入、不可复用 registration Context、文本订阅代次与最近 10 个会话的有界归档；语音启动采用真实 Audio 非抢占 reservation，拒绝繁忙而不 Stop 原播放。普通 End 异步，完整 System teardown 等待 worker 退出；云端 tools、语音暂停/释放、历史上下文继续与声学仍未由 host 证明。 见[集成记录](../records/2026-10-19-system-capabilities-integration.md)；代码、host、构建和真机分别判定，本票不提前关闭。
