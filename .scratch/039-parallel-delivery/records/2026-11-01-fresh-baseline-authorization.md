# 2026-11-01 Fresh Baseline Authorization

## User decision

用户明确授权：**允许更新为刚读回的当前基线并继续**。

范围：

- 将受管 preflight 成功读回的当前整机作为新的恢复／回滚基线；
- 保留当前 NVS、模型、用户文件和 LittleFS；
- 继续写候选 bootloader `@0x0` 与 App `@0x60000`；
- 不整片擦除；每段写后校验；禁止旧候选 `150d9b5fa` 和旁路工具。

## Evidence

- Device: `espocket-s3-a0f262e30b68`
- Operation: `operation-132028f47b84476b850bc4820c779c76`
- Fresh full flash: `/private/tmp/espocket-force-device-20261101/attempts/preflight-protected-20261101/fresh-full-flash.bin`
- Fresh full flash SHA-256: `a5ddf5648c82ead77a438400efb2acd8048c7fef6ca3d509450c9e603c1c6b7c`
- Preflight report: `/private/tmp/espocket-force-device-20261101/live/preflight-protected-attempt-report.json`
- Tech Lead authorization memo: `.agent-runtime/supervision/tl-fresh-baseline-authorization-20261101.json`

The original one-week backup differed only in current NVS within the protected prefix; app and LittleFS also differ because the authorized App-only deployment already occurred. The managed Orchestrator must perform the immutable backup/verify transition; Tech Lead does not edit the execution ledger.
