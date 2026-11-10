# 2026-11-03 真机调优测试优先级

用户要求设备不要长期空闲，在安全恢复后持续安排真机调优测试，优先覆盖 Super Mario NES 和系统操作／生命周期路径。该要求沿用现有票据和设备安全边界，不扩大为新的产品功能，也不允许在 recovery、未知占用或未冻结候选上并发刷机。

当前事实：设备 `espocket-s3-a0f262e30b68` 保留在 recovery，operation `operation-7a3389d7f0b244c2a0477fef6b08cf88` 仍 active；最近受管 preflight 以退出码 1 结束，`candidate_verified=false`、`restore_ok=false`。因此下一动作必须先由 Orchestrator 收敛 recovery 并重新核对设备身份、端口、当前镜像读回和备份，再进入调优队列。

```agent-control
{
  "schema_version": 1,
  "id": "team-device-tuning-priority-20261103-01",
  "action": "execute",
  "host_id": "local",
  "target_thread_id": "01a153ef-5bce-7053-bb82-44315bc10c87",
  "authorization": "用户明确要求真机不要休息，持续做调优测试，特别是 Super Mario 和系统操作。沿现有票据执行；优先级是 Mario 颜色／帧率／输入／退出恢复，以及系统启动、Home、PWR、暂停恢复、输入仲裁和失败清理。保留单串口唯一 Owner、recovery 未知占用、候选冻结、备份／读回／回退和人工验收边界。",
  "tickets": [
    ".scratch/028-badge-native-app-migration/issues/12-super-mario-nes.md",
    ".scratch/019-system-shell-remediation/issues/02-complete-stop-and-normal-restart.md",
    ".scratch/019-system-shell-remediation/issues/03-arbitrate-overlay-input-and-deadlines.md",
    ".scratch/019-system-shell-remediation/issues/04-add-loading-and-responsive-startup.md"
  ]
}
```

## 执行边界

- 先处理现有 recovery；未确认旧进程、端口和 operation 收敛前，不重派 Device Operator，不并发打开串口。
- 设备空闲后先做只读健康检查、当前镜像读回、备份完整性和部署前预检。
- 只有真实冻结且带完整 vertical-slice closure 的候选，才允许部署和自动套件。
- 调优顺序优先 Mario，再做系统生命周期／输入操作；每个可闭环结果分别记录原始日志、帧间隔／输入失败和回退状态。
- 云 CI 保持 `user_disabled`，不恢复收费检查；代码、独立 review、production build、设备自动证据和用户人工验收仍分别记录。

## 后续调度设计

2026-11-04 用户要求将性能专项独立并行、利用设备空闲时间，具体步骤、资源判断和真实运行验收见[独立性能工作线与设备调度设计](2026-11-04-independent-performance-and-device-scheduling-design.md)。本引用不改变上述历史执行事实。
