# 2026-11-08 — TECH-LEAD-MECHANISM-FIX-20261108-11

## 唯一现场 observation 与 admission

本回合只采集一次新接口 observation：设备 `espocket-s3-a0f262e30b68`、gen12/op2b、
USB identity `VID=12346 PID=4097 serial=A0:F2:62:E3:0B:68`，节点
`/dev/cu.usbmodem2101` / `/dev/tty.usbmodem2101`，两个节点没有 FD owner。旧 manager
`8113` 与 PGID `8121` 通过只读 `kill -0` 均返回 `ESRCH`；`ps` 本身因 sysmond
不可用而失败。observation 文件及 SHA：

`/private/tmp/espocket-single-stub-backup-20261107-f31185aa/device-attempt-1108/mechanism-fix-11/fresh-observation.json`
`231da9a7c2bb0f16c5230971e6c8300333ac0965a00618a72a5b3f14ad500e82`

基于这份唯一 observation，admission decision 为 **GO（一次性）**：旧 command closure
作为内部收尾缺口消费，当前 identity、端口、kill-0 absence 和 FD absence 作为本回合
边界；不得再次 reconcile 或扩大动作。

## 机制修正与结果

- 受管恢复入口增加 `--fresh-observation`，只接受与 lease identity/gen/op/当前端口
  完全匹配、process/FD 为空且含 kill-0/lsof 探针的 observation。
- macOS 端口重编号通过 `ESPOCKET_DEVICE_PORT` 传递给 managed child；固定 runner
  的单元测试、Python 编译和 diff-check 通过。
- 唯一新 managed attempt：`device-attempt-fe04381f5e9b46cfac6cb1498b2cf959`。
  入口创建成功，但 runner 实际仍尝试旧 `/dev/cu.usbmodem101`，在打开阶段失败；
  没有 ROM sync、security query、close report、backup、verify、flash 或 erase。
  immutable attempt record SHA：`bff5f82ea6e5711162b9b5ddb84f18c3632eed63fff5ae2eb4acffb69c571d19`。

由于该 attempt 的端口传递仍未形成可信成功闭环，按单次重试边界将本轮最终结论置为
**NO-GO / STOP**。设备继续 `recovery/UNKNOWN`，lease、operation 和全部 immutable
failure 保留；不再重复物理尝试。

## 恢复条件

后续若要继续，需先独立修正并审查 runner 的当前端口解析（不能只依赖环境覆盖），再
取得新的明确授权；任何新尝试必须是新的 immutable attempt，且仍保持单串口、备份前
不得刷写/擦除。
