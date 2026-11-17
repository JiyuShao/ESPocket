# 2026-11-04 用户真机反馈与并行监控要求

用户补充了四类真实体验问题，并要求确认开发、构建、设备并行是否正常以及设备是否长期无有效进展。

## 用户反馈

1. BLE App 进入后可以连接蓝牙，但连接成功后界面卡死，按钮无法返回 Launcher。
2. Mario 页面底部 Loading 不消失，像卡住一样。
3. Loading 指示器似乎不转动。
4. 页面切换有明显从上到下刷新的感觉；将其作为页面刷新／合成性能专项，并顺带检查 Water App 帧率。

## 当前监控事实

- 当前有两个开发／复验 claim 在途：Settings/BLE pairing 与 019/02 生命周期。
- 当前没有 active build；这表示构建线当前没有占用，不表示构建门禁通过。
- 设备 `espocket-s3-a0f262e30b68` 仍在 recovery，关联 operation `operation-7a3389d7f0b244c2a0477fef6b08cf88` active；从首次占用到本记录时已超过一个 heartbeat 周期。该设备不是空闲，而是被占用且等待恢复结果，必须标记 stale/继续核对，不能释放或重派。

## 工作流要求

- Orchestrator 每轮检查开发 claim、active build/integration、设备 operation 的最近更新时间；超过一个 heartbeat 周期没有新证据时标记 stale，通知具体阻塞和恢复条件，不把健康长任务误判完成，也不自动释放设备。
- BLE 卡死先复现连接成功后的 App 状态、输入处理、停止／返回链和 Core Owner 日志；同时保留设备恢复和单串口唯一 Owner。
- Mario Loading 与页面刷新作为独立体验／性能缺陷分诊：先确认 Loading 生命周期是否收到完成／失败终态、动画时钟是否推进，再测页面切换帧间隔；Water 帧率作为同一性能专项的对照样本。
- 代码修复、独立 review、完整组合、production build、设备自动验证和人工体验分别记录；当前云 CI 继续 `user_disabled / ci_passed=false`。

```agent-control
{
  "schema_version": 1,
  "id": "team-user-bugs-and-monitoring-20261104-01",
  "action": "execute",
  "host_id": "local",
  "target_thread_id": "01a153ef-5bce-7053-bb82-44315bc10c87",
  "authorization": "用户明确报告BLE连接后卡死无法回Launcher、Mario Loading不消失、Loading不转、页面切换刷屏感和Water帧率问题，并要求持续检查开发/构建并行和设备长期无进展。允许沿现有票据分诊、修复、独立复验和真机调优；不扩大为新的产品边界，不绕过设备恢复、候选冻结、备份/读回/回退和人工验收门槛。",
  "tickets": [
    ".scratch/035-035-product-settings-app/issues/04-settings-native-app-and-bluetooth-pairing.md",
    ".scratch/028-badge-native-app-migration/issues/07-native-ble-remote.md",
    ".scratch/019-system-shell-remediation/issues/02-complete-stop-and-normal-restart.md",
    ".scratch/019-system-shell-remediation/issues/04-add-loading-and-responsive-startup.md",
    ".scratch/022-loading-code-audit/issues/01-loading-presentation.md",
    ".scratch/028-badge-native-app-migration/issues/11-tilt-and-frame-pacing.md",
    ".scratch/028-badge-native-app-migration/issues/12-super-mario-nes.md"
  ]
}
```
