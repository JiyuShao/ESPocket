# 01 — 日常刷机轻量路径与高级恢复隔离

Sequence: 01
**Status:** ready-for-agent
**Blocked by:** None

## Scope

恢复 ESP32-S3 日常刷机的轻量官方路径：确认串口存在且未被占用、确认芯片型号、完成 ROM 握手，并在真正写入前收集一次明确用户确认。复杂代次、租约、固定哈希、进程组和不可变 attempt 只在高级自动化恢复模式启用。

## Acceptance Criteria

- [ ] 默认刷机入口不要求高级恢复 lease、generation、固定 runner hash 或不可变 attempt。
- [ ] 默认路径仍检查串口存在/未占用、芯片型号和 ROM 握手。
- [ ] `write-flash` 前存在一次明确确认，拒绝时不写入。
- [ ] 高级自动化恢复入口继续保留原安全门禁，且与默认路径隔离。
- [ ] 删除或隔离默认路径无用的 security runner/流程代码，并保留必要回归。
- [ ] 独立 review 通过；定向 Host/CLI 测试及文档检查通过。
- [ ] 不执行设备刷写；设备当前 recovery/UNKNOWN 事实保持不变。

## Execution

1. 盘点 CLI、DeviceManager、runner、绑定与 manifest 的调用图，标出默认/高级入口。
2. 设计最小默认入口并迁移调用方，保留高级恢复入口原样。
3. 删除或隔离默认路径无用安全代码，补真实入口测试。
4. 运行定向检查，提交独立 review 和证据记录。

## Comments

- 2026-11-08 用户明确决定：ESP32-S3 日常刷机不需要复杂 security runner；默认恢复轻量官方刷机路径，高级自动化恢复模式不得阻塞普通刷机。

## Validation

- Lightweight/security/full `scripts/agents` tests: 48/48 passed.
- Independent review of HEAD `31dafda`: APPROVE.
- Markdown check remains blocked by pre-existing missing firmware references and unindexed historical records; no new actionable failure was introduced by this ticket.
