# 01 — 迁移远程并提交完整开发快照

Sequence: 01

**Status:** ready-for-agent

**Blocked by:** 无

## Scope

用户已确认本轮替换远程地址，将当前完整开发版提交并推送至 ESPocket-Private。公开仓库保留为 public；不裁剪功能，不推送 public。

## Acceptance Criteria

- [x] SSH 可访问目标仓库；目标当前为空且未通过匿名 GitHub API 公开元数据。
- [x] 保留原公开远程为 public，新 origin 指向私库，默认推送目标及 main 上游指向私库。
- [ ] 当前非忽略工作保存成一个沿用现有历史的快照提交。
- [ ] host checks、Markdown、许可副本和 diff 校验结果已记录；不混同固件与设备验收。
- [ ] 推送后远程 main 与本地快照 SHA 相同，确认与公开基线共祖先。

## Resolution

执行中；见[迁移记录](../records/2026-10-18-private-snapshot.md)。
