# 07 — 开发集成、发布验收与主线晋升迁移

**Status:** wontfix

> 039 用户取消／退休后的范围收敛；原历史结果、未验条件和业务／设备责任保留。此状态不是验收通过，也不授权新增039实施。
**Blocked by:** None.

## Scope

落实 [ADR-0026](../../../docs/adr/0026-development-integration-and-verified-release-promotion.md)与[主 Agent 协议](../../../docs/agents/coordinator.md)的 feature → PR → develop → 固定 release → PR → main 流程。保留现有唯一集成写入、固定交付、不可变候选和设备预约机制；不重建 039/02 的编排工具或 040 的测试体系。

## Implementation Plan

1. 核对现有协调者、活动领取、worktree、未提交工作、origin/main 与首批 PR 的真实版本，保存可核验基线。安全衔接在途工作，避免重复开发或抢占主聊天。
2. 从核对后的 main 建立 develop，适配 PR/CI 触发、base/head 版本记录和远端规则检查。当前首批 [PR #1](https://github.com/JiyuShao/ESPocket-Private/pull/1)若仍未合并，复用并改为 develop base；若状态已变，记录差异并重新组合，不能回退或改写 main 历史。
3. 从固定 develop 版本创建 release/<batch> 并绑定产品候选和原验收清单。验证 develop 后续提交不会进入当前验收批次；验收修复回流 develop，候选变化生成新证据。
4. 实现或接入晋升门禁：规定证据齐备、身份一致、实际合并组合有效且远端保护通过后自动创建或更新 PR，默认交由用户合并。晋升保留已验证内容和产物关联，不新增第二次人工验收；GitHub 既有审批要求仍单独满足。
5. 更新相关指南与批次记录，运行离线回归和适用 CI。真实设备部分按既有预约与后续设备安排完成；没有设备保持未验。

## Acceptance Criteria

- [ ] 原有工作及历史证据保留，develop/任务/集成/release 各自基线、目录和权限边界可追溯。
- [ ] 首批 PR 的目标迁移有真实 base/head、diff、检查和远端状态证据；没有直接写 main 或绕过远端门槛。
- [ ] 离线测试覆盖冻结 A 后 develop 推进 B/C、仅晋升 A、验收修复回流，以及 base/head 或组合内容变化后旧证据不放行。
- [ ] 缺少物理证据、候选身份漂移、重新构建产物不符、必需检查失败或远端保护不可用时保留候选并展示具体原因。
- [ ] 验收齐备且版本有效时自动创建或更新晋升 PR，交由用户合并；记录 PR URL、base/head、实际 merge SHA（合并后）与验证产物的关联。
- [ ] 协议、测试策略、CI 与续跑提示词不再把离线通过直接等同进入 main；变更和限制写入 records。

## Resolution

2026-10-20 的初始记录仅授权文档落盘，并将 ready 描述为具备执行说明；该限制作为历史保留。当前规则以 [ADR-0026](../../../docs/adr/0026-development-integration-and-verified-release-promotion.md)和[主 Agent 协议](../../../docs/agents/coordinator.md#初始化与准入)为准：本项目 `ready-for-agent` 即用户已授权执行，默认自动创建／更新 PR，由用户合并。实际领取、远端保护、独立复验和发布／设备证据分别核对，ready 不替代验收。

本源码保留该历史票的范围和验收条件；本次合并不关闭原票，也不导入其他 checkout 的日期结果或将其当作当前状态。

历史远端前置与当时的等待事实见 [2026-10-24 PR 阻塞记录](../records/2026-10-24-pr-blocker.md)。
