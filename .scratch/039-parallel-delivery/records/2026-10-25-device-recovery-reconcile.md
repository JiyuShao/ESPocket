# 2026-10-25 device recovery reconcile

- Device: `espocket-s3-a0f262e30b68`
- Operation: `operation-132028f47b84476b850bc4820c779c76`
- Managed status remains `recovery`; `restore_ok=false`, `candidate_verified=false`, `physical_verified=false`.
- No new reservation, attempt, flash, data mutation, or candidate operation was performed.
- Existing backup attempt `device-attempt-5119f0bf0cce40349f86479d8e42e5d6`: 33554432 bytes, SHA256 `74bd475c9afcdc9c9dc0bc4ac7003423ea3137989ac47a575905ddfd7cec31ee`.
- Existing verify attempt `device-attempt-0fe0a4f7eee94cf3aa3b5ff1b44bd257`: digest matched and readback matched.
- Latest managed monitor attempt failed with cleanup OK. Serial port is currently unoccupied; host process enumeration is sandbox-blocked, so liveness is unproven.
- Observation report: `/private/tmp/espocket-device-recovery-status-20261025-0210.json`, SHA256 `978afe8e8c53aaa44c42bdd4c4cdcb068af0d11f3234ca509fe282cac2a7385b`.
- Old candidate `150d9b5fa` remains prohibited from reflashing, reuse, or release. Operation cannot be safely ended without a successful restore or a new evidence-based diagnostic.
