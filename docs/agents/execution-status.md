# Delivery Stage 与 Execution Observation

Matt 票据中的 `Status:` 仍是需求、授权、依赖和验收条件的权威。运行时只由
Orchestrator 写入两层执行数据：用户可读的 `Delivery Stage`，以及解释执行事实的
`Execution Observation`。Tech Lead 只读投影、监督和转交决定，不直接改执行记录。

## 用户主状态

`Delivery Stage` 只有一条主轴：

```text
待开发 → 执行中 → 待合并 → 待生成候选 → 待验收 → 验收中 → 完成
```

另有两个控制／终态：

- `已暂停`：用户或流程明确暂停。系统保存暂停前阶段，恢复时只能回到该阶段；暂停会在安全点释放执行资源。
- `已取消`：永久终止。不能自动恢复，也不能再转回其他阶段。

`待用户决策`、`阻塞`、`stale` 和 `失败`不是第三套主状态，而是观察字段：

| 字段 | 作用 |
|---|---|
| `execution_observation` | `planned`、`ready`、`running`、`blocked`、`stale`、`succeeded`、`failed`、`cancelled` |
| `waiting_for` | `none`、`dependency`、`user`、`resource`、`external`、`worker`、`review`、`device` |
| `blocker` | 原因、下一动作和更新时间；`blocked`／`stale`／`failed` 必须填写 |
| `evidence` | 不可变证据引用；重试追加新记录，不覆盖旧失败 |
| `evidence_validity` | `unverified`、`valid`、`invalid`、`expired` |
| `candidate_id`／`device_task_id` | 候选和真机任务的精确身份 |

因此，“待用户决策”通常表示 `Delivery Stage` 保持原阶段，
`execution_observation=blocked`、`waiting_for=user`；“已暂停”则表示主阶段已经停止，
需要明确恢复。`stale` 保留原有占用，不会因为超时自动重派；`failed` 保留失败证据，
必须有新的修复或复验动作才能继续。`blocked`／`stale`／`failed` 在记录 `ready` 恢复观察前，
不能直接推进 Delivery Stage。

## 准入和完成门槛

- `ready-for-agent` 允许 Host／集成执行；`ready-for-human` 允许设备／人工验收准备。
- PR 合并后才能进入 `待生成候选`，正式 production build 生成固定 candidate。
- 进入 `待验收`／`验收中` 必须已有 `candidate_id` 和 `device_task_id`（Host 任务也不能伪造真机证据）。
- 进入 `完成` 必须有 candidate、验收证据且 `evidence_validity=valid`；Matt 票不会因执行记录自动关闭。
- 只有当前协调者 owner/generation 可以写入转换；旧代次写入一律拒绝。

## 并行和资源边界

- 独立 Host、审查和下一批准备可以并行。
- `integration-lock` 单持有；完整 production build 单槽。
- `serial-port:<path>` 单持有，覆盖备份、刷写、启动观察、测试、截图、人工阶段和恢复。
- 进入 `待验收` 时释放 Host／集成准备锁；设备预约可保留串口锁直到验收开始。
- `blocked`、`stale`、`failed` 保留已持有资源，直到同一协调者核对恢复或完成；`已暂停`／`已取消` 在安全点释放。

## CLI

统一入口：

```bash
python3 scripts/agents/run.py execution-status --help
python3 scripts/agents/run.py execution-status create --help
python3 scripts/agents/run.py execution-status observe --help
python3 scripts/agents/run.py execution-status transition --help
```

`create` 建立 `待开发` 工作包；`transition` 只推进主阶段；`observe` 只追加执行观察，
不会把阻塞、待用户或 stale 偷换成主状态。CLI 只接受 `--stage`／`--delivery-stage` 和
`--observation`／`--execution-observation`；运行时只保存新字段。

该机制复用现有 `Store`、claim、integration、build 和 device 账本；当前共享运行账本没有
`execution-status` 记录，因此无需执行数据迁移。机制不创建第二个 scheduler、后台服务或 Device Lab 聊天。
