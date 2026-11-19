# Device Lab：退役历史记录与 Device Operator 契约

> 2026-10-24，用户撤销长期 Device Lab 普通聊天。聊天 `01a16d72-faa2-7741-9d03-6ad6282a0d12` 已安全归档，不再接收消息或设备任务。本文保留历史配置、设备契约和证据索引，供 Orchestrator 按需派发的 Device Operator 原生子 Agent 使用。

设备预约、备份、恢复、attempt 和失败证据继续写入主 checkout 的 `.agent-runtime/state.sqlite3`；归档聊天不改变 lease，也不触发释放或清空。用户设备反馈经 Tech Lead，范围、设计和验收取舍由 Tech Lead 提交用户决定。

## Device Operator 任务契约

1. Orchestrator 先核对项目、owner／generation、活动任务、设备预约、串口占用、候选、profile、数据保留条件和恢复责任，再为唯一设备派发独立 Device Operator 原生子 Agent。端口只是连接参数，不能作为设备身份或镜像证明。
2. 任务包必须包含原票验收引用、固定源码／batch／production build／候选 manifest 与 hash、设备清单 ID、profile／expected-image、备份与数据保留、测试命令、恢复候选、证据目录和预约信息。缺少候选时只安排明确标记的 diagnostic，不提升为产品验收。
3. Device Operator 在任务指定 worktree／候选上，通过同一预约的 `scripts/agents/run.py device ... run` 执行刷写、监控、测试、截图、恢复和清理；不修改活动原票、共享 Spec、账本或产品代码。主 checkout 的脏内容与暂存区保持原状。
4. 每次尝试使用新报告路径，保存真实命令、输入版本、报告 hash、原始日志、结果、限制和 cleanup。连接、hello、合成输入、自动测试和物理体验分别记录，不能互相替代。
5. 端口占用、断连、身份不符、启动失败或清理失败时保留具体 attempt、lease 和恢复步骤。恢复必须先核对旧进程已停止，再使用同一设备、token、代次和受管 recovery API；不得手改 SQLite、释放未知占用或重复盲目刷写。
6. Device Operator 回传任务编号、候选版本、attempt／报告路径与 hash、结果、人工待办、失败复现和最终状态。Orchestrator 单写活动原票、共享索引和后继调度。

## 历史索引

- 首次接入与聊天配置：[039/11](https://github.com/JiyuShao/ESPocket-Private/issues/204)、[配置记录](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F039-parallel-delivery%2F%22)。
- 退役交接证据：`.agent-runtime/device-lab/retire-20261024-01/`。
- 本次部署启动失败：[2026-10-24-device-deploy-startup-failure.md](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F039-parallel-delivery%2F%22)。
- 设备预约、备份和恢复沿用同一账本；`espocket-loop` 是唯一后台唤醒入口。
