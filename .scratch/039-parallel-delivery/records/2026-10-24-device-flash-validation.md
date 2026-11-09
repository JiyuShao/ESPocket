# 2026-10-24 刷机与业务验证接续

## 目标与授权来源

用户先要求创建 Device Lab，说明设备已连接，随后要求「启动 Device Lab，与 Orchestrator 一起并行跑，不要等待」，在收到连续诊断结果后追问「啥，没进行刷机验证吗」。Tech Lead 确认截至核对时未执行刷机，先前执行包收窄为 diagnostic，尚未推进到用户期待的真实部署验证。

本次将既有设备验证实施的目标明确为：保留现有数据和可核验回退，核验固定生产候选，受管刷写并验证启动、功能、清理及恢复。诊断为达成这一目标的前置，不能以只完成离线复现代替交付。Device Lab 接入／执行机制及必要修复由 [039/11](../issues/11-device-lab-chat.md)持有，实际业务候选和验收仍沿 [039/05](../issues/05-unified-acceptance-pilot.md)、[039/06](../issues/06-production-candidate-validation.md)及原业务票；不扩大未就绪产品功能或豁免原验收。

正常固件部署、必要的普通重启／bootloader 切换和现有数据读取备份属于本次设备验证范围。数据保留、固定候选与恢复门槛继续生效；本指令不授权全片擦除、丢弃用户数据、fresh LittleFS 覆盖、关闭保护或将任意未验产物刷入设备。出现具体无法保留数据或不可恢复的冲突时，先给出已核实影响与可选方案，其余独立工作继续。

## 执行与失败接续

1. Orchestrator 立即安排完整部署链，设备任务由 Device Lab 执行；离线开发、集成及 PR 继续并行。保持同一 owner／generation、原账本和唯一设备预约。
2. 清点可用的固定生产候选、manifest、构建及独立检查，匹配实际待验原票并复核 hash／配置／资源。文件存在不是验证通过；已有候选有效则复用，无效或缺失时自动准备／构建当前固定批次，不等待无关新任务完成。
3. 在独占受管路径中确认设备清单身份，读取实际分区及必要的现有固件、文件系统／设置备份，核验备份完整性与可用回退。保存普通重启及 bootloader 切换的真实副作用，不声称这些操作绝无状态变化。
4. 将满足门槛的精确候选通过受管设备入口刷入，按原票执行启动、hello、适用自动功能检查与物理待验清单，记录版本／产物／部署／attempt 映射。需要触摸、听感或视觉判断时在 Device Lab 给出具体步骤，其他工作继续。
5. 当前旧固件 hello 失败及 diagnostic lease 的占位输入可能阻塞正式部署准入。由 Orchestrator 在原范围内修复合法的备份／恢复／阶段衔接路径并独立复验，保留失败与占用，不能以伪造 hello／备份／final_image 或直接绕过受管入口解决；也不把旧固件必须先通过新协议当作不可解除的循环前置。
6. 每一缺项有实际准备、修复或构建动作及持久下一步。刷机完成、启动通过、合成输入、物理体验、清理恢复及原票验收分别回填。配置／修复交付沿既定自动 PR 流程，默认由用户合并。

## 持久实施指令

```agent-control
{
  "schema_version": 1,
  "id": "team-device-flash-validation-20261024-01",
  "action": "execute",
  "host_id": "local",
  "target_thread_id": "01a153ef-5bce-7053-bb82-44315bc10c87",
  "authorization": "用户要求创建并启动已连接设备的Device Lab，与Orchestrator并行不要等待，随后追问尚未刷机验证。按本记录将既有验证目标落实为数据备份/回退、固定生产候选核验、受管刷机、启动与原票功能验证；常规重启/bootloader及读取备份属于该实施，保留原设备/数据/候选门槛，不授权全片擦除或丢弃用户数据。039/11持有必要机制衔接修复，039/05和原业务票持有真实验收，保留旧失败及lease，不绕过入口；独立离线任务和自动PR继续。",
  "tickets": [
    ".scratch/039-parallel-delivery/issues/11-device-lab-chat.md",
    ".scratch/039-parallel-delivery/issues/05-unified-acceptance-pilot.md"
  ]
}
```

目标 Orchestrator `01a153ef-5bce-7053-bb82-44315bc10c87`，Device Lab `01a16d72-faa2-7741-9d03-6ad6282a0d12`。本记录建立时尚未刷机；完成事实以实际受管部署及后续验收证据为准。

离线数据核对与待复核的迁移产物见[数据保留迁移候选准备](2026-10-24-device-preserved-migration.md)，不代表实际部署完成。

## 2026-10-24 deploy result and bounded recovery diagnosis

- Direct user authorization was verified in Tech Lead chat for writing the fixed App at `0x60000` and preserved migration FS at `0xe60000`.
- Managed deploy attempt: `device-attempt-eb8087b822e14bf391976b6b3734d7e2`, record SHA `dcdeaca9ac3f92d1eba2da6c582bd01df44f4b71305cd1256248eb4e3795d6af`; report SHA `a4fa560d7fcadf8da821583888e66d1c88a4c7bc682145af7a3b51b9cd7a7b20`.
- App/FS writes, independent verify, pre/post protected-region byte comparisons, hard reset and cleanup all exited 0. Final result is `FAIL` solely because hello response timed out; `boot.log` is empty and `protocol.log` contains TX only. `serial_closed=true`, `cleanup_ok=true`; lease remains held.
- Fixed candidate manifest uses `CONFIG_ESP_CONSOLE_USB_SERIAL_JTAG=y`, `SECONDARY_NONE=y`, `ROM_SERIAL_PORT_NUM=4`; do not infer candidate behavior from primary checkout `firmware/sdkconfig`.
- Candidate identity is not yet promoted to `candidate_verified`; automatic functional tests did not run. Next action is one bounded managed recovery monitor of startup mode, console/USB control path and boot timing, without reflashing or changing state.

## 2026-10-24 fixed-candidate startup failure

- Recovery monitor attempt: `device-attempt-14dc6462b05a468eb45d519b5e7e3bed`; evidence directory `.agent-runtime/device-lab/post-deploy-reset-039-11-20261024-02/`.
- Fixed candidate `150d9b5fa` reached factory `0x60000`, display initialized, then failed around 6.6s with `pthread: Failed to create task`, `boost::thread_resource_error: No more processes`, `Failed to create worker thread(System0)`, and `Fatal initialization failure: Failed to start system task scheduler`; later display adapter reinitialization was also observed. No USB Test Adapter ready; this is a real app startup failure, not a hello wait issue.
- Device Lab retains lease and immutable evidence; no repeat flash. Independent worktree repair is in progress against fixed candidate startup thread/resource configuration and failure cleanup, followed by independent checks and a new production candidate/data-retention binding before bounded device regression.

Detailed immutable Device Lab evidence is indexed in [2026-10-24-device-deploy-startup-failure.md](2026-10-24-device-deploy-startup-failure.md).
