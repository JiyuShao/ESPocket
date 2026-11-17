# 11 — Device Lab 长期聊天与设备验证接入

**Status:** wontfix

> 039 用户取消／退休后的范围收敛；原历史结果、未验条件和业务／设备责任保留。此状态不是验收通过，也不授权新增039实施。
**Blocked by:** None.

## Scope

落实用户确认的独立 Device Lab 长期聊天，负责真机验证与实际体验反馈。沿用同一 Orchestrator、账本、预算、设备预约、验收与自动 PR 流程；不建立第二调度器或定时器。授权及接入证据见[配置记录](../records/2026-10-24-device-lab-setup.md)，聊天首次报到与只读占用核对见[接入观察记录](../records/2026-10-24-device-lab-onboarding-01a16d72.md)。正式业务验收继续由 [05](05-unified-acceptance-pilot.md)及对应业务票持有，本票不替代其物理结论。

## Implementation Plan

1. 保存既有工作基线，补齐项目入口与 Device Lab 协议，创建用户可打开的普通 ESPocket 项目聊天并记录实际 ID。
2. 核对聊天职责、项目、协调者代次和设备现存占用，验证与同一 Orchestrator 双向交接；Orchestrator 单写共享 Spec、活动原票与调度状态。
3. 接收用户已连接设备的事实，核对实际端口、设备身份、当前镜像与有效 production 候选。缺候选只阻塞依赖它的正式验收，可按合规 diagnostic 任务完成受管身份与健康检查。
4. Orchestrator 提供固定设备任务与资源预约，由 Device Lab 执行首个适用检查，回传不可变报告、证据限制、清理恢复与后继步骤。消息失败时沿持久 records 和既有 loop 接续，已在途任务不重复执行。
5. 回填真实接入与首检证据，检查文档和既有暂存内容；将本批配置按适用检查与复验后自动提交 PR。

## Acceptance Criteria

- [ ] Device Lab 普通项目聊天已创建，真实 ID、项目与角色读取回执可核查，现有调度所有权保持。
- [ ] 根入口、项目配置与设备协议一致，设备任务、反馈、原票写入及失败接续责任明确。
- [ ] 与既有 Orchestrator 的设备交接实际收到回执，任务／占用计入现有预算且没有重复设备执行。
- [ ] 首个受管设备检查产生真实身份／镜像或具体失败证据，清理恢复与预约最终状态可核查；正式验收与诊断的证据边界保留。
- [ ] Markdown 检查通过，原暂存内容保留，固定配置交付与实际 PR 链接可追溯；尚未完成的业务验收继续留在原票。

## Resolution

已授权配置和首轮接入，实际聊天、设备执行及 PR 状态由日期证据回填；未提前宣称物理验收通过。

2026-10-24 check correction: the initial delivery metadata listed an unexecuted pytest command. Correct observed evidence and separate E2E/tamper results are recorded in [device transition check correction](../records/2026-10-24-device-transition-check-correction.md); the original immutable delivery record remains unchanged.

## 退役决定（2026-10-24）

用户撤销 Device Lab 长期普通聊天。原聊天在安全点交接后不再领取新任务；设备预约、备份、失败证据和恢复责任保留。后续由 Orchestrator 按需派发 Device Operator 原生子 Agent，用户反馈经 Tech Lead；本票历史接入证据继续有效。
