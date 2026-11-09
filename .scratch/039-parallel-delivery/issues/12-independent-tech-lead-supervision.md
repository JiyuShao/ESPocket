# 12 — Tech Lead 独立监督与故障接续

**Status:** resolved
**Blocked by:** None.

## Scope

落实用户「可以的 Tech Lead 关注机制上的问题，帮我搞一下吧」的明确授权，接通独立于 Orchestrator 执行回合的 Tech Lead 监督 heartbeat。授权及当前设计见[监督决定](../records/2026-10-24-independent-tech-lead-supervision.md)。保留两个长期聊天、唯一 Orchestrator、既有 SQLite 与设备预约；监督循环只读执行事实并交接恢复指令，不领取业务任务、修改调度所有权或直接操作设备。

本票承接 039/10 已验演练之外的独立监督缺口，保留原验收历史。现有 `espocket-loop` 继续执行，新 Tech Lead heartbeat 专门监督机制。宿主离线、共同服务故障和强制退出 hook 未验证的限制必须分别说明。

## Implementation Plan

1. Orchestrator 接收本票并维护 Spec 索引；Tech Lead 通过原生自动化接口创建或复用绑定自身聊天的监督 heartbeat，核对实际配置，不直接编辑 automation.toml。
2. 在现有控制模块提供只读监督投影，结合真实原生快照和当前账本，区分正常活动、已说明的外部等待、提前结束且有可执行动作、失败未接续、已完成未收件及未知占用。Tech Lead 不使用 owner 写接口记录观察；监督备忘与输入放在既有 ignored `.agent-runtime/`，不成为第二个调度账本。
3. 为恢复动作生成稳定故障指纹及交接编号，保存发送／回执／实际进展、退避和重试次数。活动长构建不凭时长判失效；暂停与人工条件保留。未确认执行结束不得重派、清理或释放设备。超时只触发核查。
4. 补齐 `team.md`、`tech-lead.md`、`control.md`、必要角色配置及协调协议，明确 Tech Lead 监督与 Orchestrator 执行边界；原票／Spec／执行账本单写规则保持。监督检查发现机制缺陷时自动交给 Orchestrator 修复，安全与范围取舍提交用户。
5. 先用隔离 fixture 验证停滞、失败、消息失败、重复唤醒、过期证据、正常长任务、外部等待与去重，禁止为测试停止真实构建或设备操作。再记录本机真实监督接收及无新增用户消息的下一自动回合触发、核查与接续证据。
6. 固定交付、独立检查和自动 PR；本机配置启用、模拟判定通过、真实跨回合监督和完整修复验收分别记录，不提前关闭未验条件。

## Acceptance Criteria

- [x] Tech Lead 与 Orchestrator 的两个 heartbeat 均有实际 ID、目标和周期；没有第三个长期聊天或第二个调度权威。
- [x] 监督入口只读执行账本、使用真实且有时效的原生状态，未知结果保留，现有预约与暂存区不变。
- [x] 提前结束、失败无后继、未收交付能够产生具体恢复动作；正常长任务、暂停和外部等待不会被错误重派。
- [x] 故障指纹、交接回执、重试退避与实际进展可恢复，重复唤醒不重复派工或设备写入。
- [x] 至少一次当前 Tech Lead 回合结束后的原生定时触发，无新增用户救援消息，核对 Orchestrator 并保存真实证据；模拟注入结果单独标明。
- [x] 代码交付经适用测试及独立检查，协议 Markdown 检查通过，固定版本和实际 PR 可追溯。


## Resolution

已授权实施。独立监督启用与实际运行证据由日期记录追加，全部条件满足前不关闭。

- [2026-10-25 supervision CLI contract fix](../records/2026-10-25-supervision-cli-contract-fix.md)


2026-11-02 接续：用户停用收费云 CI 决定已应用于本票当前 gate，ci_passed=false，旧 billing 等待仅属历史；原本机／独立审查／组合及适用设备门槛保留。源码发布谱系与剩余条件见[当前前沿与设备诊断记录](../records/2026-11-02-execution-frontier-and-device-diagnostics.md)，不以代码合并替代本票全部运行验收。

- [PR CI 交付机制证据](../records/2026-10-25-pr-ci-delivery-mechanism.md)

- [原生身份与执行循环证据](../records/2026-10-26-orchestrator-cycle-0620-identity-gate.md)


逐条件对账见[2026-11-02 当前前沿记录](../records/2026-11-02-execution-frontier-and-device-diagnostics.md)。仅勾选已有实际回执的条件，完整验收与未满足项保留。


2026-11-02 原六项验收逐条复验完成：独立报告 `/private/tmp/espocket-03907-12-acceptance-audit-20261102/acceptance-audit.json` SHA578dc5f577f5ffd15c4688891c44b96f4972351b71d88f14debb403b759136f5，父核验8项审计文件及真实原生完成回执后对账结案。29行历史源码经独立检查／当前组合与已合并PR谱系可追溯；after-turn的实际触发和read Orchestrator与前一回合handoff分别取证，不错配。当前Tech Lead配置ACTIVE且周期180分钟，prompt中历史30分钟保留而未擅改；espocket-loop当前配置view只渲染卡片，本票沿原始ID／目标／周期和真实heartbeat证据验收，不声称重新枚举了scheduler配置。

本票结案不表示每个后续恢复故障均已解决，不证明强制Stop hook已加载、跨会话历史后代闭包、物理／视觉／250ms或设备最终设置恢复；这些原有证据限制继续有效。最后Markdown复查是本次文档变更的必需后继；详见[当日条件矩阵](../records/2026-11-02-execution-frontier-and-device-diagnostics.md)。
