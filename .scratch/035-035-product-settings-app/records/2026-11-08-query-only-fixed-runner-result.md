# TECH-LEAD-QUERY-RETRY-20261108-02 后继：固定 split-v1 runner 复用检查

本记录是前一份 query-only 入口拒绝记录的后继，不回填或修改旧 immutable record。

## 独立核对

- 冻结 runner：`/private/tmp/espocket-single-stub-backup-20261107-f31185aa/transport-resumed/security-stage-split-v1/security_monitor_runner.py`
- SHA256：`5b32a4f8f7a0d61d525c449dce3675d9e345afff5554b7ecd621f69bc60a2060`
- 权限：`700`
- 固定 adapter/import 路径：split-v1 adapter；13-input manifest 中 adapter、managed_runner、security_monitor、security_monitor_runner 等文件的实际 hash 全部匹配。

## 受支持入口结果

沿同一 gen12/op2b、同一 binding/token 和新的报告路径，仅做了一次受管 CLI 入口核对。虽然 CLI 暴露 `--runner`，但 `security_monitor_runner_ref()` 强制要求 runner 路径等于主工作区 `scripts/agents/security_monitor_runner.py`，因此指定冻结 split-v1 路径立即拒绝：

```text
exit 2
BLOCKED: Security monitor runner path is not fixed
```

证据：`/private/tmp/espocket-single-stub-backup-20261107-f31185aa/device-attempt-1108/split-v1-cli-check/entry-check.json`，SHA256 `627b491b3a49d6ca112236cbc03e61e4dc8984dbdbccbecf8eca6427f3e6eb8f`。

没有执行 reset、ROM sync、20B query、close 或其他物理动作；没有绕过固定入口，也没有修改主 runner、旧 manifest、历史、lease、token 或 operation。设备继续保留 `recovery/UNKNOWN`，`restore_ok=false`、`preflight_ok=false`、`physical_verified=false`。

本次用户批准的 query-only 动作尚未消耗：受管入口在任何 physical open/reset/query 前拒绝。后继应在受支持入口内审查并冻结主 runner 与 binding 的一致版本后，继续使用同一批准执行一次原 query；不需要新的用户批准。
