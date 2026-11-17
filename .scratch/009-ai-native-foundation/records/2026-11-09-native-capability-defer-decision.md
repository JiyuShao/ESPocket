# 2026-11-09 — 用户暂缓 Native capability 验证

用户确认本轮不验证 Native App capability。

## 当前范围

- 009/03 本地 Assistant 入口、009/04 User-goal authorization、009/05 cancellation/result semantics 继续推进。
- 009/06 Native App capability 进入 `已暂停`，保留现有设计和依赖，后续可恢复。
- 009/07 Runtime App capability 同步后置；其 package trust、Runtime isolation 和 009/06 依赖不在本轮推进。
- Settings Native App 仍可作为普通产品功能继续开发，但不在本轮注册 Assistant capability，也不改变 Display Service 的唯一亮度 Owner。
- 本轮不操作设备、不选择语音 Provider、不开放远程写入。

## 影响

本轮完成后只能声明 Assistant 入口、授权、取消与结果语义主线完成；不能声明 Native/Runtime capability 链路完成。恢复 009/06 时必须重新核对当前 Native App、Running Instance 生命周期和迟到回调证据。
