# Disable paid PR checks — application record

2026-10-29 用户决定关闭收费 PR checks；保留本机、独立 review、组合、production、设备验收和用户 merge 门槛。

```agent-control
{
  "schema_version": 1,
  "id": "disable-paid-pr-checks-20261029-01",
  "action": "execute",
  "host_id": "local",
  "target_thread_id": "01a153ef-5bce-7053-bb82-44315bc10c87",
  "authorization": "用户明确要求关闭收费PR check；Tech Lead于2026-10-29转交决定并实际禁用两个远端workflow。授权停止付费云CI/自动PR与push触发、同步PR gate和项目协议；保留本机检查、独立review、当前组合、构建、真机验收及用户merge，不改branch protection。来源为同目录2026-10-29-disable-paid-pr-checks.md。",
  "tickets": [
    ".scratch/039-parallel-delivery/issues/14-disable-paid-cloud-pr-checks.md"
  ]
}
```

Remote readback evidence remains under `.agent-runtime/supervision/disable-paid-pr-checks-20261029-remote.json`.
