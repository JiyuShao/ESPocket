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

## 同连接双采集与独立核验

原票明确记录用户批准同连接双采集时，Device Operator 可以在一个受管 `backup` attempt 内保持同一串口和静止 ROM，完成 A、B 两遍真实全范围读取。关闭重开串口、分阶段采集进程隔离不作为此模式的独立性条件；两遍物理读取与不同作者核验保持。

1. 执行前固定来源、设备身份、容量、分区、最新保留下限及资源／恢复预算。短校准须实际覆盖两遍读取、独立计数／摘要和正常启动恢复；校准不能代替完整备份。
2. A、B 分别从设备读取全部地址到不同新文件，各自初始化覆盖计数、读取状态和增量哈希。保持同一连接及 ROM，中间不运行应用；保存足以独立重建命令地址、响应数据、完整覆盖和两遍边界的有界原始证据。B 不得由 A 复制或缓存代替。
3. 两遍与实际正常启动／hello、串口关闭、进程清理一起进入不可变采集回执；缺读、摘要不同、预算超限或恢复失败均保留失败及预约。采集报告注明实际 `acquisition_attempt` 和每个 pass 的来源。
4. 另一作者通过新的受管 `verify` attempt 独立核验冻结的采集回执、原始覆盖证据、两份全文件及摘要和数据保留下限。报告写明 `verification_mode=offline-acquisition-attestation`、`acquisition_attempt=<backup attempt>`、`acquisition_pass=passB`，准确声明本阶段未重新连接设备采集；两个 attempt 和文件引用分别保留。
5. 备份／核验不替代候选预检、刷写校验、数据保留、回退、最终恢复或物理验收。其余门槛和历史未知保持，只有原契约全部满足后才转换或释放预约。

## 历史索引

- 首次接入与聊天配置：[039/11](../../.scratch/039-parallel-delivery/issues/11-device-lab-chat.md)、[配置记录](../../.scratch/039-parallel-delivery/records/2026-10-24-device-lab-setup.md)。
- 退役交接证据：`.agent-runtime/device-lab/retire-20261024-01/`。
- 本次部署启动失败：[2026-10-24-device-deploy-startup-failure.md](../../.scratch/039-parallel-delivery/records/2026-10-24-device-deploy-startup-failure.md)。
- 设备预约、备份和恢复沿用同一账本；`espocket-loop` 是唯一后台唤醒入口。
