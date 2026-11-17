# 2026-11-09 Host agent tests process inspection failure

The current checkout ran:

```text
python3 -B -m unittest discover -s scripts/agents/tests
```

The suite ran 353 tests and ended with 13 failures and 16 skips. The failures are confined to device/process-lifecycle assertions that require passive process inspection: `ps`/`sysmon` is unavailable in this managed host (`PermissionError: Operation not permitted: ps`, `sysmond service not found`), so the runner correctly fails closed with `BLOCKED: Passive absence inspection unavailable`. No device serial command or cleanup/release was attempted.

The recovery condition is a supported host where process identity and passive absence inspection are available, followed by a fresh run of the same full suite. `git diff --check` passed for the current workspace changes.
