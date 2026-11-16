# AI 系统能力方案源码基线与首轮访谈

日期：2026-10-18。只读核查当前共享工作区；包含其他任务正在交付的 Settings 变更。本文记录该时点事实，不表示对应能力已经对 Assistant 开放或已经真机验收。

## 既有架构边界

- [GLOSSARY.md](../../../GLOSSARY.md) 是单一术语权威。Owner、Permission、User Intent、Scoped Grant、Exposure Decision、Running Instance 已有定义。
- [ADR-0006](../../../docs/adr/0006-ai-semantic-access-stays-with-real-owners.md)：能力留在真实 Owner，无第二套全局 Manager、状态 registry 或 event bus。
- [ADR-0007](../../../docs/adr/0007-ai-authority-comes-from-user-goals.md)：实际 caller、用户授权、风险、Owner 与 framework 准入求交，提交后结果不确定不盲目重试。
- [ADR-0008](../../../docs/adr/0008-app-ai-capabilities-follow-the-running-instance.md)：App capability 随 Running Instance 失效。
- [ADR-0017](../../../docs/adr/0017-overlay-arbitration-preserves-request-ownership.md)：Core 持有 Dialog 请求生命周期；Shell 负责呈现和输入仲裁，息屏不延长授权期限。

## 已核查源码与缺口

| 来源 | 事实 | 方案影响 |
|---|---|---|
| [semantic_contract.hpp](../../../firmware/components/espocket_semantics/include/espocket/semantic_contract.hpp) | Registration 有身份、风险与生命周期；Permission 为三项交集；Access 尚无具体参数、用户目标证据和确认绑定 | 参数化策略及可信授权关联属于新增设计，不能写成现成能力 |
| [brightness.cpp](../../../firmware/components/espocket_semantics/src/brightness.cpp) | Owner Adapter 执行前复核，写后观察，提交后不确定不重试 | 保留这条纵向链路作为首批模板 |
| [system_display.cpp](../../../firmware/components/espocket_system/src/system_display.cpp) | System 装配 Brightness，目前只准入内部 Shell ProductUi，Assistant 被拒绝 | 不能因已有 Adapter 就声称 AI 可调用 |
| [Core manager.cpp](../../../firmware/managed_components/espressif__brookesia_system_core/src/app/manager.cpp) | Core 生成 Dialog request、排队、完成前移除请求，并在 App 结束清理相关请求 | 复用身份与队列；授权绑定不复制 Dialog manager |
| [shell_message_dialog.cpp](../../../firmware/components/shell_circular/src/shell_message_dialog.cpp)、[shell_overlay.cpp](../../../firmware/components/shell_circular/src/shell_overlay.cpp) | Shell 采集选择后转交 host；GUI 呈现不拥有业务授权 | 策略不放进 Shell |
| [system_settings.cpp](../../../firmware/components/espocket_system/src/system_settings.cpp) | 超时支持 0/15/30/60/120/300，当前取最近值；本地名称超 32 bytes 截断 | AI 新入口须严格校验，不静默纠正或截断；设备名不等于 BLE 广播名 |
| 同一 System 设置实现 | BLE state read 在 unavailable 时会调用 Endpoint start | AI Context 应使用纯快照，不直接复用该 getter |
| 同一 System 设置实现 | reset 清 product、app.settings、Wi-Fi、BLE peers 并关闭 developer；未见此函数清 Card、Watch Face、GUI theme/lang 偏好；过程可部分失败 | 不能承诺“清除所有数据”；首版手动，先确定范围 |
| [Settings lifecycle.ipp](../../../firmware/components/espocket_settings/src/app/lifecycle.ipp)、[services.ipp](../../../firmware/components/espocket_settings/src/service/services.ipp) | Settings 启动应用已保存 Wi-Fi enable 偏好，可触发 Start/Stop；Wi-Fi 页面进入自动 scan | 单纯打开非联网页也可能改变连接；开放 AI 导航前必须整改或隔离副作用 |
| [Settings device.ipp](../../../firmware/components/espocket_settings/src/service/device.ipp)、[services.ipp](../../../firmware/components/espocket_settings/src/service/services.ipp) | 音量/静音错误多为 UI 日志；时区失败可能返回 UI refresh 的结果 | UI helper 返回值不能直接当作语义 Action 执行结果 |
| [language_theme.ipp](../../../firmware/components/espocket_settings/src/i18n/language_theme.ipp) | 先保存偏好，在 Settings 内记 pending 后提示重启 | 真实 Owner 需要独立提供保存值、当前值、待生效事实；不能把 UI 临时变量当权威 |
| [settings_navigation_adapter.cpp](../../../firmware/components/espocket_system/src/settings_navigation_adapter.cpp) | 映射 14 个稳定页面 ID，但只提供页面快照与 Back；没有公开 open_page | 深链是新增 Owner contract，不能直接调私有界面动作；需更新 ADR-0012 的适配范围 |
| [system_navigation.cpp](../../../firmware/components/espocket_system/src/system_navigation.cpp)、[system_lifecycle.cpp](../../../firmware/components/espocket_system/src/system_lifecycle.cpp) | launch_app 成功仅表示请求被接受，之后异步启动 | 导航结果要结合生命周期与页面到达，不能提前报告成功 |
| [Chat lifecycle.js](../../../firmware/runtime_apps/ai_chatbot/src/app/chatbot/lifecycle.js) | on_stop 停 Agent、清历史、停服务、失效操作 epoch | 跨 App 后不依赖原 JS callback；持续语音对话需要单独的现有会话生命周期方案 |
| [shell_watch_face.cpp](../../../firmware/components/shell_circular/src/shell_watch_face.cpp) | 现有 step/confirm 选择与保存；缺少稳定 ID 的绝对选择 Action | 增加真实语义 select(id)，不用模拟手势 |
| [system_cards.cpp](../../../firmware/components/espocket_system/src/system_cards.cpp) | configure_cards 已校验、持久化再发布 | 可建立专用 Adapter；表盘/Card 不在当前 Settings 页面内 |

