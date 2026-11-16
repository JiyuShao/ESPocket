# 2026-11-09 device observation stale

Owner `codex-01a153ef`, generation `2`, continues to retain device `espocket-s3-a0f262e30b68` and operation `operation-2b02d9a639d747568943dd1ca4b20b57` in `recovery` / `UNKNOWN`.

A read-only observation was performed without opening either serial endpoint. `lsof -nP /dev/cu.usbmodem2101 /dev/tty.usbmodem2101` reported no visible holder. The host denied the full `ps` process-table probe (`operation not permitted`), so this does not prove that all predecessor processes are stopped. No recovery, release, flash, erase, or serial command was attempted.

Because no fresh safe-end evidence was obtained, the device observation is marked stale and the UNKNOWN lease remains retained. Resume condition: a trusted Device Operator must obtain a fresh managed predecessor-stop/process observation under the same operation before any release or recovery mutation.
