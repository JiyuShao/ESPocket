# Q6c 底部控制入口与会话保留决定

日期：2026-10-18。用户原话：“Q6c 改成底部手势？会跟应用冲突吗？有其他的建议吗？其他全部同意”。本次更新设计材料，不实施 firmware。

## 已接受决定

“其他全部同意”对应上一轮 Q7、Q8a、Q8b：

- 息屏停止收音和播报，保留会话；唤醒后用户主动恢复收音，已提交操作仍核实结果，期限不暂停。
- 默认最近 10 个会话跨重启保留文本和操作结果，可删除，受每会话和总存储预算约束。
- 历史可继续聊，按需恢复有限文字上下文；旧工具、授权和确认不恢复。Provider seam 仍需实现，不承诺原远端 session 原样恢复。

已同步 [AIN-022–024](../../../docs/design/product/02-ai-native.md) 与 [目标架构](../../../docs/design/architecture/07-ai-native.md)。本轮没有将 Q6c 底部入口提问解释成已接受方案。

## 当前输入事实

| 来源 | 事实 | 影响 |
|---|---|---|
| [shell_gesture.cpp](../../../firmware/components/shell_circular/src/shell_gesture.cpp) | 无全局底部保留区；表盘普通上滑 Launcher，App 普通纵向交互归 App；QS 打开时上滑收起 | 整条底边上滑会与现有交互冲突，不能直接接管 |
| [shell_keyboard.cpp](../../../firmware/components/shell_circular/src/shell_keyboard.cpp) | 键盘是全屏 Overlay，下部包含按键；普通 Loading 胶囊取消 CLICKABLE/SCROLLABLE，处于低层 | 交互 AI 胶囊须作为独立控件，仅共享 Loading 视觉；不把一般 Loading 改成入口 |
| [shell_overlay.cpp](../../../firmware/components/shell_circular/src/shell_overlay.cpp) | QS、确认、键盘已有实际仲裁 | 胶囊被覆盖时撤销命中，不把上滑交给隐藏层 |
| [交互模型](../../../docs/design/product/03-interaction-model.md)、[反馈契约](../../../docs/design/product/10-system-feedback.md) | App 纵滚与表盘 Launcher 分工明确；底部状态默认不截获触摸 | 仅从可见胶囊开始的手势也需明确的局部例外，不能称为完全零冲突 |

## 当前建议，待 Q6c 选择

顶端按住继续负责首次唤起；Assistant 活跃且胶囊实际可见时，从胶囊上滑打开控制面板，轻点也打开同一面板。胶囊不存在/被遮挡时不保留底部区域。两者不直接执行暂停、结束或确认。

命中由 Press 起确定，胶囊内序列归系统，胶囊外开始的 App 滑动经过胶囊仍归 App。上滑 Release 提交，失败拖动不变点击，不向 App 回放。用户应知道胶囊覆盖下的小触区暂时不可操作，但其他页面交互保持可用。

方案取舍：全局底边滑动容易盲操作但会扩大全页冲突；可见胶囊滑动的作用范围明确，轻点更易发现，二者可以共享入口。无需再分配一个永久底边触区。

选择后需更新 AIN-020、FBK-008、INT-002/023/024/028；ADR-0017 的呈现仲裁若改变，新增有明确替代范围的决策。ADR-0020 的 Release 原则保留。本轮未改动这些待选交互条款。
