# 039/11 Production Backup Failure — 2026-10-24

The first production-validation backup attempt failed before any flash write or erase.

- Attempt: `device-attempt-ae95489b414440069226b0c168122af0`.
- Immutable report: `.agent-runtime/device-lab/backup-039-11-20261024-01/backup-report.json`, SHA256 `1ae7bf760faedbbb5d8be791b22ddfb9ff79e17dae4d9dde6d2f55de95331101`.
- Failure handoff: `.agent-runtime/device-lab/backup-039-11-20261024-01/failure-handoff.json`, SHA256 `565d2a12095b97fd8e2664953c2e8a47e0372ad4228c90571d11649dbbe71c6c`.
- Script SHA256 `b9f427f09db15995e3793fa52865725d57d1fc6e04d41c469338c38557ae2c8b`.
- `read-mac`, `flash-id`, and `get-security-info` succeeded; MAC `a0:f2:62:e3:0b:68`, flash encryption and secure boot disabled.
- `read-flash --no-progress 0 0x2000000` failed with esptool 5.3.1 `No more data to read from the serial port` after configuring flash size; no `full-flash.bin` was produced, so no verified backup or rollback identity exists.
- Logs: read-mac `6980362282b115c8ac99751d4d4f9789ac67ecc46c77db44f8e2db1150b9136`; flash-id `7ec7764f0f9e6d34df2ee136a760157eb9bf5a28f6fd8d20658379ee6899cb54`; security `56f15436bdbdfd9cd6755ab95901c9c32aabdc6646af193ca9f62e45fa3265d2`; read-flash `40a27e6f347a485bd6f9553c20b33347d4d6350042a70d6b60951baa537e88d7`.
- Cleanup evidence SHA256 `860c7b665ff3c0cd87e9863766c231c15182e786ba236d6a7f9b7750ed769ded`; process group and both serial ports were clear.

The device lease remains recovery and no retry is authorized without a new bounded probe. The concrete next step is a conservative read-only transport probe (small 4KiB read with trace, lower baud if needed) before another full backup; do not flash, erase, migrate data, release, or claim deployment validation.
