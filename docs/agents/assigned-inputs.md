# 固定输入与新任务准入

本协议用于新 claim、canonical develop 变化和已授权规则更新。它复用原 `.agent-runtime/state.sqlite3`、Owner/generation 和资源预约；既有 claim 与不可变历史沿原身份接续。命令参数以 `python3 scripts/agents/run.py inputs --help` 及其子命令帮助为准，扩展入口的顺序是 `inputs --root PRIMARY ...`。

## 1. 固定规则来源

先核对同仓实际 `refs/remotes/origin/develop` 的完整 SHA、当前 Owner/generation 和已接受来源。通过 `inputs configure` 明确保存 canonical develop、rules commit、原因和规则文件摘要。rules commit 在 canonical 之后时，显式提供已接受的 dependency commit，并验证 canonical → dependency → rules 谱系；SOURCE 接受不等于远端合并。

此步骤只在现有同代次协调者明确接受规则后执行，保存返回 policy hash。配置成功只证明策略已保存；后续新 claim 的实际输入校验另行完成。canonical ref 或 Owner/generation 变化时先重新核对并配置，再准入。

## 2. 校验 assigned worktree

准备独立同仓 worktree 和任务包，绑定实际 HEAD、branch、原票、context、范围与预算。在任务包 context 中列入本协议及本票需要的领域文档。所有协议和实施上下文都从 assigned worktree 的固定提交读取；活动 tracker 的较新状态只用于分诊对账，不能用 dirty 主工作区文件充当已加载规则或覆盖固定输入。

先用 `inputs create --contract ... --output ABSOLUTE_JSON` 生成新 manifest，把返回的 `{path, sha256}` 写入任务包 `inputs_manifest`，再 `inputs validate --contract ...`。实际 assigned ticket/context/规则必须存在、为普通文件且与固定提交相同；错误仓库、根目录别名符号链接、HEAD/branch 漂移、路径逃逸、缺失、篡改、错误版本或 policy 漂移均拒绝。完成条件是同一任务包获得真实校验结果；计划消息或主工作区相同文件不算加载。

## 3. 原子领取与原生执行

使用已接受实现的既有 `claim` 入口领取。成功回执必须同时包含 claim 和关联的初始 planned execution；两者和资源准入在同一事务，任一步失败保留原错误并回滚本次写入。既存不可变文件不属于失败尝试的清理范围。

领取后派发专业 Agent，核对当前原生回合实际 cwd/HEAD/branch/clean 与任务包，再按持久控制接口绑定。planned 只表示已准入，不表示 native 已启动；running 需要真实活动证据。健康长任务继续跟进，失联/未知保留占用及恢复条件。

## 4. 退休范围与验收

039 保留 Spec、票据、records 和旧不可变执行历史，新授权、claim 和 ready 发现排除该退休 Effort。当前 control 仍含039时，由同代次 Owner 通过 `inputs migrate-retired` 保存原因并迁移 coordinator/managed-efforts 投影，核对前后差异；设备 UNKNOWN 与旧预约保持原身份。

机制交付须保留原测试断言，并通过新增真实入口负控、失败回滚、完整 backend、独立 review 和实际组合完整检查。配置保存、当前实现/策略实际加载、未来原生唤醒分别验收；本协议不将配置或 SOURCE 测试提升为组合、production 或设备通过。
