# 用户批准一次性退役gen11预约，保留最终设置未知

指令 `GOAL-035-RESERVATION-RETIREMENT-APPROVED-20261107`。用户对待决C问题 `call_d118f4211b4a4628ac6e8f20fdbe34da` 明确回答「允许退役预约，保留未知（推荐）」。这是区别于[严格恢复方案B](2026-11-07-approved-limited-recovery.md)的新范围决定；[B不可满足的证明缺口](2026-11-07-limited-recovery-feasibility.md)不改写为通过。

仅允许退役这一份预约：设备 `espocket-s3-a0f262e30b68`、lease generation11、operation `operation-5de789ebd4444feca0175f29a0de5db4`、owner `codex-01a153ef`／coordinator generation2。实现必须绑定当前精确token／fence、latest `device-attempt-53b3c0c2563649db9d55ce4b9652523f`、record SHA256 `8580f509326585a9d6540653d97ba0aa41a4760dc51c6a97ab22b3034f5a761a`、report SHA256 `b96400b60fcf686ecc0c80854cb53c3ddce0cb789c1a9503b3c68422501ebf6c`，及当前未变旧条件。任何新代次、占用、attempt、owner、数据或条件漂移均拒绝。

批准实现并由不同作者独立审查单次退出入口。执行前重新核对实际串口、原生Device Agent状态与OS已知进程／进程组，确认无人占用，才可释放本次调度名额。新不明占用或无法核实即停止相关动作；其他业务线继续。当前授权记录不代表已执行退役。

最终设置继续UNKNOWN，restore_ok不得改为true，五项恢复条件不得伪造true。没有成功restore、产品／物理验收或可信完整备份的声明。不刷机、不擦除、不加载stub、不读写设备数据，不为退出打开串口或发送设备命令；原诊断target、candidate/profile、数据条件与所有失败原文保留。

仅用当前受管Store／DeviceManager锁、事务、不可变新回执和事件审计；禁止手写SQLite更新、复用历史accepted-release、通用绕过或恢复039体系。可将这份预约记录为用户退役终态并结束其operation资源，但必须单独标识USER_RETIRED_WITH_UNKNOWN，不调用正常restore成功闭包，不回填旧immutable records。保存退出前后状态／绑定、审查、用户决定、新鲜占用证据的哈希链；不得把本次例外用于未来预约。

全部既有失败、Mute／Volume已知差异、Pet规则及其他UNKNOWN仍保留。未来任何刷写仍须完整32MiB双读备份、独立验证和原预检／数据／回退门槛；本次退役不能充当未来备份、数据相等或设备验收证明。
