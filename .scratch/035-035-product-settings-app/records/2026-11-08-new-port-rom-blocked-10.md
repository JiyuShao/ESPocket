# 2026-11-08 — TECH-LEAD-NEW-PORT-ROM-20261108-10

沿用设备 `espocket-s3-a0f262e30b68`、generation `12`、operation
`operation-2b02d9a639d747568943dd1ca4b20b57`。本轮在新接口上先完成了只读 identity、
节点、进程和 FD 核验：`/dev/cu.usbmodem2101` 与 `/dev/tty.usbmodem2101` 存在，
USB identity 为 Espressif VID `12346`、PID `4097`、serial `A0:F2:62:E3:0B:68`，
未观察到受管进程或 FD。

为适配 macOS 从 `101` 重编号到 `2101`，保留了一份新的 binding（旧 binding 未改）
并让受管 runner 使用已核对的当前端口。固定 ESP-IDF Python 与 runner 单测通过。

## 受管 ROM probe 结果

既有 security-monitor 入口使用 `--confirmed-stopped` 尝试 admission，但在创建新
attempt 前拒绝：`Old process group is still active; stop/reconcile explicitly`。
底层 `ps` 返回 `sysmon request failed: sysmond service not found`，无法证明旧 PGID
`8121` 已停止或属于旧 manager，因此没有使用 `--stop-old-processes`。

没有打开串口，没有 ROM sync、20B query 或 close；没有新 immutable attempt，没有
backup/verify/flash/erase/eFuse/network，lease 与 UNKNOWN 状态保持不变。

## 恢复条件

需要系统进程检查恢复，取得旧 manager/PGID 的可信 stopped/reconcile closure；之后
才能在同一 gen12/op2b 上重新 admission 一次受限 probe。不能以当前 USB identity 或
节点存在替代进程清理证据，也不能盲目重试。
