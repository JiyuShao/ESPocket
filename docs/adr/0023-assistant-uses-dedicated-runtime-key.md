# ADR-0023: Assistant 使用专用运行时实体键

- Status: `accepted`
- Recorded: 2026-10-18
- Origin: 036 方案 Q6d，用户对“BOOT 运行时作 AI 键、PWR 保留原职责，取消顶端按住入口”回复“可以，很好”

用户希望快捷唤起跨页面 Assistant，又不与 App 滚动、长按或底部控件争用输入。PWR 单/双击复用会引入等待或先执行另一动作；板上已有第二颗 BOOT 键，因此选择以正常运行时复用 BOOT 为 AI 键的产品方向，实施前验证本板接线和运行时可用性。

PWR 保留 Home、息屏、唤醒和硬件长按关机；正常运行且亮屏时，AI 键短按唤起 Assistant，已有会话时打开其控制。Quick Settings 保留备用入口。首版不叠加 AI 键双击/长按，启动或复位时 BOOT 的下载恢复用途继续保留，息屏仍由 PWR 唤醒。

本决策替代 [ADR-0022](0022-assistant-activation-reserves-top-center-touch.md)：取消顶端按住入口及永久保留触区，也不建立全局底边上滑入口；底部胶囊只呈现状态。普通 Long Press 恢复原 Owner 边界，[ADR-0020](0020-shell-navigation-commits-on-release.md) 的导航 Release 与取消原则继续有效。

输入采集由单一 Board/输入 Owner 负责，System 解释产品意图并接入既有会话与音频路径，Shell 呈现。按键不直接绑定 Provider，不替代业务授权或触屏确认。本板 BOOT 接线仍需核实；产品选择不表示 firmware 已实现，也不承诺该键能够从关机或睡眠唤醒设备。

参见 [INT-037–038](../design/product/03-interaction-model.md)、[AI Native 架构](../design/architecture/07-ai-native.md)与 [036 方案](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F036-assistant-system-capabilities%2F%22)。
