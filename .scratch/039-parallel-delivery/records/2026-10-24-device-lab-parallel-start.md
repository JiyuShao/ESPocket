# 2026-10-24 Device Lab 与 Orchestrator 并行启动

## 用户指令

用户明确要求：「好，启动 Device Lab，与 Orchestrator 一起并行跑，不要等待」。立即唤醒已绑定两个聊天，在现有执行预算内同时推进真机线与离线执行线，不等待用户再次派工或下次定时器。沿用 [039/11](../issues/11-device-lab-chat.md)及 [Device Lab 协议](../../../docs/agents/device-lab.md)；Orchestrator 保持唯一调度、活动原票和共享索引写入，Device Lab 承接设备准备、受管检查和用户体验反馈。

Device Lab 启动后立即核对现场并准备首检输入；Orchestrator 优先完成其固定任务和设备预约交接，同时继续独立的开发、检查、集成及 PR。缺少正式候选时推进合规诊断准备与备份／恢复条件核对，不把所有设备工作都笼统挂为等待 production。真实数据、候选身份、预约、现有占用和预算门槛继续遵守；缺失输入由两端自动准备、交接或安排已有范围内修复，保留具体下一步，避免互相被动等待。确需人的触摸／听感等步骤直接在 Device Lab 给出，其余工作继续。

## 持久实施指令

```agent-control
{
  "schema_version": 1,
  "id": "team-device-lab-parallel-start-20261024-01",
  "action": "execute",
  "host_id": "local",
  "target_thread_id": "01a153ef-5bce-7053-bb82-44315bc10c87",
  "authorization": "用户明确要求立即启动 Device Lab，与 Orchestrator 并行跑，不要等待。立即续接同一两聊天，在既有预算和唯一调度权内推进设备首检准备/受管验证与独立离线任务；自动准备并交接任务包/预约/缺失输入，保留原票、数据、候选和设备门槛，不等待用户再次派工。沿039/11记录首检和自动接续，业务验收归原票，完成后自动提PR。",
  "tickets": [
    ".scratch/039-parallel-delivery/issues/11-device-lab-chat.md"
  ]
}
```

目标 Device Lab 聊天 `01a16d72-faa2-7741-9d03-6ad6282a0d12`，Orchestrator 聊天 `01a153ef-5bce-7053-bb82-44315bc10c87`，均为本机 ESPocket 项目。接收、实际执行及设备检查结果分别核对，不以发消息代替运行。

## 实际启动观察

原生快照核实两聊天同时 active。Device Lab 已进入新回合 `01a16d7c-c67d-7b82-b89d-5ec85763116f`，回执「已收到诊断任务」，正在核对预约及任务来源，并通过受管入口准备预检和只读监控；Orchestrator 同时推进设备交接、039/07 PR 与 019/01 持久状态核对。

2026-10-24 18:36:15 +08:00 的设备预约记录显示 `espocket-s3-a0f262e30b68` 已 held，holder `espocket-device-lab`，purpose `diagnostic`，端口 `/dev/cu.usbmodem2101`；对应设备 operation 已 active。独立 019/01 developer claim 同时 active，未停止或抢占，设备与开发占用均进入现有账本。预约依据见[首检诊断预约记录](2026-10-24-device-039-11-diagnostic-acquire.md)。当时 `preflight_ok` 尚为 false，尚无首检通过结论；真实设备执行和清理结果由后续 attempt 持有。

新的并行启动指令已经实际 `control.discover` 解析通过；已有设备任务直接续接，不按新消息重复预约或派工。

## 首次真实受管预检失败

Device Lab 实际完成 `device-attempt-4fad68390abc4af79e3e4ec2bd8adab2`，本人证据见[首检失败记录](2026-10-24-device-039-11-preflight-failure.md)。Tech Lead 已只读核对账本及 `.agent-runtime/device-lab/diagnostic-039-11-20261024T1840/preflight-report.json`：结果为 FAIL，`hello_image`／`partition_table_sha256` 为空，真实备份和回退证据缺失；设备进入 recovery，预约及资源仍保留。报告明确 `serial_closed: true`，runner `cleanup_ok: true`，不能以此替代设备恢复成功。

