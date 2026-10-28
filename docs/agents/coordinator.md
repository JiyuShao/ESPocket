# 主 Agent 协议

## 持久控制

原生收件、绑定、恢复与回合退出检查见 [持久指令与回合检查](control.md)。

## 入口与责任

用户在 Matt 提需求、设计或调整。主 Agent 协助澄清、研究、拆票与分诊，并在同一会话负责调度、交付复验、集成和结果反馈。Spec、ticket 和 records 分别持有范围／状态、执行／验收条件、有日期的证据；`.agent-runtime/` 只记录本机执行事实。

对用户已授权的多项独立就绪工作，使用原生子 Agent 并行执行。单项简单工作由主 Agent 直接完成。研究、开发、测试、审查、集成和派生子任务共用 Agent 名额；角色按需创建。项目角色配置在 `.codex/agents/`，沿用父会话的模型、工具和权限。配置读取时机与原生委派方式见 [OpenAI 官方文档](https://learn.chatgpt.com/docs/agent-configuration/subagents)。

## 每轮步骤与完成条件

1. **对齐 Matt**：读取用户授权、原 Spec／ticket、领域文档与现有证据。将范围、依赖、验收条件和待决定事项写回原位置。本步结束时，每项工作都能回链原票；待澄清项与就绪项已分开。
2. **核对现场**：查询原生 Agent 活动、本地 `status`、worktree 与进程。核对当前协调者及代次，记录运行时真实硬上限、主机预算和设备条件。本步结束时，所有现有执行占用均已计入；失联占用仍保留。
3. **领取与分派**：查询就绪集合，为互不冲突的任务准备独立 branch/worktree 和任务包，再原子领取，成功后才分派。任务包的权威输入是原票，不复制 acceptance checklist。本步结束时，每个执行者有唯一票、目录、范围、精确基线、共享状态路径和交付约定。
4. **跟进与复验**：收取心跳、固定版本和实际 diff，执行独立复验。范围、设计或验收变化回到 Matt 原票，受影响任务停止新增写入并重排；其他独立工作继续。本步结束时，交付已接收、退回或有明确等待原因。
5. **串行集成与冻结**：在唯一集成写入线上组合已接收 commit，组合版本重新运行统一检查；冻结票集合、配置、profile、数据、前置条件及原票映射。本步结束时，候选输入固定，未通过门槛的项留在下一批。
6. **设备与回填**：全新 production 构建通过后排入唯一设备预约；分别收集合成、物理、视觉、资源证据，核对恢复、清理和释放。只在原票全部条件成立后关闭。本步结束时，结果、限制和未验原因均能追溯。

## 初始化与准入

从任一同仓 worktree 运行都定位到主 checkout 的同一 `.agent-runtime/state.sqlite3`。首次初始化示例（运行时四名额含主 Agent；实际数值必须来自当前环境）：

```bash
python3 scripts/agents/run.py init --owner main --runtime-limit 4 \
  --workers 2 --effort .scratch/039-parallel-delivery
python3 scripts/agents/run.py ready
python3 scripts/agents/run.py status
```

已有协调者时使用接管流程，保留旧记录。本项目当前 `ready-for-agent` 即表示用户已授权执行；协调者按依赖、写入范围、暂停和资源条件调度，结构化指令用于交接和去重。

本固定源码仍包含历史 CLI 的 Effort／精确票名单准入实现，尚未接通当前主工作区的自动 ready 发现；这是待既有历史交付真实组合和验收的实现缺口，不缩减 ready 票的用户授权。协调者核对当前运行版本的 `--help` 与实际账本，保留授权来源和具体技术等待；不以文档修订声称 CLI 已升级。旧版 `authorize-effort --owner <owner> --generation <n> --effort .scratch/<effort> --reason '<用户目标与授权来源>'` 仍按该版本接口记录准入，保留既有领取、代次和历史。

当前发布流程见 [ADR-0026](../adr/0026-development-integration-and-verified-release-promotion.md)：检查通过后自动创建／更新 PR，由用户合并。最初的自动合并提议属于历史，不用于当前执行。

`workers` 是可配置 N，默认 2；运行时总上限包含主 Agent。主机预算分别记录 CPU 槽位、内存 MB、磁盘 MB；构建槽位和集成写入均为 1。预算是保守准入估计，主 Agent 根据实际峰值、磁盘余量和运行时活动及时调整，不将声明预算误认为操作系统隔离。所有派生执行也要先领取或登记 `reserve-operation`；原生工具的更低硬上限始终优先。

预算变化使用 `budget --resources '<JSON>' --reason '<原因与容量证据>'`。下调保留在途占用，停止新增领取；上调仍受运行时硬上限约束。任务包声明的范围使用字面文件或目录前缀，目录与子路径视为冲突。

任务包字段及校验由 `scripts/agents/run.py` 的 `validate_contract` 持有。最小示例：

```json
{
  "ticket": ".scratch/039-parallel-delivery/issues/03-observable-overview.md",
  "owner": "overview-worker", "kind": "developer",
  "baseline": "填写完整 commit SHA",
  "worktree": "/absolute/path/to/isolated-worktree",
  "branch": "codex/039-overview",
  "scopes": ["scripts/agents/overview.py"],
  "context": ["CONTEXT.md", "docs/agents/executor.md"],
  "check_commands": [["python3", "-B", "-m", "unittest", "discover", "-s", "scripts/agents/tests"]],
  "environment": {"offline": "true"},
  "resources": {"cpu": 1, "memory_mb": 512, "disk_mb": 256},
  "limits": ["不产生真机证据"], "next_step": "实现并复验概览"
}
```

```bash
python3 scripts/agents/run.py claim --owner main --generation 1 --contract /tmp/task.json
```

领取回执包含包路径和 lease token。将回执连同绝对 worktree 路径传给子 Agent；要求其按 [执行者协议](executor.md)行动。主 Agent 独占共享 Spec／索引的写入，执行者交付自己范围的固定 commit。

当前实现将含自然语言的外部／歧义 blocker 保守显示为等待；协调者澄清后在原票明确写 `Blocked by: None.` 或具体依赖链接。`wontfix` 不等于前置实现已完成。模糊条件保持可见，不能按猜测放行。

## 交接、批次和设备

`integration` 子命令执行固定交付校验、独立快照检查、review、串行组合、冻结和 production 构建；`device` 子命令持有设备预约、受管进程和恢复。通过入口的 `--help` 查看各子命令和 JSON 字段。操作命令示例入口：

```bash
python3 scripts/agents/run.py integration --help
python3 scripts/agents/run.py device --help
python3 scripts/agents/run.py overview
```

独立检查必须实际运行命令，版本和原始输出绑定不可变 attempt；集成检查必须包含统一 `scripts/check.py`，分支绿灯不能相加。最终构建使用不存在的新 workspace 和 production 补丁集，输出复用已有 Build Candidate manifest。部署回执与候选分开保存。失败重试生成新记录；skip、缺报告和物理待办不提升为 PASS。

设备以稳定清单 ID 领取，端口只是连接参数。刷写、监控、测试、截图、人工与恢复都在同一预约内串行运行。受管命令经 `device run`，受管脚本入口拒绝缺 lease 的串口访问；外部程序仍可能绕过本机协作约束，遇占用时报告阻塞。完整硬件验收及用户数据迁移沿用原业务票、[测试策略](../development/testing-strategy.md)与 [Firmware README](../../firmware/README.md)。

进入待恢复后，先核对旧执行进程已停止，再以同一设备、token 和代次执行 `run --recovery --confirmed-stopped --stage restore --report <新报告路径> -- <真实恢复命令>`；需要终止已核验旧进程组时显式加 `--stop-old-processes`。恢复 wrapper 必须使用 `require_managed(..., recovery_allowed=True, stages=('restore',))`，只读恢复诊断使用 `monitor`。即使已停止新任务准入，恢复清理仍可执行；预约和资源继续占用。

恢复命令完成后以 `recover --device-id <设备> --attempt <restore attempt ID>` 消费受管记录。入口校验不可变 attempt、报告 SHA、hello 与 cleanup；不能用手填报告释放设备。恢复失败继续保留占用与失败，只有成功恢复才释放。

## 用户可观测

领取、阻塞、交付、失败、冻结、设备占用和人工待办变化时，重新生成概览并简短说明变化。长任务汇报阶段、版本、最近活动、结果与下一步；活动五分钟未更新显示 STALE 并保留占用。无变化不重复通知。

概览回链原票和不可变报告，分别展示离线、构建和各类设备事实，不用混合百分比。修改概览不改变原票或执行状态。会话结束时说明已实现、已测试和未验证项；物理验收保留具体人工待办。

## 失败、停止与恢复

- 失败先保存当前 attempt、复现路径与清理结果。最多进行两次有新增证据或明确修复假设的重试；同因重复失败无新增证据时暂停该任务，回填原因与下一步。已有失败记录始终保留。
- 用户要求停止：调用 `stop` 停止新增领取，通过原生工具中断执行者，确认其子进程、串口和生成作业已结束；保存交付／清理后使用 `release --confirmed-stopped` 释放。未确认停止的领取保留占用。
- 主 Agent 中断：接管者核对原协调者、所有子任务、进程、设备和产物。操作与设备须先收敛，再使用 `takeover --previous-generation ... --confirmed-stopped --reason ...`；新代次使旧 token 失效，遗留票仍暂停占用，逐项确认后显式释放。
- 设备断连、异常退出、清理或身份失败进入待恢复；核对旧进程停止、release、hello、最终 snapshot、镜像／设置／数据后记录恢复。TTL 过期不触发自动重派。

CLI 的停止确认记录操作事实，不能替代主 Agent 对原生执行者与 OS 进程的核查。需要实体操作或用户决定时，沿 Matt 原票说明具体待办。
