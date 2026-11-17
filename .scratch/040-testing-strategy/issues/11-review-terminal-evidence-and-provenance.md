# 11 — Review 终态证据、来源闭包与 reduced-assurance UNKNOWN 门禁

**Status:** ready-for-agent

**Blocked by:** None.

## Goal

让独立 review 的真实终态可验证、可追溯，同时把宿主无法提供完整进程枚举时的 UNKNOWN 清理能力显式建模为 reduced-assurance 门禁。review、check、integration、产品验收和设备验收保持边界。

## Authorization

本票承接用户已确认的 P0–P3 持续目标及 TL-20261111-GATE-03，授权记录见[执行决定](../records/2026-11-10-p0-p3-execution-authorization.md)。原引用的 `2026-11-11-reduced-assurance-gate-receipt.md` 未随交付保存；其收件证据仍缺失，不能据此宣称门禁已应用。保留本票 Comments 中的请求与边界，既有实际接续见[续办回执](../records/2026-11-11-p0-p3-continuation-and-cache-receipt.md)。范围限于 workflow engine 的 review evidence 与 UNKNOWN 门禁契约，不扩大产品、设备、CI 或人工 merge 权限。

## Scope

- 在既有 Store、owner/generation、固定 worktree 和 execution-status 入口内增加 review evidence 的明确 schema 与终态路径；不建立第二数据库、调度器或状态源。
- 固定 reviewer、review claim、coordinator generation、source baseline/head、rules/context identity、review report/member manifest 和原始命令日志的 hash；证据缺失、漂移、越权或自审查必须 fail closed。
- 将 `known_pid_pgid_kill0` 与指定串口 `lsof` 定义为 reduced-assurance 观察：只能证明指定 PID/PGID 的存活探针和指定串口句柄观察时刻的结果，不能证明全局无子进程、无隐藏句柄、无 sysmond/系统服务占用，也不能替代 `ps`/sysmond 的完整枚举。
- 明确 `reduced_assurance` 状态和人工边界。该状态允许继续授权的离线开发与文档/Host 工作；禁止自动 release、刷机、串口写入、设备准入、生产候选更新、PR merge 或将 reduced evidence 宣称为完整清理。UNKNOWN 占用、单串口和人工 merge 约束持续保留。
- 明确 review verdict（accepted、blocked、rejected）及其后继；accepted review 只证明 review 通过，不冒充 check、integration、PR、产品或设备验收。

## Acceptance Criteria

- [ ] review evidence schema 绑定唯一 admitted claim、reviewer owner/generation、固定 source target 和规则身份；重复提交同字节证据可安全复用，内容或身份漂移失败关闭。
- [ ] terminal/result/finish gate 能消费 review verdict，并为 accepted、blocked、rejected、reduced_assurance 生成明确后继；未满足后继不能被计划为成功或完成。
- [ ] reduced-assurance 证据显式列出 PID/PGID、串口路径、观察时间、命令、范围和人工确认项；不能把局部 kill-0/lsof 结果写成全局清理或释放 UNKNOWN。
- [ ] reduced-assurance 只放行离线开发、只读审计和文档变更；任何设备、串口写入、生产候选、自动 release、PR merge 或设备准入继续阻塞，直到完整枚举与人工边界满足。
- [ ] 负控覆盖缺失 provenance、错误 owner/generation、source/head 漂移、规则版本漂移、自审查、缺日志/hash、伪造 report、重复/冲突证据及 reduced-assurance 越权；历史记录保持原状态。
- [ ] 独立故障恢复测试证明 AI 回合结束、review 失败、reduced-assurance 等待和后继等待时，确定性引擎能保存状态并在恢复后接续；不把 heartbeat 或消息送达当成动作完成。
- [ ] 运行受影响的 workflow engine、execution-status、stop/wake、backend 和 Markdown 检查；固定提交由不同作者独立 review，唯一 writer 串行集成并复验当前组合。

## Boundaries

不直接合并 PR，不写 `develop`/`main`，不恢复 cloud CI，不释放 UNKNOWN 设备，不操作串口，不自动 release、刷机或更新 production candidate，不改变人工 merge、设备准入、单串口或既有暂停/取消决定。

## Comments

2026-11-11：确定性机制审计识别出 review 终态 evidence kind 缺口。

2026-11-11：TL-20261111-GATE-03 要求在完整进程枚举不可用时显式采用 reduced-assurance UNKNOWN 门禁；局部 kill-0/lsof 仅支持离线开发，不能解除 UNKNOWN 或设备/发布边界。先完成本设计、独立 review 和唯一串行 integration，再考虑实现；旧缺失证据继续保留为未完成。
