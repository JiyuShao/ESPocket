# 07 — 042独立机制归属

**Status:** ready-for-agent

**Blocked by:** None.

## Goal

用独立机制票承接已接受042净移植及后续PR证据，不再以035/04授权新机制任务。

## Scope

原delivery-46449f36e4654b7c8099c16541d8dbf9、SOURCE check-873ad53ff2e34f6687c72a6e5840c603、独立APPROVE、c84串行组合均保留真实035历史身份，只在新记录引用，不回填不可变ticket映射。

## Acceptance Criteria

- [ ] 新机制原票、Spec与当前执行记录回链，不再借035派发新机制工作。
- [ ] 042SOURCE与独立review结果保留，最终组合检查和真实PR另行取证。
- [ ] 新机制后继由02持有；产品、production与设备边界保持。
