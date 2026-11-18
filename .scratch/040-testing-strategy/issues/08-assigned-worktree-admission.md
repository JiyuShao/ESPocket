# 08 — 固定输入与原子准入

**Status:** ready-for-agent

**Blocked by:** None.

## Goal

沿同一Store/owner/generation修复新claim的实际输入和原子执行观察，为全局ready工作流提供安全准入。

## Scope

run.py和必要共享模块/测试：canonical develop+rules manifest；从assigned worktree而非dirty primary验证ticket、context、manifest；新claim与初始execution同事务；退休039不再自动authorize或claim。协议和测试同步，不增加独立调度器，不修改旧不可变记录。运行时活动控制字段需沿既有受控入口收敛，既有设备UNKNOWN占用不改变。

## Acceptance Criteria

- [x] 固定manifest绑定canonical develop、实际assigned HEAD和规则hash；不存在/篡改/错误版本失败关闭。
- [x] ticket/context只接受assigned worktree实际文件；primary有而assigned缺失、不同、路径逃逸、错误仓库/HEAD均有真实负控。
- [x] 每次新claim成功返回关联execution；失败注入证明claim、execution和资源准入同事务回滚，无初始化/发布副作用绕过。
- [ ] 退休039从新准入与当前控制投影排除，历史records和未知设备预约保持，其他ready Effort仍可发现。
- [ ] 原后端覆盖保留、完整backend和Markdown通过；固定交付经独立review、当前组合原scripts/check.py与真实PR交付，人工merge。
- [ ] 配置保存、运行时加载、未来after-turn/15分钟恢复和30分钟TL监督证据分别报告；未验证者保持pending，不新增第二调度器。

## Notes

本票由Orchestrator进行准入和票据/共享Spec写入，专业开发仅修改指派源码/测试范围；独立review和唯一integration另行准入。

 [实际加载与后继](../records/2026-11-09-assigned-admission-runtime-receipt.md)：前四项经固定SOURCE/独立复验及本机实际准入验证；完整组合与PR、未来唤醒仍待完成，不关闭整票。

[永久 Workflow Goal 与 2026-11-09 恢复交接](../records/2026-11-09-permanent-workflow-goal-resume.md)：当前 ready 前沿按宽泛 Goal 自动流转，Goal 由唯一 Orchestrator 持有；15 分钟执行唤醒与 30 分钟 Tech Lead 监督分别取证。

[共享 develop checkout 迁移记录](../records/2026-11-18-shared-develop-checkout-migration.md)：Tech Lead 与 Orchestrator 共用 `develop` 集成 checkout，子任务保留独立 worktree；唯一集成写入和原有资源门槛保持不变。


## 2026-11-09 历史收件回归

实际 5ebe 运行时发现：退休039记录中已 received 的跨 Effort 指令被 discover 排除，导致8项虚假 reconcile_changed_instruction，并可能拒绝其他活动票的 authorized_ticket。重新打开当前控制投影验收；需区分新发现与既有收件验证，保留原 source/digest 漂移保护，仍拒绝新039准入。原 SOURCE 接受与失败检查均保留。中断检查 check-1068dd7c33d94937aa6d79b9996be6ef 未通过；经新鲜只读主机进程核对无残留，沿 finish-operation 释放 Host 预约。设备 UNKNOWN 保留，无设备操作。

## 2026-11-10 实际接入与 F1 后继

[现场接入记录](../records/2026-11-10-workflow-engine-live-activation.md)保存实际执行 checkout/commit、同代次 policy、来源恢复、原生开发/独立审查/串行集成及失败检查。F1 已独立接受并集成至3e3314e；环境修复后完整后继检查849通过，原失败保留；两条已结束 review 的工作完成与 execution 终态契约缺口分别记录。原生 Goal blocked、真实 Stop/after-turn 唤醒和原票其余门槛不伪称完成。

当前固定组合已通过check849并交付[draft PR24](https://github.com/JiyuShao/ESPocket-Private/pull/24)，完整source3e3314e；原票仍保留运行时/未来唤醒与审查观察契约待验，不关闭。

04:56 UTC已核验前回合结束后一次真实heartbeat恢复及实际3e/10规则重新加载；证据回链上述现场记录。准确15分钟持续唤醒、真实Stop及30分钟TL监督仍分别pending，不将单次恢复等同全部运行验收。
