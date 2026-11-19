# Issue tracker：本地 Markdown

> **迁移状态（2026-11-19）**：项目已停用 Workflow Engine，正在迁移到 Matt/GitHub Issue。GitHub Issue 只读观察器见 [GitHub Issue 迁移观察器](../development/github-issue-migration.md)。在所有 ticket 完成唯一映射、依赖和验收可重建、历史 records 有归档位置前，本页和 `.scratch` 仍是任务权威。观察器的 `UNAVAILABLE` 结果表示 GitHub 读取失败，不表示迁移完成。

本仓库的 Spec 与 ticket 以版本化 Markdown 保存在 `.scratch/`。

## 约定

- 每个 Effort 使用一个目录：`.scratch/<NNN>-<effort>/`。
- `<NNN>` 是按提出顺序单调分配的不可变 Sequence。标题变化时保留原号，永不复用。
- Spec 位于 `.scratch/<NNN>-<effort>/spec.md`，分别记录 `Sequence:`、`Status:` 与 `Blocked by:`。
- 每个可独立执行的 ticket 位于 `.scratch/<NNN>-<effort>/issues/<NN>-<slug>.md`。
- 每个 Spec 按不可变 ticket Sequence 链接全部 tickets，用于替代本地 Markdown 缺少的 issue list UI。
- Effort `Status:` 只能是 `planned`、`active`、`blocked`、`resolved`、`retrospective-active` 或 `retrospective-resolved`。
- Ticket `Status:` 使用规范 triage role，或终态记录 `resolved`/`retrospective-resolved`；依赖只写在 `Blocked by:`，仓库内前置工作链接到具体 ticket，外部 blocker 说明缺少的接口、版本或人工输入。
- 回溯材料必须说明它是在实现后重建，并链接历史证据。
- 后续讨论追加到 `## Comments`，保留此前决定。

## 创建 Effort

使用脚手架分配下一个全局 Sequence、创建 Spec，并更新 `.scratch/README.md`：

```bash
python3 scripts/tracker/new-effort.py <slug> "<title>" \
  --blocked-by "<dependency>" \
  --provenance "<proposal source>"
```

创建后补全 Spec，再在 `issues/` 下增加 ticket 并按 Sequence 链回 Spec。

## 操作语义

- 发布 Spec 或 issue，表示写入对应 Markdown 文件。
- 获取工作，表示完整读取被引用文件。
- 工作 frontier 是本项目内、`Blocked by` 已全部解决且为 `ready-for-agent` 的就绪集合；`ready-for-agent` 本身就是用户授权执行信号。协调者按[主 Agent 协议](coordinator.md)的优先级选择，同级按等待时间与 Sequence 稳定排序；领取仍需通过写入范围、共享预算和唯一 Owner 校验。当前 CLI 排序能力与迁移限制也由该协议说明。`ready-for-human` 单独显示人工待办，不派给编码 Agent。
- 用户可以通过 Matt 提需求、设计和调整；研究／设计任务也可分诊为就绪票。范围、设计或验收发生变化时先回到原票记录，受影响领取暂停并重新规划；原授权内的常规实现选择直接执行。
- 领取、活动和交付记录保存在主 checkout 的 `.agent-runtime/`，所有 worktree 共用同一事务库；它们不替代本文件规定的业务 `Status:`。本地概览只是投影。
- 解决 ticket，表示将状态设为 `Status: resolved`、勾选 acceptance criteria，并在 `## Resolution` 下记录结果。

## 验收与记录


- Spec 定义范围、整体状态和完成条件；ticket 持有可执行步骤、具体 acceptance checklist 和结果。
- 代码完成、构建通过和真机通过分别记录。只有 ticket 的全部条件满足时才关闭；Spec 在范围内工作全部完成时关闭。
- 真机固定次数、单次路径与证据规则放在负责验收的 ticket；已接受结果继续有效，缺少证据的路径保持未完成。
- 同一实现或验收条件由一张 ticket 持有，其他票通过依赖或链接引用。
- 有日期的长期事实放在同一 Effort 的 `records/`；保留镜像 identity、测量值、失败、豁免与未验证项，由 Spec 或 ticket 链接。
- records 只保存可读 Markdown。原始日志和中间产物保存在本地、CI 或 Release artifact；影响判定的事实先提炼，再删除临时产物。
- 历史记录中的旧阶段名称与当时状态保留为事实；当前执行顺序由具体 ticket 依赖决定。
