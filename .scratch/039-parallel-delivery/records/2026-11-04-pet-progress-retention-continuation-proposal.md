# 2026-11-04 宠物进度保留的持续恢复规则提案

本提案尚未批准、实现或用于解除预约。旧数据决定及缺失报告例外继续有效，不再重复确认。关联[当前数据决定](2026-11-04-current-device-data-decision.md)与[Cycle3结果](2026-11-04-orchestrator-cycle.md#cycle3-真实设备失败与保留恢复占用)。

## 新事实

同一gen5的受管restore `device-attempt-609a469bf2d64957a83b5a2a7875ef72` 读回NVS SHA256 `802abc9e40868e1ad73d1a6c8020f2bf0740e4ec7780d275f5dd7b5fef12543f`。相对已批准固定快照，仅宠物id1的day由1到18、id4的day由7到17。16项偏好、全部7个配对namespace逻辑对象（其中原新增6项）、PHY及其余逻辑数据相等；Pet版本、记录身份和顺序、全部first_utc及其余token不变。分类证据 `/private/tmp/espocket-user-bugs-cycle3-v2-20261104/evidence/fresh-nvs-offline-classification.json` SHA256 `63bd9288b0e5bd58835abe9882eae3c5e1b1e0ee4088d7fba4c04e9d7d785e6f`。

这两处day变化是此前明确逐项固定例外之外的新进度，不是已允许current_id轮换。当前比较器因此正确拒绝；不能只把错误隐藏。已安装Companion::interact可更新所选宠物day，displayOff/轮换本身不会更新day。缺紧邻诊断前NVS，不能确定变化由哪次真实／合成输入造成，亦不能将旧WatchFace恢复或hello通过当数据通过。

## 推荐的持续规则

建议由用户一次决定保留既有八只宠物的正常累计进度，避免每次测试产生合法进度后反复逐值请求：

- 本次明确接受id1 day18、id4 day17，保留原快照及新读回。
- 之后仅允许同八个既有record的day不下降；上限为读回时有效UTC与各自固定first_utc按已安装源码公式计算的天数。无可信UTC、超上限、负值、非规范整数或溢出仍拒绝。
- Pet版本、八个id／顺序、全部first_utc及序列化格式继续逐项固定；current_id仍只允许已批准固定assets与已存在record。
- 每次保存具体变化和时间依据；不将进度变化归因为已证明的用户输入，不声称原Pet精确恢复。
- 16偏好、配对、PHY及其他逻辑数据仍按原批准快照严格验证；Display.On继续最终运行态独立验证。新record、删除、其他数据变化或UNKNOWN不受此规则豁免。

替代方案为只接受本次两处精确day，新变化仍单独等待；不建议通过回写旧NVS抹去进度。用户批准前保留当前recovery预约，不修改比较器、不继续串口。批准后先实现有界比较规则和真实解析入口负控制，独立复验，再以同lease的新managed restore attempt核对读回、hello、最终亮屏表盘、输入／截图释放、串口及进程闭包，通过后才recover；旧失败原样保留。


## 用户决定

用户明确答复「同意持续保留正常宠物进度，验证后解锁」。本提案推荐持续规则现已批准；新实现以本次固定读回中的day18／17为不得倒退下限，其余保留原严格约束。该授权持续有效，不再就正常宠物进度逐次请求。尚未实现或通过新的受管restore，不提前解除预约。
