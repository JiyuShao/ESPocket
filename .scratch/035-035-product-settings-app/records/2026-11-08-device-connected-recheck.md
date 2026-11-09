# 2026-11-08 — TECH-LEAD-DEVICE-CONNECTED-20261108-07 现场复核

## 范围

本轮沿用既有设备 `espocket-s3-a0f262e30b68`、generation `12`、operation
`operation-2b02d9a639d747568943dd1ca4b20b57`、owner `codex-01a153ef` /
coordinator generation `2`。用户授权的动作边界仍是 fresh identity、进程与串口
FD 核验、ROM 入口探测，以及在确认 ROM 后才考虑既有备份链；不刷机、不擦除、不
释放 UNKNOWN。

## 实际现场证据

- 固定解释器 `/Users/jiyu/.espressif/python_env/idf6.0_py3.14_env/bin/python`
  可执行，`import serial` 实际版本为 `3.5`。
- 本机 `ps` 受系统权限限制，未能取得进程列表；没有取得任何旧 manager/PGID 的
  stopped 证明。
- `/dev/cu.usbmodem101` 与 `/dev/tty.usbmodem101` 当前均不存在；`lsof` 没有
  串口 FD 可检查。没有打开串口，没有 ROM sync、security query 或 close attempt。
- 受管 `device reconcile --mode auto` 返回：
  `Retained command has no trusted descendant closure; strict absence wait denied`。
  随后的 `external-wait` 受同一门禁拒绝。两次都没有创建 attempt、修改 lease 或
  释放 UNKNOWN。

## 结论与恢复条件

本轮不能证明设备已连接，也不能证明 ROM 下载模式；不能启动 backup、verify、
flash、erase、eFuse、network、自动重连或其他串口命令。设备继续保持
`recovery/UNKNOWN`，原有 immutable attempts 与失败记录不变。

恢复条件：在同一 operation 下重新观察到设备节点，并由受管入口取得旧 command
的可信 stopped/reconcile descendant closure；之后才能执行一次新的 fresh identity
核验和受限 ROM 探测。若探测收到 ASCII 应用日志，立即 close 并记录新的 immutable
failure；不能把它提升为 ROM 成功。
