# 2026-11-04 恢复后四项设备问题续接

用户经 Tech Lead 明确交接新一轮设备诊断；沿既有 Orchestrator owner/generation、唯一 Device Operator 与串口预约执行。generation3 恢复已合法释放，旧失败与历史 UNKNOWN 保留；这不证明四项症状已复现或修复。先复用固定边界分帧修复建立真实 hello/日志入口，再分别取得 BLE 真实连接后返回、Mario Loading 终态／动画、页面切换与 Water 的证据。当前无冻结 production candidate，保持可恢复 diagnostic 条件，不刷机，不跳过候选／备份／读回／回退与物理门槛。

```agent-control
{
  "schema_version": 1,
  "id": "team-device-bugs-next-cycle-20261104-01",
  "action": "execute",
  "host_id": "local",
  "target_thread_id": "01a153ef-5bce-7053-bb82-44315bc10c87",
  "authorization": "用户明确转交：按恢复后前沿安排下一唯一Device Operator，固定分帧修复真实hello/日志入口，逐项诊断四个已授权问题。每项需真实复现或明确未复现证据；不盲目重复旧失败、不并发串口、不绕过候选冻结/备份/读回/回退。未冻结production时保持可恢复诊断条件。",
  "tickets": [
    ".scratch/035-035-product-settings-app/issues/04-settings-native-app-and-bluetooth-pairing.md",
    ".scratch/028-badge-native-app-migration/issues/07-native-ble-remote.md",
    ".scratch/019-system-shell-remediation/issues/04-add-loading-and-responsive-startup.md",
    ".scratch/022-loading-code-audit/issues/01-loading-presentation.md",
    ".scratch/028-badge-native-app-migration/issues/11-tilt-and-frame-pacing.md",
    ".scratch/028-badge-native-app-migration/issues/12-super-mario-nes.md"
  ]
}
```


## 执行回执

`received` 已由既有 control sync 落账。`applied` 为本轮诊断准入／首入口实际执行：唯一 operation `operation-9dfdf671a5754c2fa9a7613f63b789d8`、lease generation4、原生 Operator `01a1a2ef-0c59-7b43-82cf-b3d6a7560d91`；设备 operation 自持唯一 Agent 名额，不建重复 codeclaim。固定准备17引用父逐项核hash，原43分帧控制父重跑raw0，8个真实 `_report`／guard 控制核验；source固定bd，当前设备镜像dfe与开发组合14adf分开。

首入口 immutable `device-attempt-e89966940c774f57bae18ff7e8609071` 状态RECORDED，managed raw0；script PASS／27.688秒，真实dfehello，25秒分帧窗口ROM1／USBreset1／startup1／tail0，后续严格日志2秒通过。最终亮屏Watch Face、inputfalse，input／screenshot／serial清理true。父核6引用及实际manager55561/start05:27:01、PGID55566无匹配，ps raw0、lsof raw1空输出。证明文件 `/private/tmp/espocket-gen4-hello-parent-verified-20261104.json`。没有启动App或截图，四症状仍未执行；lease保留用于具体BLE单次阶段，其后Mario／Water及最终restore／recover继续。
