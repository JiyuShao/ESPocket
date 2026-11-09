# Delivery Stage / Execution Observation 设计变更

日期：2026-11-09

用户确认后台需要正式数据层，但不新增独立服务器、常驻后台服务或第二个调度器；其余设计决策全部同意。

## 决策

- 用户可见主状态为 `Delivery Stage`：待开发、执行中、待合并、待生成候选、待验收、验收中、完成。
- `已暂停` 保存恢复阶段并在安全点释放资源；`已取消` 永久终止。
- `Execution Observation` 保存 planned、ready、running、blocked、stale、succeeded、failed、cancelled。
- 待用户决策通过 `execution_observation=blocked`、`waiting_for=user` 和 blocker 详情表达。
- AI 只负责需求理解、优先级和执行前沿建议；正式代码负责状态、依赖、owner/generation、资源锁和证据准入。
- 只有 candidate、验收证据有效且没有未清阻塞时，Delivery Stage 才能进入完成。
- Host 失败允许在新增证据或修复假设下有限重试；设备和外部依赖不因超时自动重试。

## 落地范围

本次更新覆盖 `scripts/agents/execution_status.py`、只读 `overview.py`、执行协议、ADR、术语和隔离回归测试。既有 `Store`、claim、integration、build、device 记录和旧 `execution_status` 字段保留兼容读取；历史记录不迁移，真机、串口、云 CI 和 Device Lab 均未操作。

## 验证

隔离测试覆盖主阶段顺序、候选／设备任务准入、有效验收证据、阻塞等待用户、stale／failed 详情、暂停释放与恢复、取消终态、旧字段兼容和 Matt 原票只读保护。当前执行环境的全量 Agent 回归仍有既有 macOS sandbox 对 `ps`／端口审计的 13 个环境失败，详见本轮工具日志；该限制不影响上述隔离状态机测试。

## 后续决定

同日用户进一步决定移除旧 `execution_status` 兼容字段；以 [移除旧字段决定](2026-11-09-remove-legacy-execution-fields.md) 为当前有效规则。本记录中的兼容读取描述仅保留为历史方案。
