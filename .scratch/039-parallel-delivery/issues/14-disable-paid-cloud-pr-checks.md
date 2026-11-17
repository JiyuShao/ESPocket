# 14 — Disable paid cloud PR checks

**Status:** resolved
**Blocked by:** None.
**Authorization:** User decision `disable-paid-pr-checks-20261029-01`.

## Scope

Record the user-disabled GitHub Host checks/Firmware build workflows as an explicit project gate. Keep local tests, independent review, combined checks, production build, device/physical acceptance, and user merge obligations. Do not re-enable paid cloud checks, rerun them, or treat old failures as billing blockers.

## Acceptance criteria

- [x] Remote paid checks are disabled and readback evidence is retained.
- [x] `ci_passed=false` remains the recorded state.
- [x] Local and device acceptance obligations remain tracked by their owning tickets.

## Resolution

收费云检查按用户决定禁用且远端回读已确认，`ci_passed=false`。保留验收条件已回填 [Spec](../spec.md)、[05 设备与物理验收](05-unified-acceptance-pilot.md)和 [06 production 构建](06-production-candidate-validation.md)；这些验收仍由原票持有，不要求在本票全部通过。决定与收件见[应用记录](../records/2026-10-29-disable-paid-pr-checks-application.md)，当前执行见[受管验证记录](../records/2026-11-01-fresh-baseline-managed-validation.md)。
