# 设备 ROM 查询失败事实

2026-11-08，在用户授权并获得串口访问后，同一 gen12/op2b 设备执行了限定 security-monitor 查询尝试。设备确实输出两段 ROM 启动块并完成 ROM sync；随后 Host 适配器因响应长度契约不匹配失败，未取得 security bytes，未刷写、未擦除、未备份，cleanup_ok=true，设备保持 recovery/UNKNOWN。

相关不可变 attempts：`device-attempt-15c721ca2e5a47719507c141c113df9f`、`device-attempt-91fa5ef7a15845908f30b4f8399f5f3e`、`device-attempt-b05228a75fe447deabe3ebf0b9fd35b5`、`device-attempt-5023f8b11a7e4c5799665d7c65ef6bd3`、`device-attempt-88cf5d5999574103b4f496dd474e5d76`。

该记录只保存事实，不授权后续物理操作；默认刷机轻量路径的架构调整见 Effort 042 ticket 01。

在 runner 经过多行 ROM、sync 首帧长度和 query 状态尾部修复前，后续受限尝试 `device-attempt-5023f8b11a7e4c5799665d7c65ef6bd3` 与 `device-attempt-88cf5d5999574103b4f496dd474e5d76` 分别证明 ROM sync 已通过、query 已发出，但因 Host 响应长度契约失败；均 `cleanup_ok=true`，未刷写或擦除。`device-attempt-88cf5d5999574103b4f496dd474e5d76` 的报告明确 `rom_sync_observed=true`、`query_sent=true`、`security_bytes=0`，设备仍为 recovery/UNKNOWN。
