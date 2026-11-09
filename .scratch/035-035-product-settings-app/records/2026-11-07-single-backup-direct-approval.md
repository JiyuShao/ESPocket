# 新单次备份方案的当前聊天直接批准

用户在root执行聊天对call_d7094aafbd894f9bab59cfe98bf67524第0问题直接答复“批准单次备份方案（推荐）”。所批[最终范围](2026-11-07-scope-decision-final.md) SHA256为`f31185aab0a61ad21e4386b487d7dc8c530da80060be144a21f61059357fad37`；该固定原件不改写。

批准只绑定新任务`stub-backup-once-20261107-f31185aa`、设备`espocket-s3-a0f262e30b68`、当前Orchestrator owner`codex-01a153ef`／generation2。批准凭据 `/private/tmp/espocket-single-stub-backup-20261107-f31185aa/authority/direct-user-approval.json` SHA256 `4614616ebc9f05602f90c7dd676b453889b218b54972c16bb866dd30be7cc955`。设备即将使用的代次／operation／token须在实际准入时唯一绑定，目前未预约，不预填或复用gen11。

当前前沿是**已批准准备、尚未Device GO**：先实现私有单任务读取／验证／结束包及Host控制，再由不同作者独立复验和实际前检；全部通过后方可一次受管双32MiB读取和限定RTC／RTS退出。两个完整pass、逐帧raw／ACK／MD5／coverage、独立核验、时限及256MiB完整保留预算、非OTG及安全状态、fresh身份／进程／串口占用必须实际核对。不得刷写／擦除／eFuse、任意复位或自动重连，不扩权限到其他任务。

用户同时批准读取失败时仅在约定正常hello／身份及全部清理实证满足后结束这个新任务；RTC／line调用／ACK／身份／启动／占用不明仍保留预约。最终设置、最后关闭后运行态与postboot数据相等仍UNKNOWN，restore_ok=false，不能伪正常recover或产品／物理验收。旧gen11退役回执与全部历史失败保持，不复用C。

实际准备已派发：implementation由preparation_recovery_1107持有operation17fd4c（CPU1／RAM768MiB／disk192MiB），独立范围的只读SDK／旧payload预算／USB占用前检由weather_launcher_icon_1107持有operation3d04c（CPU1／RAM256MiB／disk64MiB）。两者均不得准备期打开串口、acquire／run设备或写Store；root独写活动原票与执行账本。SDK、产品源码、039机制不修改。云CI持续user_disabled／ci_passed=false。