Device Lab 回传原始日志出现 `USB_UART_CHIP_RESET`，重启后输出 ESPocket 0.3.0／ELF `5f953cff3`；未主动请求复位，原因尚未确定，不将此次串口操作宣称无复位。已向唯一 Orchestrator 回报具体缺项及接续请求；Tech Lead 另行提醒核对串口打开行为和任务包中的未验证镜像占位、缺少真实备份／恢复输入，先修正或补齐，再下达合法受管恢复任务，保留本次失败及未知设备状态。执行侧按既有授权自动接续，独立离线及 PR 工作继续；此记录不宣称已恢复或验收通过。

## 恢复准备阻塞与执行约束澄清

Device Lab 返回 `preparation-blocked.json`（SHA-256 `7ab570be8978b112d6c1d050ebc65cd25e7815a728f06b2aa4503076fb781da1`）：遵守 Orchestrator 后加的「若打开串口可能再次触发 USB_UART_CHIP_RESET 则停止」要求，未重开串口、未新增 attempt。完整输入索引见[首检结果索引](2026-10-24-device-039-11-preflight-result-index.md)，本次准备证据见[恢复监控阻塞记录](2026-10-24-device-039-11-recovery-monitor-blocked.md)。该绝对无复位前提来自执行侧任务约束，当前用户指令没有提出禁止常规设备重启；用户明确要求设备验证与执行并行并自动推进。

Tech Lead 对既有授权的执行解释：普通设备验证中的一次受管串口重连及可能伴随的正常重启，属于本次验证的常规操作选择；无需用户逐次调度。由 Orchestrator 显式更新设备任务约束并核对后下达，Device Lab 继续遵守最新版任务包。先完成旧进程停止、无刷写／迁移活动、串口独占与数据保护核对，再允许一次有界受管 recovery monitor；记录打开／关闭控制线、观察到的复位、实际 hello、原始日志和清理结果。此处解释不新增刷写、擦除、数据迁移、设置写入或破坏性复位权限，不免除正式验收的候选、备份和恢复门槛。

重连前可执行的源码／脚本检查和离线回归先行；不再要求在尚未重连前证明宿主串口绝无复位可能。若核对发现正在写入、存在具体不可恢复的数据风险、复位循环或超出常规恢复的动作，保留占用和事实，由 Tech Lead 提交相应实质决定。失败保留为新 attempt，不以重复重开或手写报告释放预约。该段是 Tech Lead 对既有实施授权的解释和任务约束调整，非用户另行作出的设备行为保证。

## 有界恢复监控与离线兼容排查后继

Orchestrator 更新任务约束后，Device Lab 完成一次受管 recovery monitor，attempt `device-attempt-38a331b9cc3d4b41a7d1e2de0bb34798`，未重试，结果真实 FAIL；完整证据见[恢复监控结果](2026-10-24-device-039-11-recovery-monitor-result.md)。Tech Lead 独立核对 `monitor-result.json` 的 SHA-256 为 `d507ce856bc8f42461e2f94c83c10219e9e993128078c228be312ac63be308c3`，账本 attempt 为 monitor／FAIL／cleanup_ok。

设备返回 `request_id=0 / bad_request`，hello 超时；初始输出有 Test Adapter ready／Developer Mode enabled。本次窗口未见新复位标记，缓冲启动日志时间早于监控，不推定再次复位。串口已关闭、进程退出，设备仍为 recovery；缺实际镜像身份、分区摘要和备份／回退证据，不升级为设备恢复或验收通过。

Orchestrator 的新原生回合已在收取该结果，Tech Lead 补充交接下一步为保存 TX／RX 和固定输入的离线协议兼容复现，先取得可重现的失败信号再修复，之后更新合法设备任务进行有界回归。当前源码使用 uint64 request ID，设备版本尚未核准，不能仅凭返回 0 推断溢出。沿原票、同一调度及持续修复授权推进，无需用户再次派工，其他独立离线与 PR 工作继续。

用户随后追问「啥，没进行刷机验证吗」，明确暴露出当前仅诊断、尚未部署的推进缺口。完整部署目标及接续指令见[刷机与业务验证接续](2026-10-24-device-flash-validation.md)；诊断作为前置步骤继续，不作为完整真机验证交付。
