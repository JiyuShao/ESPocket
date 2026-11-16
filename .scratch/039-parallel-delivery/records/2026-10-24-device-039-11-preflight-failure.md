# 039/11 Diagnostic Preflight Failure — 2026-10-24

受管首检 attempt `device-attempt-4fad68390abc4af79e3e4ec2bd8adab2` failed and remains in recovery; lease was not released.

- Immutable attempt: `.agent-runtime/records/device_attempt/device-attempt-4fad68390abc4af79e3e4ec2bd8adab2.json`, SHA256 `d0e51128746449b39b6571d4a1c7145fa3c3d29d350b04dc7dd2ad37a74d1619`.
- Report: `.agent-runtime/device-lab/diagnostic-039-11-20261024T1840/preflight-report.json`, SHA256 `f3b3843ce8588febc86c08099c566e97befb1206279a9b6311ae6fb4a61c1758`.
- Serial log SHA256 `3b48da950d760e53cf10cf4867e09ff688e715281fc383a00655a066b211251e`.
- USB identity matched `A0:F2:62:E3:0B:68` (VID/PID matched) and `external_port_free=true`; managed command only queried hello and captured 3 seconds, with DTR/RTS false before open and no flash/reset command.
- Raw log nevertheless contained `rst:0x15 (USB_UART_CHIP_RESET)` after prior uptime, followed by reboot. Cause is unknown; this is not reported as unchanged hardware state.
- Captured boot text identifies ESPocket 0.3.0, compile Oct 19 02:02:13, ELF prefix `5f953cff3`, IDF 6.0.1, 32MB flash, 8MB PSRAM. `hello_image=null` because client marked the observed restart; no raw partition SHA was available.
- `backup_ready=false` and `rollback_ready=false`; no placeholder values were promoted.
- Cleanup was verified (`serial_closed=true`, process and both serial ports clear). `device_data_modified=false` means no write command was issued, not that internal reboot state was impossible.

Next step: keep lease/recovery occupied; only a future explicitly authorized recovery `monitor` with `--confirmed-stopped` may collect more read-only evidence. Do not run ordinary monitor, restore, deploy, test, or manual acceptance; do not hand-edit success or release the lease.
