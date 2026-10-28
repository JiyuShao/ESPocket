# 2026-10-21 Agent Team 项目配置

## 授权与范围

用户在现有 Tech Lead 聊天显式调用 `setup-agent-team`，随后明确当前不需要 loop，也不需要 `CLAUDE.md`。本次落实手动启动的项目配置，保留现有 tracker、Matt 工作流、角色协议、执行后端及单写责任。实际接入仍由 [039/09](../issues/09-tech-lead-orchestrator-handoff.md)验收；[039/08](../issues/08-continuous-loop-scheduling.md)作为后续独立工作，不阻塞当前手动配置。活动原票和共享 Spec／索引由指定 Orchestrator 回填。

配置入口为 [docs/agents/team.md](../../../docs/agents/team.md)。根 AGENTS 增加条件指针；刚新增的根 CLAUDE 已按用户要求删除，两端共用既有 `AGENTS.md`。复用 `.agent-runtime/`；本次没有初始化通用 `.agent-team/`，未更换 owner／generation、领取工作、修改自动化或向其他聊天发指令。

## 普通聊天与指令状态

2026-10-21 原生 `list_threads` 发现下列两个普通聊天，均属于 ESPocket 项目、同一本机 checkout：

| 职责与实际标题 | 本机 thread ID | 本次观察 |
|---|---|---|
| Tech Lead | `01a15926-ac26-7ae3-b4d3-430833763aa8` | 当前用户交互聊天，列表状态 active |
| Orchestrator | `01a153ef-5bce-7053-bb82-44315bc10c87` | 指定既有执行聊天，列表状态 idle |

名称、项目和 ID 与[原实施记录](2026-10-20-interaction-handoff-implementation.md)一致。发现会话身份不等于双向绑定回执。本次读取 Orchestrator 最近记录，显示其等待额外 CI 修复的范围确认；不将其历史答复当作 039/09 的新收件证据，也不通过启动配置替用户确认该 CI 范围。

原接入编号 `interaction-handoff-20261020-01` 继续有效；没有新收件／应用回执，保持待确认。历史消息接口错误由原票保留，本次未重新发送，未将接口暴露视为送达证明。

## 后端发现

复用 `scripts/agents/run.py` 与 `scripts/agents/state.py`：事务、owner／generation、lease、任务与资源预约均已存在。专用普通聊天绑定、原生引用和程序化指令回执／去重接口尚未具备；现有 records 契约保留，但运行验收不能因此勾选通过。

2026-10-21 08:59:21 UTC，独立只读检查确认数据库及运行目录无符号链接且无 SQLite sidecar 后，用 `mode=ro&immutable=1` 查询既有库：

- owner 为 `codex-01a153ef`，generation 为 `2`，`stopping=false`。
- 已授权 Effort 为 019、035、039；记录的运行时上限为 3、workers 为 2，构建和集成各 1。
- 17 个 claim 与 94 个 operation 均记录为 released；无设备预约。

这是账本快照，不能证明所有原生 Agent／进程已结束。恢复时仍须由 Orchestrator 核对实际活动。`run.py status` 会先构造 Store，可能创建目录／表并取得写事务；本次只读发现未调用该入口或导入 Store，也未把它当成无副作用探针。

## 宿主与持续运行

| 检查 | 本次证据与限制 |
|---|---|
| Codex 普通聊天 | 两个既有入口可发现；039/09 收件、绑定和小任务演练仍未完成 |
| Codex 原生委派与工作区 | 当前宿主暴露原生子 Agent、独立 worktree 与消息／等待接口；本次仅使用只读研究，未分派业务执行 |
| Codex 原生唤醒 | App 暴露 heartbeat；查看既有 `espocket-loop`，本机配置状态 PAUSED，目标为上述 Orchestrator；未修改或恢复 |
| Claude 读取入口 | 按用户要求使用既有 AGENTS，不另建 CLAUDE；实际加载、角色、委派及普通会话绑定仍需该宿主核对 |
| 两端隔离演练 | 技能开发阶段账本 18 项测试、原生 Codex 子 Agent 配置演练通过；Claude CLI 认证失败，Codex CLI 重试遇服务过载而超时；没有完整的两端验收结果 |
| 回合结束后继续 | 当前采用手动启动；无输入唤醒不在本次启用范围，现有自动化保持暂停 |

技能开发阶段的测试证明通用 helper 与配置步骤的局部行为，不替代 ESPocket 的接入／持续运行验收；本项目继续使用原后端。主机保持在线是后续唤醒的前提。SQLite 仅协调本机，换机前须停止旧端新增派工、保存现场并确认收敛，不能以复制数据库完成授权转移。

