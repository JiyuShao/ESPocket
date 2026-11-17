# 移除旧 Execution Status 字段决定

日期：2026-11-09

用户确认：旧 `execution_status`、`resume_status`、`legacy_blocked` 和旧 `blocked` 主状态不保留；已有事实如需继续使用，先转换到新 `delivery_stage`、`execution_observation`、`resume_stage` 等字段。

## 核对结果

当前共享 `.agent-runtime/state.sqlite3` 中 `execution-status` 和 `execution-lock` 均为空，没有在途执行记录或旧字段需要迁移、删除或释放。

## 执行结果

- 新记录只写新字段；旧字段和旧 CLI 参数不再接受。
- 旧形状记录被明确拒绝，防止两套状态同时运行。
- `overview` 只读取 `delivery_stage` 和 `execution_observation`，不再回退读取 `execution_status`。
- 历史 ADR／records 保留为不可变决策历史，但不参与运行时读写。
- 未操作设备、串口、候选、云 CI 或 Orchestrator 运行时绑定。