## 现有工作归属

- [009/03](../../009-ai-native-foundation/issues/03-add-local-assistant-entry.md)、[009/04](../../009-ai-native-foundation/issues/04-enforce-user-goal-authorization.md)、[009/05](../../009-ai-native-foundation/issues/05-verify-cancellation-and-result-semantics.md) 已持有本地入口、授权和取消结果；本 Effort 不复制这些实施任务。
- [009/08](../../009-ai-native-foundation/issues/08-connect-a-voice-provider.md) 继续持有 Agent Manager / XiaoZhi、会话、音频和工具映射；不得新建第二个 Conversation Owner。
- [035](../../035-035-product-settings-app/spec.md) 为当前产品 Settings 交付；构建与真机结果按其 ticket 判断。
- [030](../../030-esp-claw-integration-research/spec.md) 是研究，不代表选择 ESP-Claw 为依赖。

## 首轮 frontier

Q1 建议首版连接变更（含 BLE）、恢复出厂、开发者与 Debug 由用户在页面操作；连接状态仅被动读取。

Q2 建议高影响操作只接受绑定具体请求的本机触屏确认；普通设置仍由当次可信目标授权，不额外弹窗。

Q3 建议跨 App 导航终结当前聊天交互，由 System / Shell 提示到达或失败；不隐式让 Chat 常驻。

Q4 建议执行策略随产品发布，首版无用户自定义免确认规则；保留以后受约束扩展的可能。

Q5 建议个性化包含主题、语言、表盘与 Card；固定精灵与喂养延后。

这些是待用户回答的建议。后续风险阈值、确认期限、页白名单、Card 修改粒度和具体交互依赖上述回答，尚未定案。没有新增已接受 ADR 或 glossary 术语。

## 文档验证

`python3 scripts/docs/check.py --markdown` 通过（453 个 Markdown 文件）。本轮仅新增 036 的 Spec、设计 ticket、源码记录，并由脚手架向 Effort 索引追加 036；未修改 firmware。共享工作区其他任务的已有改动不作为本轮交付。
