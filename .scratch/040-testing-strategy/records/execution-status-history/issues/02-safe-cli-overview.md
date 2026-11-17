# 02 — run 与 overview 安全接入

**Status:** resolved
**Blocked by:** [01 独立模块集成](01-execution-status.md)

## Scope

用户已确认先独立审查并集成只追加机制，再接入 run.py／overview.py。基于 01 实际集成的完整 commit 新建隔离 worktree，增加固定版本 CLI 入口和只读概览；复用同一 Store/journal，使用 execution 记录，不采用主目录 execution-status／execution-lock 草稿。

当前固定集成基线尚无 run.py／overview.py，不能从主工作区盲拷完整未版本化后端。入口只提供本次机制的显式路由；已有协调、集成、设备命令继续由现有主 checkout 后端负责，不替换或转交其执行权。协议需明确这一接入边界与实际可用命令。

## Acceptance Criteria

- [x] 实际集成 worktree 的 run.py 能路由 execution-status CLI，参数、退出码与前态 CAS／owner fence 保持原行为。
- [x] overview.py 只读展示每个 execution 的最近状态、原票、观察时间／证据限制及 coordinator owner/generation，明确区分记录观察与实时活动，不推断候选、设备 PASS 或 Matt Status。
- [x] 概览与路由不更新旧行、旧事件、ticket、设备或资源占用；未知记录或损坏不可变链显式报错。
- [x] 隔离真实 CLI 测试覆盖成功／失败路由、只读概览、旧行及 ticket 字节不变和不存在记录；相关协调回归独立运行。
- [x] 固定交付经不同原生 Agent 独立 review，串行集成后在实际 worktree／完整 commit 核对入口、协议与测试加载结果，Markdown 原始结果保留。

## Constraints

不新增 scheduler、不新增锁、不导入旧执行行、不做设备动作或恢复 Device Lab、不替换现有协调后端；云 CI 为 user_disabled／ci_passed=false。完整发布阶段设计不在本次范围。

## Comments

2026-11-08 用户在 [只追加机制优先决定](../records/2026-11-08-append-only-first-decision.md)确认此顺序。01 未完成独立审查和实际集成前，本票保持依赖等待。

## Shared history repair

独立审查067321发现索引别名可借用真实planned记录的ID/hash，令overview错误显示succeeded；父任务用同一隔离fixture也在真实execution-status history入口复现raw0。此故障由本票统一修复，范围增加`scripts/agents/execution_status.py`与`scripts/agents/tests/test_execution_status.py`：在同一只追加机制内核对真实SQLite索引key、payload身份及不可变canonical记录完整一致；两个公开入口均须拒绝别名并保持旧行／文件／ticket不变。`state.py`不改，不迁移任何旧数据，不通过重写记录修复损坏。旧独立审查／交付结果保留；新范围在实际写入前重新claim／bind。

## Resolution

2026-11-08：已固定累计source `0a271e9302ea1aef35cac541b772a0d214e97471`，delivery-43b9f0d10e054bf5b65f1ca236dd7241。旧067交付NEEDS_FIX及索引别名复现保留，不作为接入依据。不同原生Agent独立APPROVE报告SHA256 `2c63d856d39f43bacd50371ab516953fccd20345644c9149a3b9253057873677`；58 tests／0skip，原30测试未删未改，state.py未改。

正式SOURCE check-5b9b0a9b03ea4a1898bda18f9857f7e5 passed；唯一integration-178d3ae957d542b9892871416f6583f2，实际集成worktree `/Users/jiyu/.codex/worktrees/provenance-integration-20261108/ESPocket`，完整HEAD `f0fcfc26a4c94b49f647953d646cd0e26a391c8e`，owner codex-01a153ef／generation2。该版本重新12＋20＋15＋7＋4全0；run／overview help0；实际overview0、所有对象行查询前后相同、原设备／operation哈希相同。

真实执行观测保留旧stale，修复任务在新票据哈希／claim下重新准入，并以不可变正式check记载succeeded；只表示Host检查动作。Markdown原命令1仍因基线039 Spec缺失，不宣称全gate／候选／发布或设备通过。详细见[安全入口实际加载记录](../records/2026-11-08-safe-entry-integration.md)。
