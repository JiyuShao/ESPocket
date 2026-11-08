# 08 — 固定输入与原子准入

**Status:** ready-for-agent

**Blocked by:** None.

## Goal

沿同一Store/owner/generation修复新claim的实际输入和原子执行观察，为全局ready工作流提供安全准入。

## Scope

run.py和必要共享模块/测试：canonical develop+rules manifest；从assigned worktree而非dirty primary验证ticket、context、manifest；新claim与初始execution同事务；退休039不再自动authorize或claim。协议和测试同步，不增加独立调度器，不修改旧不可变记录。运行时活动控制字段需沿既有受控入口收敛，既有设备UNKNOWN占用不改变。

## Acceptance Criteria

- [ ] 固定manifest绑定canonical develop、实际assigned HEAD和规则hash；不存在/篡改/错误版本失败关闭。
- [ ] ticket/context只接受assigned worktree实际文件；primary有而assigned缺失、不同、路径逃逸、错误仓库/HEAD均有真实负控。
- [ ] 每次新claim成功返回关联execution；失败注入证明claim、execution和资源准入同事务回滚，无初始化/发布副作用绕过。
- [ ] 退休039从新准入与当前控制投影排除，历史records和未知设备预约保持，其他ready Effort仍可发现。
- [ ] 原后端覆盖保留、完整backend和Markdown通过；固定交付经独立review、当前组合原scripts/check.py与真实PR交付，人工merge。
- [ ] 配置保存、运行时加载、未来after-turn/15分钟恢复和30分钟TL监督证据分别报告；未验证者保持pending，不新增第二调度器。

## Notes

本票由Orchestrator进行准入和票据/共享Spec写入，专业开发仅修改指派源码/测试范围；独立review和唯一integration另行准入。
