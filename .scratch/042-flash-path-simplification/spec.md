# 日常刷机轻量路径与高级恢复隔离

Sequence: 042
Status: active
Blocked by: 无；设备物理验收保持独立外部状态

## Problem Statement

当前受管下载入口把高级自动化恢复的 lease、generation、固定 runner hash、进程组和不可变 attempt 门禁带入日常 ESP32-S3 刷机，导致普通刷机被内部恢复流程阻塞。

## Solution

默认刷机恢复轻量官方路径：串口存在且未占用、芯片型号匹配、ROM 握手成功，写入前一次明确用户确认。复杂安全机制只保留给显式高级自动化恢复模式；两条入口在代码、状态和验收上隔离。

## User Stories

1. 用户日常连接 ESP32-S3 后，可以在明确确认前完成端口、芯片和 ROM 探测，并在确认后执行官方刷机。
2. 高级自动化恢复仍保留租约、代次、固定哈希、进程组和不可变 attempt 保护，不能反向阻塞默认刷机。

## Implementation Decisions

- 默认路径不调用 security-monitor runner、recovery lease 或固定 runner hash。
- 默认路径不得绕过串口占用检查、芯片型号校验或 ROM 握手。
- `write-flash` 前必须有一次与目标、端口和镜像绑定的明确确认。
- 当前设备 `espocket-s3-a0f262e30b68` 的 recovery/UNKNOWN 记录不回填、不释放、不因本 Effort 自动重试。

## Testing Decisions

- 默认入口使用离线 fake serial 覆盖成功、端口占用、芯片不匹配、ROM 握手失败和确认拒绝。
- 高级恢复入口继续运行现有 security runner/lease 定向测试。
- 修改 Python/Markdown 后运行对应定向测试、`python3 scripts/docs/check.py --markdown` 与 `git diff --check`。
- 不启用云 CI；保持 `user_disabled / ci_passed=false`。

## Out of Scope

- 本 Effort 不刷写或擦除当前设备。
- 不改变镜像、分区、备份、发布或用户数据迁移策略。
- 不删除高级恢复入口及其审计证据。

## Tickets

- [01 — 日常刷机轻量路径与高级恢复隔离](issues/01-lightweight-default-flash-path.md)

## Further Notes

- [Waveshare 1.75C 按键与手动下载记录](../041-native-weather/records/2026-11-08-waveshare-175c-buttons-and-manual-flash.md)
- [设备操作失败与 recovery/UNKNOWN 事实](records/2026-11-08-device-rom-query-failures.md)
