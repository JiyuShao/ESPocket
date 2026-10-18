# Q6 快捷唤起候选核查

日期：2026-10-18。用户要求“Q6 可以帮我再设计一下不，我想更快捷的触发”。本次只更新候选设计，未选择入口、未改 firmware，Q7–Q9 仍待用户回答。

## 实体键

[PowerKeyMonitor](../../../firmware/components/espocket_system/src/power_key_monitor.cpp) 以 40ms 轮询、两样本去抖，在稳定松开后把不超过 1000ms 的按键计为短按；超过该软件阈值留给硬件。读取只返回累计计数是否非零，丢失次数和时间，没有可复用的双击事件。不能从软件 1000ms 阈值推导真实硬件长按关机所需时长或可安全占用的中长按区间。BOOT 明确保留。

[system_power.cpp](../../../firmware/components/espocket_system/src/system_power.cpp) 已将第一次短按映射到 Home、息屏或唤醒；Home 可能停止当前 App。等待第二击会延迟单按，第一击立即执行再用第二击唤起则先发生导航/显示副作用。双击不是无代价的快捷入口。INT-034 的 250ms 目标起于有效短按识别，仍不能把双击等待藏进识别阶段就称为体验不变。

## 触摸

| 来源 | 核查事实 | 影响 |
|---|---|---|
| [shell_internal.hpp](../../../firmware/components/shell_circular/src/shell_internal.hpp) | 当前顶部区约为屏高 8%，466 屏为 37px；滑动阈值约 93px | 这是当前源码参数，不作为新入口的最终尺寸 |
| [shell_gesture.hpp](../../../firmware/components/shell_circular/include/espocket/shell_gesture.hpp)、[shell_gesture.cpp](../../../firmware/components/shell_circular/src/shell_gesture.cpp) | 有起终点和时间，方向只锁定上下左右；顶部候选先于表盘长按 | 顶端静止按住可复用事件素材；斜滑须另按真实位移仲裁，不能只新增一个方向名 |
| [pointer_click_filter.hpp](../../../firmware/components/shell_circular/src/pointer_click_filter.hpp) | 只抑制短点击与点击，不抑制 Long Press | 不能等按住达标才取消底层输入；必须先定义保留区域的序列所有权 |
| [shell_navigation.cpp](../../../firmware/components/shell_circular/src/shell_navigation.cpp) | 触摸轮询与松手去抖后进入 Shell | 不能把约 400ms 设计时长声称为已测端到端响应 |
| [交互模型](../../../docs/design/product/03-interaction-model.md) | 顶部下拉 QS、Watch Face 上滑 Launcher、App普通滚动/长按、左右 Back 已有分工 | 新入口必须明确例外；底部上滑和整页长按不应直接复用 |
| [ADR-0020](../../../docs/adr/0020-shell-navigation-commits-on-release.md) | 系统默认手势 Release 提交，取消不得补交 | 推荐达标只提示、松手唤起，沿用原原则 |

圆屏矩形右上角不可触达，现有顶部帽形区也不覆盖一般“右上角”。滑入候选必须使用真实弧段，不能用 `x > 80% width && y < 8% height` 这类矩形角落判断冒充可触达入口。

## 语音现状

当前 production 的 Recorder/AFE 与小智语音识别、播放已有对应验收，见 [005/15](../../005-m5-application-ecosystem/issues/15-enable-xiaozhi-voice-conversation.md)、[语音记录](../../005-m5-application-ecosystem/records/2026-10-07-xiaozhi-voice-conversation.md)和 [Firmware README](../../../firmware/README.md)。不能沿用历史 playback-only 状态。

当前没有本地 WakeNet 唤醒词模型。实际用法为打开 Chat、等待 Listening 后说话；Home 停止录音。[Agent Base](../../../firmware/managed_components/espressif__brookesia_agent_manager/src/base.cpp) 虽有 AFE WakeStart / WakeEnd seam，但依赖 capture 已运行且未 suspended，不等于启动已停止的会话或唤醒屏幕。跨页面方案仍需迁移现有 Chat 绑定。

本地唤醒词是后续候选，需要明确持续采音、模型、功耗、占用与息屏策略，并补独立真机证据。

## 当前建议

主入口建议“12 点钟方向顶端中央窄区短按住、松手唤起”，约 400ms 仅为设计初值；QS 按钮为备用。该窄区的 pointer sequence 由系统从 Press 起持有，未达标轻点无动作，不向 App 回放；这是明确的交互例外，不是零成本变更。

右上弧段短滑入为偏好滑动时的备选，额外承担 QS / Edge Back 起点和方向仲裁成本。两者尚未选择，既有 INT-023/035/036 与 ADR-0020 均未改写。

Q6a 本轮只选择主入口；保留区尺寸、面板收起和模态交互依赖该答案。此前 Q7–Q9 仍待决，不重复假定其推荐已经被接受。

## 后续接受记录

用户随后对 Q6a 回复“同意”。主入口确定为顶端中央短按住、松手唤起，QS 按钮作为备用；保留触区归系统、App 有效触区避让原则随该选择接受。400ms 是调优起点，精确尺寸与误触容差仍须实际验证。

已更新 [交互模型](../../../docs/design/product/03-interaction-model.md) INT-023/035/036 并增加 INT-037–038，新增 [ADR-0022](../../../docs/adr/0022-assistant-activation-reserves-top-center-touch.md)，以明确的部分替代关系修订 ADR-0020 的普通长按边界。上文未接受状态为此次回复前的历史。

Q6b 继续建议导航后紧凑呈现、主动收起暂停新收音但保留会话、结束另有操作；系统业务确认优先，键盘草稿按原请求身份暂停与恢复，不延长原期限。Q7 息屏、Q8 会话/历史、Q9 音频冲突仍未作答，不由“同意 Q6a”扩大解释。
