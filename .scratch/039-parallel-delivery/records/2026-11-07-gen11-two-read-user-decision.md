# 2026-11-07 — gen11 同连接双采集的用户决定

## 授权与取舍

Tech Lead 聊天 `01a15926-ac26-7ae3-b4d3-430833763aa8` 中，用户在获知两种备份核验方式的区别后，明确选择：“采用推荐方式，保持连接读两遍”。

交接编号：`GOAL-GEN11-TWO-READS-USER-APPROVED-20261107`。接收者为既有本机 Orchestrator `01a153ef-5bce-7053-bb82-44315bc10c87`，执行 owner `codex-01a153ef`、generation 2。

用户已知取舍：同一受管采集进程保持同一串口连接和静止 ROM，先后从设备真实读取两遍全部 32 MiB；两次采集共用进程，取消原两阶段采集的进程隔离与串口重连边界。另一作者随后独立审核冻结证据。两遍实读与独立审核均保留，第二遍不得复制或缓存第一遍。

## 适用契约与证据含义

执行规则以 [设备契约](../../../docs/agents/device-lab.md#device-operator-任务契约) 为准，工作状态由 [039 Spec](../spec.md) 与 [039/05](../issues/05-unified-acceptance-pilot.md) 持有。Tech Lead 不直接写活动票或设备账本。

- A、B 读取不同新文件，各自维护全范围覆盖计数、读取状态和增量摘要，完整核对一致。
- 不同作者通过单独受管 verify attempt 审核真实采集证据和两份完整文件，声明 `verification_mode=offline-acquisition-attestation`、真实 `acquisition_attempt` 和 `acquisition_pass=passB`，不得声称 verify 阶段重新连接设备采集。
- 固定设备身份、容量、分区、最新数据保留下限、内存／磁盘／恢复预算，先完成双次短校准及正常启动恢复。短校准不等于完整备份。
- 候选预检、刷写校验、数据保留、回退、正常启动与物理验收门槛不变。未知旧结果及 gen11 recovery 占用保留，不按时长释放。

## 本记录时点的事实

Orchestrator 已回执收件并同步设备契约、活动 039/05 和 Spec；Tech Lead 已只读核对新契约及 Spec 的同编号记录。既有 Device Operator 聊天 `01a1b28c-f8ce-70b2-9805-c17fc5fb1749` 的真实新回合 `01a1b41f-7dee-7723-91e2-c8ff5640d24b` 已承接短校准包和预算准备，沿原 `operation-5de789ebd4444feca0175f29a0de5db4`；此时尚未开始新的串口命令或完整采集。

Host 完整检查 `check-33b89c1a6b42459f935d3c983893060d` 继续在途，新增错误标记待最终定位。本记录只证明用户决定和接续状态，不证明备份、核验、候选或刷机完成。
