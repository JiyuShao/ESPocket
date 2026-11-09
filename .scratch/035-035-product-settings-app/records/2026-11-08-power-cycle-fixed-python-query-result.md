# 2026-11-08 — 固定 ESP-IDF Python 后的 query-only 结果

交接编号：`TECH-LEAD-DEVICE-PYTHON-FIX-20261108-05`

## 执行器修复与前置证据

`scripts/agents/device.py` 的 security-monitor 执行器现在强制使用精确路径：

`/Users/jiyu/.espressif/python_env/idf6.0_py3.14_env/bin/python`

该路径是 ESP-IDF venv 的固定 symlink；执行器校验精确路径和解析目标，并在启动受管 runner 前运行 `-B -c 'import serial'`。预检实际返回 `3.5`，不接受系统 Python fallback。新增门禁测试、runner 单测通过；完整 `test_device` 仍有既有离线 CLI 测试因系统 Python 缺少 pyserial 而失败，未将该失败误报为设备结果。

本次 fresh 核验再次确认：旧 manager `7584` 不存在；旧 attempt PGID `7591` 无匹配进程；`/dev/cu.usbmodem101` 与 `/dev/tty.usbmodem101` 均无 `lsof` owner。

## 唯一实际 attempt

在同一 device `espocket-s3-a0f262e30b68`、generation `12`、operation `operation-2b02d9a639d747568943dd1ca4b20b57` 上执行一次既有 `security-monitor --recovery --confirmed-stopped`：

- attempt：`device-attempt-3b5745e96ec04ff48b9e6f6391dcd4ae`
- started／ended：`2026-11-08T02:46:32+00:00`／`2026-11-08T02:46:33+00:00`
- 实际 runner command 使用固定 ESP-IDF Python；immutable command 已记录完整路径。
- status：`FAIL`，return code `2`，`cleanup_ok=true`
- report SHA256：`65217571f3e3ce7cad3059f0a625fe87f7e3c11b049c9dc7ac1e2af3132ce7bb`
- immutable attempt record SHA256：`ea1b83d6b4d8eb9e4d03c46adc908aab299cf7c98434b4ac1c1afa55d3d5b2ef`
- runner 错误：`Refused: unexpected non-SLIP byte; no discard/resync`
- `rom_sync_observed=false`、`query_sent=false`、`security_bytes=0`；接收前缀被分类为 ASCII boot log。
- runner 已关闭串口，受管清理成功；未执行 backup、verify、flash、erase、eFuse、network、reset 或额外 query。

设备继续 `recovery/UNKNOWN`，`restore_ok=false`、`preflight_ok=false`、`candidate_verified=false`、`physical_verified=false`；UNKNOWN lease 和全部 immutable history 保留。后续若需任何物理动作，必须取得新的明确授权并先解决 ROM-entry／受管 runner 前置问题。
