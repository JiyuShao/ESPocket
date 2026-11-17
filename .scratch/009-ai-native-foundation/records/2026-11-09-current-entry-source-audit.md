# 009 当前入口源码分诊

## 固定输入与结论

本次只读核对基线为 `52428e96272a03a62c2dd569368bf74dff6166c0`，其产品源码来自实际 develop `dcea769afd44bf3003c190dff3b7411abfc71f46`。这是源码与既有测试覆盖核对，本次未重新执行这些产品测试，未执行 production build、设备操作或云端调用。

03–06 保持 needs-triage；不按旧 develop ready 派发，不重放 01/02，不复制现有实现。03 blocker 中公开交接仍存在待确认文字，而 036 总体产品设计已接受；两者不能直接视为同一次具体分工接受。BOOT 接线、运行时采样、PWR 持续响应及真实输入仍是独立待验收项。

## 已有实现与剩余门槛

| 条件 | 当前可核对源码／测试 | 当前判断 |
|---|---|---|
| 本地亮度入口 | `assistant_runtime.cpp` 的 show_tools、local_brightness、show_confirmation：选择 40/70%，真实 Dialog 绑定及 30 秒确认，再调用 BrightnessInvocation | 已有实施，不重新开发；不是任意自然语言 goal 已验收 |
| 先明确目标再 Action | local_brightness 先选具体目标；`test_assistant_runtime.cpp` 验证确认前 writes=0，确认后仅一次写入 | UI 明确选择已覆盖；“我看不清”的自然语言澄清不能仅据此勾选 |
| 离线与 Voice 边界 | `test_assistant_voice_lease.cpp` 明确本地 attach/end 的 binds/queries/controls=0；明确 start/resume 才取 Voice lease | 已有 Host 回归入口；不证明真机 PWR、音频或网络行为 |
| 参数与撤销 | `test_brightness_invocation.py` 编译真实 invocation/tool/Owner Adapter；既有 C++ 覆盖确认、撤销、晚到结果与提交序列 | 04/05 继续按真实门槛分诊，不从历史源码记录关闭票 |
| 实体 AI 键 | Kconfig ESPOCKET_ASSISTANT_AI_KEY_VERIFIED 默认 n；要求精确原理图、idle 和冲突核对，QS fallback 保留 | 不假定 GPIO0，不开启未验证键；ADR-0023 产品方向保持 |
| 分工与依赖 | ai-capability-contract 的首轮实施分工仍写待确认，且要求接受后细化具体 seam；03/04 原 blocker 尚在 | 不能自动删整票依赖；应明确最小可信交接的已接受依据或请 Tech Lead 决定 |

当前下一步是以这份净缺口对应原票逐项分诊，确定具体可信接入依据与无需设备的剩余 Host 工作。设备 UNKNOWN 及本轮 Host-only 边界不变。07 保留信任/隔离，08 只核对现有 Provider/Audio/Session 边界，不选择新 Provider、不开放远程写。
