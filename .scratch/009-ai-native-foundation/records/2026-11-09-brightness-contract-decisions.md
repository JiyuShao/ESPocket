# 2026-11-09 — Assistant 亮度契约收敛

用户确认 009/03–05 的首条 Assistant 能力只包含两个操作：查询当前亮度、设置绝对亮度。

## 规则

- 设置参数使用整数百分比；不提供相对上调／下调，也不接受隐式单位或自然语言猜值。
- 参数必须落在真实 Display Owner 声明的范围内；越界拒绝，不自动改写为边界值。
- 查询失败返回 `Unavailable`，不使用历史缓存冒充当前亮度。
- 设置后必须重新读取并报告 `requested_percent`、`effective_percent`、`observed_percent`；无法确认实际结果时返回 `Uncertain`，不报告成功。
- Display Service 是唯一亮度事实与副作用 Owner；Settings、Shell 和 Assistant 只通过既有 System/Display seam 调用。

本轮不引入 Settings Assistant capability、Native/Runtime capability、语音 Provider、设备操作或远程写入。
