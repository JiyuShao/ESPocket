# TECH-LEAD-QUERY-RETRY-20261108-02 冻结 v2 后的唯一实际尝试

本记录接续同一用户批准；此前 CLI path/hash/import 拒绝均未打开串口，因此批准未被消耗。这里记录完成内部冻结后的一次、也是本授权唯一的实际 physical attempt。

## 冻结输入与独立复验

- 主 runner：`scripts/agents/security_monitor_runner.py`，SHA256 `0647bf6a744dc8de31c3a56ec3c947ac821d0b44c3df491cb6da9054ffff776b`
- `scripts/agents/device.py` 的受管 pin：同为 `0647bf6a744dc8de31c3a56ec3c947ac821d0b44c3df491cb6da9054ffff776b`
- 新 v2 manifest：`/private/tmp/espocket-single-stub-backup-20261107-f31185aa/transport-resumed/security-stage-split-v2/manifest.json`，SHA256 `54b78a07849260bd54fcd2c172ec0c8b94fed673b5a59968ca7b07dabc6e258f`
- v2 manifest 13/13 文件实际 bytes/hash 匹配；旧 v1 manifest/history 未修改。
- 不同作者独立复验：`/private/tmp/espocket-single-stub-backup-20261107-f31185aa/transport-resumed/security-stage-split-v2/independent-review-current-0647-20261108.md`，SHA256 `6bbdc3f395def094d40881ca4c7d4723cc532cba8aaf41fe18f1edd9bb7a9400`。
- 独立复验覆盖主路径合法、任意 runner 路径拒绝、篡改 hash 拒绝、固定 adapter/import、fake policy，以及 16/16 与 10/10 离线测试。

## 实际 attempt

- device：`espocket-s3-a0f262e30b68`
- generation：`12`
- operation：`operation-2b02d9a639d747568943dd1ca4b20b57`
- attempt：`device-attempt-cd9ac4e90c164e4794dbf39dcb1e9df3`
- 解释器：`/Users/jiyu/.espressif/python_env/idf6.0_py3.14_env/bin/python`（pyserial 3.5 可导入）
- fresh identity、旧 PID/PGID、两个串口 FD 均重新核对通过。
- 受管命令 exit 2，`cleanup_ok=true`；不可变 attempt record SHA256 `4601ee03b5489ca3b57caaf13c4ab8a286e6bbfe94803641e1d05ef03e854810`。
- report：`/private/tmp/espocket-single-stub-backup-20261107-f31185aa/device-attempt-1108/security-monitor-retry-v3-20261108/query-managed-report-20261108.json`

## 结果

runner report 为 `status=FAIL`、`rom_sync_observed=false`、`query_sent=false`、`security_bytes=0`、`cleanup_status=CLOSED`、`occupancy_unknown=true`。接收数据是 ASCII boot log（`20 Reference count increased...`），严格 parser 报错：`Refused: unexpected non-SLIP byte; no discard/resync`。

因此本次没有有效 ROM 响应，没有执行 20B query；失败后已立即 close。没有 backup、verify、flash、erase、eFuse、network、retry 或额外 reset。设备继续 `recovery/UNKNOWN`，`preflight_ok=false`、`restore_ok=false`、`physical_verified=false`。历史 UNKNOWN 与旧 immutable records 均保留。
