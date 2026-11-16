# 2026-11-09 Host check sysmon failure

The current primary checkout was checked with:

```text
python3 scripts/check.py
```

The Markdown phase passed (`776 Markdown files`) and the lifecycle parser self-test passed. The run then stopped before completing the Host suite because the environment reported `sysmon request failed with error: sysmond service not found`; process inspection was unavailable (`pgrep: Cannot get process list`). No source or firmware files were changed and no device operation was started.

This is a new Host-check failure record. Recovery requires a supported host with the `sysmond` service available, then a fresh run of the same command from the exact checkout.
