# 039/11 Preflight Result Index — 2026-10-24

Device Lab provided the complete immutable result set for `device-attempt-4fad68390abc4af79e3e4ec2bd8adab2`:

- Diagnostic result: `.agent-runtime/device-lab/diagnostic-039-11-20261024T1840/diagnostic-result.json`, SHA256 `2a7a8630d1373cd484bdfb368a37994912753ae623577b46e0e05059c0fd5f23`.
- Original report: `.agent-runtime/device-lab/diagnostic-039-11-20261024T1840/preflight-report.json`, SHA256 `f3b3843ce8588febc86c08099c566e97befb1206279a9b6311ae6fb4a61c1758`.
- Immutable attempt: `.agent-runtime/records/device_attempt/device-attempt-4fad68390abc4af79e3e4ec2bd8adab2.json`, SHA256 `d0e51128746449b39b6571d4a1c7145fa3c3d29d350b04dc7dd2ad37a74d1619`.
- Cleanup observation: `.agent-runtime/device-lab/diagnostic-039-11-20261024T1840/cleanup-observation.json`; `ps`/`lsof` exited 1 with empty output.
- Staged patch SHA: `e8e8f8ed1e861889e3d2470b9cf8a073171e06e7a5d6f421b615495d05c3655d`.

The lease remains in recovery with `preflight_ok=false` and `restore_ok=false`. The observed USB UART reset and missing hello/partition/backup/rollback facts are blockers. This index does not convert the failure into acceptance.

Next action: one controlled recovery-monitor diagnostic may be attempted only after confirming the old process is stopped; it must preserve the lease and produce a new immutable attempt. No release, restore, deploy, test, manual acceptance, or device-ID substitution is allowed.

Recovery monitor result is indexed in [2026-10-24-device-039-11-recovery-monitor-result.md](2026-10-24-device-039-11-recovery-monitor-result.md); the lease remains recovery and no acceptance was claimed.
