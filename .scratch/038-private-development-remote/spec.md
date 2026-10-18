# 完整开发版迁移至私有远程

Sequence: 038

Status: resolved
Blocked by: 无

## Problem Statement

当前完整开发版仍将公开仓库作为 origin，包含大量尚未提交的功能、素材与许可工作。用户已创建 ESPocket-Private，并明确要求替换远程、提交和推送完整开发版；公开版裁剪另做。

## Solution

沿用现有 main 历史，将当前可版本化工作保存为快照提交，推送至私有仓库的 main。原公开远程保留为 public，私有仓库作为 origin 和默认推送目标。

## User Stories

1. 用户能从私有仓库恢复当前完整开发版及现有提交历史。
2. 私有与公开开发线具有共同祖先，后续可选择性同步许可明确的改动。
3. 默认推送进入私有仓库；迁移本身不向公开仓库推送内容。

## Implementation Decisions

- 目标为用户指定的 `git@github.com:JiyuShao/ESPocket-Private.git`。
- 不创建无历史的 orphan 分支，不重写既有历史，不强制覆盖远程分支。
- 保留当前完整源码、资源、许可与工作记录；遵守既有忽略规则，不提交依赖下载、构建目录或设备文件系统。
- 本次不裁剪功能，也不把私有存放解释为取得素材再发行授权。

## Testing Decisions

- 运行仓库 host checks、Markdown 和许可副本校验；构建与设备验收不在本次范围内。
- 核对目标可通过 SSH 访问且未公开暴露仓库元数据。
- 推送后比对本地与远程 main 的 commit，并验证其与公开基线具有共同祖先。

## Out of Scope

公开版裁剪、版权历史清理、其他分支迁移、Release 发布、固件构建及真机操作。

## Tickets

1. [迁移远程并提交完整开发快照](issues/01-private-snapshot.md)

## Further Notes

- 完整开发快照 `5d8cdab` 已推送私库 main；origin 为私库，public 保留公开地址，main 跟踪 origin/main。公开 main `0a53c96` 是私有开发线祖先。Host checks、Markdown 和许可校验通过；未构建或操作设备。快照之后的并行新改动不追加入本次源代码快照。
- [迁移与验证记录](records/2026-10-18-private-snapshot.md)
- [第三方许可边界](../../THIRD_PARTY_NOTICES.md)
