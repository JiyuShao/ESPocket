# 跨页面系统 Assistant：用户决定与源码核查

日期：2026-10-18。只读核查共享工作区；本文区分用户已决定的范围、现有基础和仍需实现的设计。

## 用户决定

原话：“Q3 我想做成跨页面的系统能力 其他同意”。

- Q1 接受人工操作边界：连接变更含 BLE、恢复出厂、开发者和 Debug 首版人工处理；连接状态被动读取。
- Q2 接受高影响操作首版本机触屏确认。
- Q3 改为跨页面系统 Assistant；替换首轮“跨 App 导航终结当前交互”的建议。
- Q4 接受固定产品策略，首版无用户自定义免确认。
- Q5 接受主题、语言、表盘、Card 个性化范围，固定精灵和喂养延后。

已同步 [产品要求](../../../docs/design/product/02-ai-native.md)、[架构视图](../../../docs/design/architecture/07-ai-native.md)、[GLOSSARY.md](../../../GLOSSARY.md) 与 [ADR-0021](../../../docs/adr/0021-assistant-session-survives-page-navigation.md)。实施仍由 009 对应 ticket 持有，本轮没有 firmware 改动。

## 会话基础与缺口

| 源码 | 核查事实 | 设计含义 |
|---|---|---|
| [Manager header](../../../firmware/managed_components/espressif__brookesia_agent_manager/include/brookesia/agent_manager/manager.hpp)、[implementation](../../../firmware/managed_components/espressif__brookesia_agent_manager/src/manager.cpp) | AgentManager 是 Service singleton，只有一个 active agent；Service start 不等于开始对话；切 agent 会先停旧 Provider | 可复用系统 Service binding；保留现有状态机，不新增 Conversation Owner |
| [Provider Base](../../../firmware/managed_components/espressif__brookesia_agent_manager/src/base.cpp)、[XiaoZhi](../../../firmware/managed_components/espressif__brookesia_agent_xiaozhi/src/agent_xiaozhi.cpp) | Provider 是 Service，持有 chat handle 与 MCP engine；管理采音与输出 source；Suspend 会停 capture/decoder | 页面显隐、收音、会话保留须分开；不能把 Suspend 当作纯 UI 隐藏 |
| [Chat lifecycle](../../../firmware/runtime_apps/ai_chatbot/src/app/chatbot/lifecycle.js) | 当前 App 主动管理 services、Activate/Start/Stop；on_stop 清历史并 Stop Agent，内部设置页也 Suspend | 需要整体迁移 lifecycle binding；不能仅删 Stop 或强留 App 常驻 |
| [Agent helper](../../../firmware/managed_components/espressif__brookesia_service_helper/include/brookesia/service_helper/agent/manager.hpp)、[XiaoZhi chat header](../../../firmware/managed_components/espressif__esp_xiaozhi/include/esp_xiaozhi_chat.h) | 公开文本事件只有 Text / role，不带可信 session/turn 关联；Manager 无历史 replay | 缺少可信身份与重挂载呈现 seam，不能把模型文本当授权 |
| [MCP utilities](../../../firmware/managed_components/espressif__brookesia_mcp_utils/src/mcp_utils.cpp)、[MCP transport](../../../firmware/managed_components/espressif__esp_xiaozhi/src/esp_xiaozhi_mcp.c) | transport 内部有 session_id，但 custom-tool callback 只有参数和注册静态 context | 内部字段不能冒充已经公开的产品来源证明；需 Owner seam 可靠关联 |

Provider restart/switch/disconnect 后旧轮次、未消费确认和迟到 callback 必须失效。产品本地会话代次和授权关联不是第二套远端 Conversation 状态机。Chat 与 Shell 只挂载一份受限会话呈现投影，不各自保留权威状态。

## 入口、屏幕和音频事实

| 源码 | 核查事实 | 约束 |
|---|---|---|
| [system_power.cpp](../../../firmware/components/espocket_system/src/system_power.cpp)、[power_key_monitor.cpp](../../../firmware/components/espocket_system/src/power_key_monitor.cpp) | PWR 短按已有 Home/息屏/唤醒职责，长按留硬件 | 不挪用 PWR；新入口建议放全局 Quick Settings |
| [shell_overlay.cpp](../../../firmware/components/shell_circular/src/shell_overlay.cpp)、[交互模型](../../../docs/design/product/03-interaction-model.md) | 现有层级 QS > 确认 > 键盘 > Loading；不存在 Assistant 专用 Overlay | 新面板须纳入仲裁，普通 Assistant 呈现不能压过业务确认 |
| [system_display.cpp](../../../firmware/components/espocket_system/src/system_display.cpp)、[system_timeout.cpp](../../../firmware/components/espocket_system/src/system_timeout.cpp) | 临时显示源恢复按原身份；自动息屏当前参考前台 App keep_screen_on | 系统会话需要独立产品规则，不能靠 Chat manifest 撑住屏幕 |
| [dataflow_provider.cpp](../../../firmware/managed_components/espressif__brookesia_service_audio/src/dataflow_provider.cpp) | 物理 encoder capture lease 独占，冲突 busy | 不能承诺 Assistant 与录音 App 同时采音 |
| [audio_decoder.cpp](../../../firmware/managed_components/espressif__brookesia_service_audio/src/audio_decoder.cpp) | 切 active source 会停旧 HAL 并清队列 | 不承诺无损抢占及自动恢复播放位置 |
| [audio_playback.cpp](../../../firmware/managed_components/espressif__brookesia_service_audio/src/audio_playback.cpp) | 文件/URL AudioPlayback 与 Agent decoder 输出不完全相同 | 须验证跨路径冲突；没有可直接认定已实现的产品级混音/ducking/焦点策略 |

## 第二轮 frontier

- Q6：建议全局 Quick Settings 入口、Shell 临时面板；导航后转紧凑可见状态继续本轮对话。用户主动收起停止新收音、保留会话；结束会话另有明确操作。详细 Overlay 接线待这些语义接受后设计。
- Q7：建议息屏停止收音与播报，保留内存会话；唤醒不自动开麦。未提交操作不因息屏获得新授权，已提交结果仍由 Owner 核实。确认期限与空闲保留期下一步按该选择收敛。
- Q8：建议一个活动会话和有限内存呈现历史；首版无跨重启历史或长期记忆。单 active agent 是现有基础，并不自动决定历史产品策略。
- Q9：建议首版尊重已有音频/麦克风占用，提示用户释放；不自动停止其他 Owner、混音或承诺恢复位置。资源可用性来自实际 Audio Owner；若缺少可靠查询/准入 seam，保持不可用而非先启动试抢。

风险百分比缺少音频链路和实际设备可读性/声学证据；本轮不臆造“安全音量”阈值。分支未接受前保持待决，不从跨页面系统能力推导息屏收音或无人值守执行。

## 验证

`python3 scripts/docs/check.py --markdown` 通过；未修改架构图或 firmware，本轮不涉及构建、烧录与真机验收。架构视图只保留长期结构，访谈状态与实施依赖保留在本 Effort 和 009/08。
