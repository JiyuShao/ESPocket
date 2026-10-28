# 039/11 Diagnostic Device Lease — 2026-10-24

- Coordinator: `codex-01a153ef`, generation `2`.
- Purpose: `diagnostic` only; no flashing, erase, deployment, or business acceptance.
- Inventory ID: `espocket-s3-a0f262e30b68`.
- Identity: USB serial `A0:F2:62:E3:0B:68`, VID `12346`, PID `4097`.
- Port: `/dev/cu.usbmodem2101`.
- Lease token: `device-token-86a6fc588b2a4365819ff4a2e2937177`.
- Operation: `operation-132028f47b84476b850bc4820c779c76`.
- Batch/image: `diagnostic-039-11` / `diagnostic-unverified`.
- Data mode: `preserve`; no write performed; rollback is preserve-current recovery.
- Candidate/profile are immutable diagnostic placeholders in `/private/tmp`; they are not production artifacts.
- Next action: Device Lab runs only managed `preflight`/`monitor` identity and health checks, then returns immutable report and closes serial access. No `test`, `manual`, `deploy`, or `restore` stage is authorized by this record.
