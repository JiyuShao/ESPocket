# 2026-11-08 — query-only reopen 安全阻断

用户批准了一次严格限定的 query-only reopen：同一设备 `espocket-s3-a0f262e30b68`、generation 12、operation `operation-2b02d9a639d747568943dd1ca4b20b57`，只允许 fresh identity、ps/串口 FD 检查、一次 ROM sync、一次 20B security query 和一次 close。

受管入口实际命令使用 binding `/private/tmp/espocket-single-stub-backup-20261107-f31185aa/device-attempt-1107/binding-1108-final-1108/binding-final-1108.json`，binding SHA256 `89359bcfe52dc9df90928099ace8921bbac956d306c59e3f3bed42ae1a7bdd84`，并带 `--confirmed-stopped`。入口在 admission 阶段原始拒绝：`BLOCKED: Old process group is still active; stop/reconcile explicitly`。

不可变阻断回执：`security-monitor-1108/v2-stage-blocked.json`，SHA256 `c487a7060b8d01060b26f97419a176d6d161ec1da69c8ea5ee706a38f58f88b0`；其中 `serial_accessed=false`、`attempt_recorded=false`、`lease_unchanged=true`。同轮 Host preflight 回执 `preflight/operator-blocked-1108-r2.json`，SHA256 `7dc156ff2321e4ea44411a27015ae242ef834819134a983834ca980bbb1a7c2f`。

本次没有创建新的 managed attempt；query-only report 目录也未创建。没有执行 `--stop-old-processes`，没有打开物理串口，没有 backup/verify/flash/erase/eFuse/network/自动重连，没有修改 SQLite、release 或设备数据。设备继续保持 `recovery/UNKNOWN`，`preflight_ok=false`、`restore_ok=false`。后续恢复条件是由受支持入口完成旧 manager/PGID 的独立 stopped/reconcile 证据；在此之前不得再次 reopen 或释放未知占用。

说明：同轮 `events.jsonl` 仅是此前隔离 pyserial 的 fd open/close 事件，不是本次 managed 物理执行证据，不能提升为 query 成功。
