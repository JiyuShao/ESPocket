# 2026-11-08 — 原 goal 执行与低频监督配置

## 决定与边界

用户经侧聊转交 `SIDE-DECISION-GOAL-SUPERVISION-20261108-01`，批准原 Orchestrator 使用原 goal 持续派工、收取、集成和补位，取消高频业务定时轮询；原 Tech Lead 每 30 分钟监督和异常恢复。不新建聊天、调度器或账本，不重启健康任务，不扩大设备授权。原票及最新轻量刷机决定优先，不恢复旧授权门槛。

权威执行仍为本机普通聊天 `01a153ef-5bce-7053-bb82-44315bc10c87`，owner `codex-01a153ef`、generation 2；Tech Lead 为 `01a15926-ac26-7ae3-b4d3-430833763aa8`。健康活动回合不重复发送继续；明确外部阻塞无变化不重试，条件改变才恢复。goal blocked 不是完成。

## 配置保存证据

- 通过受支持 `automation_update` 更新原 `tech-lead` 为 ACTIVE、每 30 分钟，绑定原 Tech Lead；返回 `Updated automation in the app`，实际配置文件复读一致。未直接编辑 automation.toml。
- 原 `espocket-orchestrator` 配置复读为 PAUSED、原目标聊天不变；保留关闭，不创建新自动化。
- 本机 automations 目录仅枚举到上述两个入口，没有 `espocket-loop` 文件。历史名称不作为生效调度器证据；`automation_update view` 只返回渲染卡片，不能证明入口存在或启用。
- sandbox 内 `launchctl list` 返回 1；受支持的只读提权复核返回 0，当前 launchctl 列表没有名称含 espocket 的服务，三个标准 LaunchAgents／LaunchDaemons 目录也没有同名 plist。此范围未发现重复入口，不据名称搜索声称排除所有可能的系统任务。未新建系统定时器。

## 本轮监督与加载验收

原 Orchestrator 回合 `01a1ba66-2377-73e3-858e-856665be0434` 已核实 inProgress；实际 worktree 为 `provenance-integration-20261108/ESPocket`，初始 HEAD `5c1a243a90af141948a37467ed419d9e9ac648eb`。已实际派发 023 worker 与只读候选审计；审计已交付，023 在途。此次配置验证只读取这些已有证据，没有为验证停止、重启任务或触碰设备。

本 Tech Lead 的 goal active 不作为 Orchestrator goal 证据。现有 `get_goal` 只查询调用聊天，无目标 thread 参数；无法从此聊天设置／查询另一聊天的 goal。已沿原聊天要求 Orchestrator 用自己的工具返回原 goal 状态。取得回执前，执行侧 goal 接入保持待核验；普通原生在途回合不能替代它。

主 checkout 已更新启动契约、Tech Lead 与控制协议。实际 managed worktree 尚需由原 Orchestrator 在现有唯一集成线核对并加载这些具体字节，不能以主目录存在或消息送达宣称已加载。未来第一次真实 30 分钟触发也尚待取证，配置保存不等于定时触发通过。

## 接续与验证

Tech Lead 已将具体文档路径及 SHA-256 交给原 Orchestrator 加载；原生回合 `01a1ba76-e755-78a3-81a1-8381a2677486` 已收到并开始核对，尚不算实际加载完成。Orchestrator 单写活动票／Spec／执行账本，按本记录补原票链接和实际加载、goal 回执。

主 checkout 的 `python3 scripts/docs/check.py --markdown` 实际退出 0：`documentation check passed: 742 Markdown files`；`git diff --check` 退出 0。此结果只证明文档检查，不证明 goal 或定时器运行。本记录不关闭 039 原票，不扩大机制工程。