## 首次接入与手动恢复

当前聊天继续作为 Tech Lead。用户在已经存在的 Orchestrator 聊天粘贴以下原文，沿用接入编号：

```text
使用 start-agent-team，以 Orchestrator 身份读取 docs/agents/team.md、039/09 及 records/2026-10-21-agent-team-project-setup.md（位于 .scratch/039-parallel-delivery/）。接收原交接 interaction-handoff-20261020-01；核对两个普通会话、现有 owner/generation 和在途工作，在安全点完成可完成的接入并回执收到／排队／应用／拒绝及证据。保留原授权、活动占用和 CI 待决定事项；本次不授权启动 039/08 或恢复暂停的 heartbeat。
```

消息接口可用后仍先检查相同编号的处理状态；未确认动作结果前不重复派工。Orchestrator 核对本次配置 diff 与适用检查后，按原票继续真实小交付、编号重放、暂停／恢复演练，并回填 039/09；039/08 的依赖、范围与自动唤醒单独验收。

## 日常入口复核

用户再次指出日常启动不应依赖手填任务。复核发现通用 `setup-agent-team` 的报告模板仍要求 `<tickets>`，`start-agent-team` 则缺少无票号启动时恢复已有授权的明确分支；项目提示词继承了这一问题。

技能和项目配置现统一为角色入口：由根指针发现项目配置，核对已有授权与暂停／占用，持续调度已授权的就绪工作，交付后重算可执行集合；无可执行工作时报告就绪或具体阻塞。首次交接编号从 records 发现，仅工具不可用时要求人工转交；不作为日常必填参数。任务调度循环在活动回合内运行，后台唤醒仍按当前决定不启用。本次修订不授权新增任务、越过暂停或改变既有执行权。

## 2026-10-22 普通聊天建立方式复核

用户指出，具备普通前台聊天创建能力时，Tech Lead 可以创建或复用 Orchestrator，不应把“用户能打开的聊天”限定成“必须用户亲手建立”。本机原生工具暴露普通项目聊天创建、读取、发送及等待；现有 Orchestrator 仍可发现，优先复用其已确认引用，不需要再建一份。

通用技能及项目协议已修订：Tech Lead 为主要人机入口，按实际用户授权与工具权限复用或建立普通执行聊天，转交已授权指令并核对回执；人工步骤仅为能力或权限缺口的回退。普通聊天创建与专业子 Agent 委派仍分开，创建入口不转移执行权。用户触发的模式不要求人工逐一创建聊天或粘贴消息。此次只更新配置约定，未新建聊天、发送执行指令、改活动原票或运行账本，也未恢复后台唤醒。

## 验证

初始配置曾通过 549 个 Markdown 文件检查与独立只读审查。按当前手动模式及单一 AGENTS 入口修正后，`python3 scripts/docs/check.py --markdown` 再次通过，检查 548 个 Markdown 文件；`git diff --check` 通过。相对写入前快照：既有 AGENTS 仅增加条件指针，旧实施记录仅追加日期链接，其余两份文件为新增；既有暂存与未暂存工作保留。

写入前可核验快照位于 `/private/tmp/espocket-agent-team-setup-20261021T090830Z/`，当时 HEAD 为 `f9546491e2f932138e43126d3109a3c2f527b07f`。它是本机恢复辅助，不是本次固定交付 commit。固定交付与普通聊天接入仍按 039/09 验收；自动唤醒留待以后明确启用时处理。

## 2026-10-21 Orchestrator 手动启动续记

本轮已从项目入口发现并接收 `interaction-handoff-20261020-01`，实际两端双向送达恢复，沿用 `codex-01a153ef` generation 2；没有接管或启用自动唤醒。[小文档固定交付](2026-10-21-manual-handoff-acceptance.md)为 `066fd64428dfad398eb87963b9a1cbf0d2723fcd`，独立复验通过。原生重放与过期前提拒绝、隔离后端停止及接管恢复结果已写回 [039/09](../issues/09-tech-lead-orchestrator-handoff.md)。生产按票暂停／独立恢复接口仍有缺口，原票保持未完成；本段更新覆盖本记录较早的“尚无收件回执”现场观察，历史失败保持不变。

## 2026-10-22 持续调度实施续记

用户明确确认[回合内持续调度及按票暂停／恢复实施范围](2026-10-22-continuous-dispatch-authorization.md)，新编号 `team-continuation-20261022-01` 交由既有 Orchestrator 接收并推进。后台唤醒保持暂停，旧接入交接的结果和限制继续保留。
