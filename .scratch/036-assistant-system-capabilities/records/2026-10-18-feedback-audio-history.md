# 底部反馈、AI 音频优先与最近会话历史

日期：2026-10-18。用户原话：“Q6b 说话的放到下面，与 loading 类似的效果，Q9 优先 ai Agent，其他音量可以减少或者直接暂停都可，Q8 会话与历史可以都保留，保留最近 x 个会话历史就行”。本轮为设计变更，未实施 firmware。

## 已确定与待决

- 已确定底部紧凑状态，不推断用户已接受原 Q6b 的收起/暂停细节；控制方式继续 Q6c。
- 已确定 AI Agent 优先，用户允许暂停其他音频；方案选择首版暂停，而非修改全局音量。恢复只针对本次暂停且仍有效的原播放。
- 已确定保留最近 x 个会话及历史；默认数量、跨重启持久性、查看旧会话后是否继续仍待 Q8a/Q8b。
- Q7 息屏未作答，不能视为同意。

长期已定方向同步 [AI 产品契约 AIN-020–022](../../../docs/design/product/02-ai-native.md)、[底部反馈 FBK-008](../../../docs/design/product/10-system-feedback.md)和 [架构视图](../../../docs/design/architecture/07-ai-native.md)。未定分支保留在 [Spec](../spec.md)。

## 音频证据

| 源码 | 核查结论 | 方案影响 |
|---|---|---|
| [AudioPlayback](../../../firmware/managed_components/espressif__brookesia_service_audio/src/audio_playback.cpp) | 有 Pause/Resume，暂停同时挂起播放列表定时任务；公开接口缺可直接作为系统恢复凭据的播放身份/版本 | 可做暂停路线；需 Owner 内新增本次暂停与恢复资格契约，不能无条件 Resume |
| [音量控制](../../../firmware/managed_components/espressif__brookesia_service_audio/src/audio_playback_control.cpp) | SetVolume 更新 desired、保存偏好并写共享 CodecPlayer | 不能作为按 source 的临时降音，会影响 Agent 并改变偏好 |
| [DataFlow playback](../../../firmware/managed_components/espressif__brookesia_service_manager/include/brookesia/service_manager/dataflow/audio/playback_operation.hpp)、[decoder](../../../firmware/managed_components/espressif__brookesia_service_audio/src/audio_decoder.cpp) | 无 per-source gain/Pause/Resume；切 active source 会停旧 HAL、清队列；非活跃写入可能丢弃 | priority 字段不等于自动产品仲裁，流式 Owner 须协作暂停生产并让出资源 |
| [capture provider](../../../firmware/managed_components/espressif__brookesia_service_audio/src/dataflow_provider.cpp) | capture pause 不释放独占 lease，stop 才释放 | AI 优先需原 Owner 完成释放交接，不直接强停全局 encoder |
| [HAL processor](../../../firmware/managed_components/espressif__brookesia_hal_adaptor/src/audio/processor_impl.cpp) | URL playback 与 feeder 已接入底层 mixer | 不能说底层完全不混音；仍缺产品可用的 source 增益和恢复策略 |

最小方案为 System 组合有限的交接请求，AudioPlayback/source/capture 的真实 Owner 各自暂停、释放与恢复。用户停止、换曲、Owner 结束或请求代次变化使恢复凭据失效；暂停失败明确报告，不能先抢占再声称无损暂停。必须真机验证 URL 暂停不冻结 Agent feeder、异常退出释放和跨页面结果。

## 历史证据

| 源码 | 核查结论 | 方案影响 |
|---|---|---|
| [Chat JS](../../../firmware/runtime_apps/ai_chatbot/src/app/chatbot/lifecycle.js) | 仅内存最近 10 条消息，stop 清空；entry 为 speaker/text/UI路径 | 当前不是最近 10 个会话归档；UI 不再作为持久历史 Owner |
| [AgentManager helper](../../../firmware/managed_components/espressif__brookesia_service_helper/include/brookesia/service_helper/agent/manager.hpp)、[XiaoZhi helper](../../../firmware/managed_components/espressif__brookesia_service_helper/include/brookesia/service_helper/agent/xiaozhi.hpp) | 无会话列表/选择、history seed、原 session resume 通用 API；公开文本只有 Text | 本地记录和 Provider 上下文恢复分开；可信会话/轮次关联仍是接入缺口 |
| [XiaoZhi chat](../../../firmware/managed_components/espressif__esp_xiaozhi/src/esp_xiaozhi_chat.c) | session ID 来自 server hello，open/close 音频通道会清理 ID 与 MCP状态；自定义 hello 不证明云端支持历史恢复 | 不能用旧 session 字符串保证重启后继续原对话 |
| [Storage](../../../firmware/managed_components/espressif__brookesia_service_storage/src/service_storage.cpp) | 有 FS/KV 与 rename/write，文本写采用截断；没有已证明的业务多文件断电事务 | 归档需版本、校验、恢复和容量策略，不能把 write+rename 当作现成持久事务 |
| [MCP engine](../../../firmware/managed_components/espressif__mcp-c-sdk/src/esp_mcp_engine.c) | 内存去重环随 session 清理，不是跨重启操作账本 | 历史恢复绝不重放工具，也不恢复授权或待确认请求 |

建议归档为既有系统会话接入边界中的单写模块，经 Storage Service IO；不放在可卸载 Chat App 的 AppData 下作为系统权威。Chat/Shell 只读取同一份投影；本地 Assistant Session ID 与 Provider 连接代次分别关联。恢复归档只能恢复已记录事实，未完成项标明中断或未知；继续聊天需要新的可信输入和 Provider 上下文 seam。

## 下一轮建议

Q6c 建议胶囊只显示，顶端重开控制；暂停语音保留当前会话，结束另有操作。

Q7 继续询问息屏停止收音/播报、保留会话、唤醒不自动开麦。

Q8a 建议默认最近 10 个会话、跨重启保留文本和操作结果；每会话和总字节预算由资源实测收敛，不存原始录音。

Q8b 询问旧会话是否必须可继续聊；若选择按历史文本恢复上下文，需 Provider 专项实现，不承诺原远端 session 原样恢复。缺口未完成前不静默用“仅可查看”冒充已支持继续。
