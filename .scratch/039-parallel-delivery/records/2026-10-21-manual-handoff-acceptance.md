# 2026-10-21 手动交接接入证据

## 授权与固定输入

本记录属于 [039 并行交付](../spec.md) 的 039/09 小文档交付。原票为 `.scratch/039-parallel-delivery/issues/09-tech-lead-orchestrator-handoff.md`，实施授权记录为 `2026-10-20-interaction-handoff-implementation.md`。这两个输入在主 checkout 的未提交快照内，不能以本交付基线冒充其字节。

用户已确认“同意”“可以的，执行吧”，本轮显式使用 start-agent-team 恢复 Orchestrator。原交接编号 `interaction-handoff-20261020-01` 保留，不另建重复执行指令。

- 固定基线：`f9546491e2f932138e43126d3109a3c2f527b07f`。
- 独立分支：`feature/039-09-manual-handoff`，worktree `/private/tmp/espocket-039-09-manual-handoff`。
- 脏工作基线：主 checkout `.agent-runtime/team-start/20261021T110128Z/manifest.json`，另存完整 staged/unstaged patch 和相关文件字节；该本机路径不是可移植交付。
- 本小交付只新增本记录，并在 Spec 添加本记录入链；不把主目录已有迁移或产品变更带入提交。

## 实际会话绑定与回执

| 职责 | 已核对的本机普通聊天 |
|---|---|
| Tech Lead | `local / 01a15926-ac26-7ae3-b4d3-430833763aa8` |
| Orchestrator | `local / 01a153ef-5bce-7053-bb82-44315bc10c87` |

两端原生会话证据均指向 ESPocket 项目。当前执行身份仍为 `codex-01a153ef` generation 2；没有转移所有权。活动原票、共享 Spec 和执行状态由 Orchestrator 单写。

2026-10-21 原生消息工具成功把原编号回执送至 Tech Lead。其 turn `01a15e1f-0e81-7b41-85bb-10fb1e736cd0` 实际完成，确认指定 Orchestrator 引用，并交回同编号稳定指令：新增本记录、运行文档与 diff 检查、交付限定范围固定 commit。Orchestrator 读取该完成结果后发送收件确认。本次已核对双向送达；此前三次工具错误保留为历史失败，不改写为成功。

处理状态为 received，随后进入本票小交付；最终 applied 回执必须引用实际固定 SHA 与检查结果，不能用消息发送成功替代交付通过。该结果仅适用于上述本机聊天，复制仓库后须重新核验身份。

## 手动模式与恢复指针

当前是手动启动、活动回合内持续推进已授权就绪工作的模式。`espocket-loop` 保持暂停，不验证回合结束后的后台唤醒。恢复入口是在上述 Orchestrator 普通聊天发送“使用 start-agent-team，以 Orchestrator 身份启动或恢复当前项目。”，无需人再填票号或历史交接编号。

恢复时先核对原票、原编号回执、当前 owner/generation、原生 Agent、进程、worktree、占用和固定交付。未知结果保留 pending，不因过期重复派工。当前后端是主 checkout `.agent-runtime/state.sqlite3`，通过 `scripts/agents/run.py` 访问；不初始化另一套运行库。

## 证据边界与后续验收

本固定文档证明真实收件、绑定引用与小交付的输入，不单独证明整个角色配置已进入固定版本，也不证明生产环境暂停／恢复、程序化消息去重、Claude 接入、后台唤醒或真机验收通过。当前 CLI 无独立聊天绑定／编号回执接口；回执与重复核验沿原生消息和 records 人工执行。

独立 Reviewer 在隔离小项目验证暂停、安全保存、旧代次拒绝与恢复，随后复验本固定交付；最终结果由主 checkout 原票和后续日期证据回填。隔离后端演练与当前生产协调者的恢复事实分别记录，不把测试库结果提升为生产运行通过。

## 小交付检查

独立 worktree 的首次 Markdown 检查因 92 个既有代码锚点缺少未跟踪的上游依赖而失败；尝试外部只读符号链接被检查器正确拒绝为逃逸仓库。改为复制本机已有代码锚点上下文的真实文件，保存清单 `/private/tmp/espocket-039-09-docs-context.json` 后，`python3 scripts/docs/check.py --markdown` 通过，检查 533 个 Markdown 文件；`git diff --check` 通过。上下文不进入文档交付 commit，未放宽链接校验。原始日志保留 `/private/tmp/espocket-039-09-docs.log`、`/private/tmp/espocket-039-09-docs-prepared.log` 和 `/private/tmp/espocket-039-09-docs-prepared-copy.log`。

主 checkout 原有文档检查同时通过，检查 548 个 Markdown 文件；其未提交集合与本固定小交付不同，两个结果不混用。纯文档交付不涉及固件源码、资源或结构，production 构建和设备验收不适用。
