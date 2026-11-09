# TECH-LEAD-QUERY-RETRY-20261108-02 受限 query-only reopen 结果

日期：2026-11-08  
授权范围：当前原 chat 的直接授权，仅允许一次现有标准复位入口、一次 ROM sync，以及在有效 ROM 响应后一次 20B security query；失败立即停止。禁止 backup、verify、flash、erase、eFuse、network、release、自动重连、重试和额外 reset。

## 预约与准入

- device：`espocket-s3-a0f262e30b68`
- generation：`12`
- operation：`operation-2b02d9a639d747568943dd1ca4b20b57`
- owner：`codex-01a153ef`
- coordinator generation：`2`
- 受管身份核对：`/dev/cu.usbmodem101`，VID `12346`，PID `4097`，SER `A0:F2:62:E3:0B:68`，location `0-1`
- 旧 manager PID `86663`、PGID `86669`：`ps -p` 均 exit 1，不存在
- `/dev/cu.usbmodem101` 与 `/dev/tty.usbmodem101`：`lsof` 均无 owner（exit 1）；`serial_opened=false`

## 受管入口结果

在完成上述 fresh identity/ps/真实 FD 核对后，仅调用一次受管 `security-monitor --recovery --confirmed-stopped`，使用新的报告目录并绑定现有 lease/token/gen12/op2b/binding。入口立即拒绝：

```text
exit 2
BLOCKED: Security monitor runner hash drift
current runner SHA256 = 0647bf6a744dc8de31c3a56ec3c947ac821d0b44c3df491cb6da9054ffff776b
managed expected SHA256 = 5b32a4f8f7a0d61d525c449dce3675d9e345afff5554b7ecd621f69bc60a2060
```

失败证据：`/private/tmp/espocket-single-stub-backup-20261107-f31185aa/device-attempt-1108/security-monitor-retry-20261108/managed-entry-failure.json`，SHA256 `f4b6043e4d7331958c0ba4711c1275b684cfee8a32122b004c12e6c225c6b752`。

## 结果与边界

- 未执行 reset、ROM sync、20B query、close 或任何其他物理动作；没有创建新的 device attempt 报告。
- 未绕过受管入口，也未修改 runner、lease、token、generation 或旧 immutable records。
- operation 继续 `active` / `recovery`（UNKNOWN 语义）；`restore_ok=false`、`preflight_ok=false`、`physical_verified=false`。
- 下一步只有在重新审查并修复受管 runner 版本绑定后，才能形成新的明确授权决定；本次授权已在入口拒绝处结束，不触发自动重试。
