# 01 — 迁移远程并提交完整开发快照

Sequence: 01

**Status:** resolved

**Blocked by:** 无

## Scope

用户已确认本轮替换远程地址，将当前完整开发版提交并推送至 ESPocket-Private。公开仓库保留为 public；不裁剪功能，不推送 public。

## Acceptance Criteria

- [x] SSH 可访问目标仓库；目标当前为空且未通过匿名 GitHub API 公开元数据。
- [x] 保留原公开远程为 public，新 origin 指向私库，默认推送目标及 main 上游指向私库。
- [x] 迁移时点的非忽略工作保存成一个沿用现有历史的快照提交。
- [x] host checks、Markdown、许可副本和 diff 校验结果已记录；不混同固件与设备验收。
- [x] 完整快照推送后通过远端 SHA 回读核对，确认与公开基线共祖先；结果记录另作纯文档提交。

## Resolution

完整快照 `5d8cdab` 已推送至用户指定私有仓库，保留原历史；origin／main 上游和默认 push 均指向私库。Host checks、Markdown 和许可校验通过，完整快照既有空白提示原样记录。未向 public 推送，未构建或连接设备。见[迁移记录](../records/2026-10-18-private-snapshot.md)。
