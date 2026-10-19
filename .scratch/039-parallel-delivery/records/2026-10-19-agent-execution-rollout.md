# 2026-10-19 — Agent 执行机制实施

## 授权与范围

用户授权实施 Agent，保留 Matt 作为需求、设计、分诊与验收入口。本轮实现本机协作机制，不选择尚未确认的首轮业务组合，不连接设备、不刷写或清除用户数据。

[01](../issues/01-task-contract-and-ready-set.md)持有任务准入与协调协议；[02](../issues/02-isolated-integration.md)持有固定交付、复验、集成和构建编排；[03](../issues/03-observable-overview.md)持有只读概览；[04](../issues/04-device-ownership.md)持有设备入口。真实 production 候选由 [06](../issues/06-production-candidate-validation.md)持有，业务并行与物理演练由 [05](../issues/05-unified-acceptance-pilot.md)持有。

## 实施结果

- 项目角色位于 `.codex/agents/`，主 Agent 和执行者按 `docs/agents/coordinator.md`、`docs/agents/executor.md` 执行。角色继承会话模型与权限；新配置的读取时机由运行时决定，当前会话不声称已热加载角色配置。
- 默认两个执行名额，当前已知运行时总名额为四个，包含主 Agent；研究、开发、测试、审查和派生任务共同占用。完整构建与集成写入分别限制为一项，设备同时只有一个预约。
- 所有 worktree 共用主 checkout 的 `.agent-runtime/state.sqlite3`。原票仍持有责任和验收，运行库只保存领取、代次、资源、事件和不可变记录引用。
- 任务领取核对原票状态、依赖、精确基线、独立 worktree 根、字面写入范围、容量与协调者代次。失联保留占用；范围变化、停止和接管均要求核对旧执行及清理。
- 固定交付绑定真实 diff 与检查；复验运行独立精确快照；集成只有一个写入者；冻结与构建核验配置、profile、数据条件、manifest 和日志 hash。缺项、漂移、失败或过期证据不产生通过。
- 设备预约覆盖预检、部署、监控、测试、截图、人工和恢复。已有五个串口入口接入预约校验；受管命令按进程组和连接锁串行。异常和无法检查的进程进入待恢复，不按 TTL 释放。
- HTML／Markdown 概览按来源重新生成，回链原票、固定版本、不可变记录、设备与人工待办；失败逐次保留。Host、构建、合成输入和物理证据分别展示。

## 实际并行实施与限制

引导阶段使用原生子 Agent，隔离分支 `codex/039-agent-integration` 与 `codex/039-device-ownership` 分别实施交接／集成与设备入口，主会话实施共享状态和概览。两个固定交付为 `acb25f408703980d06afe00ef2acc7c74694b681`、`140c6368b1ee11eccc36b7c3fc010ed989b647ed`，已分别整合为 `fdad730`、`6b7af14`。

这证明工具实现可隔离并行交付；机制当时尚未建成，引导任务没有使用新领取库，不冒充 05 要求的真实业务试运行或吞吐测量。旧音频、Assistant 与其他工作区的业务改动未合入。

## 验证记录

初轮 55 项 Agent 离线测试通过，受沙箱进程检查权限限制跳过 12 项。启用受控进程检查权限后，最终 **64 项 Agent 测试全部通过，无跳过**：协调／投影 14 项、交接／集成 30 项、设备 20 项。

完整 `python3 scripts/check.py` 通过，包含文档、生命周期 parser、Agent、所有组件／App 及 `firmware/test/host`。该次统一运行共 473 项测试，其中 Agent 为修复前的 56 项；最终修复整合后另行复验上述 64 项，不将两次运行相加冒充同一版本的总数。现有系统组件有 1 项明确不适用的 Settings registry override 检查跳过；Host 的 255 项有 2 项因本次 Python 缺少 `littlefs` 包跳过。其余全部通过。该 LittleFS 测试环境限制与本轮代码无关，不能当作数据迁移已验。

最终整合后，设备 CLI 3 项、资源检查 7 项与生命周期 parser self-test 也重新通过。Markdown 检查通过（532 文件），`git diff --check` 通过，五个角色 TOML 及项目并发配置解析通过。本轮无图或图布局变更，未运行图检查。

审查并修复以下边界，均有离线回归：通用 operation 释放绕过设备预约；状态入口未投影异常进程；失败后恢复命令也被预约拒绝；长 Git merge 持有 SQLite 写事务阻塞设备 fencing。恢复修复 `03298740`、集成锁修复 `1de90f4` 分别整合为 `e48cb03`、`5f23dd3`。

测试使用临时 Git 仓库、独立 worktree、真实受控子进程和构建替身。替身只验证编排，不形成 ESP-IDF 构建、部署、真机合成输入或物理通过。

## 本地运行与可观测

已初始化本轮范围 `.scratch/039-parallel-delivery`，协调者 `codex-01a1524c`、代次 1、默认执行名额 2、运行时总名额 4。后续用户授权的新 Matt Effort 可以通过 `authorize-effort` 追加，不重置在途工作。收尾审查的两个派生执行已登记并释放，当前没有活动领取、派生作业或设备预约。

只读概览位于主 checkout 的 `.agent-runtime/overview.html`，执行 `python3 scripts/agents/run.py overview` 重新生成。原票、派生执行、预算、失败、集成记录、日志完整性和人工待办均可追溯。自动打开本地 HTML 被浏览器 URL 策略拒绝，未执行浏览器视觉预览；HTML／Markdown 生成与数据投影已离线验证。

两份本轮隔离 worktree 的交付都已整合、目录干净。应用归档入口返回“Sign in before archiving this worktree”，因此保留原目录和附件，没有绕过归档机制手动删除。

## 未验与后续

Production 完整构建、真实业务两线并行、设备竞争／中断／恢复与物理验收均为 NOT_RUN。06／05 保留未完成；首轮仍需原业务票、固定候选输入、profile、数据前置条件和人工范围。没有设备预约，也没有发布或推送。
