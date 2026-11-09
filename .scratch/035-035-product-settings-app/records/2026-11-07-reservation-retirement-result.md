# gen11预约实际退役终态

沿[原C决定](2026-11-07-reservation-retirement-approved.md)及[当前聊天直接批准](2026-11-07-reservation-retirement-direct-approval.md)，实际同一受审入口执行raw0。新不可变回执 `device-reservation-retirement-gen11-5de789-20261107`，SHA256 `9fd679823118735aefaea278ee6da0ac8193bab4e2b24aed3250a56df601a728`，位于 `.agent-runtime/records/device-reservation-retirement/`。

设备 `espocket-s3-a0f262e30b68`／gen11的预约现为released、`USER_RETIRED_WITH_UNKNOWN`；operation-5de789已released，结果为user-retired-with-unknown。**最终设置仍UNKNOWN，restore_ok=false**。未打开串口、未发送设备命令，没有恢复成功、设备健康或产品／物理验收声明。

父代理独立只读核验不可变文件与Store index一致；从新lease移除两退役标识并将state还原为recovery，完整payload SHA精确重建原 `bbd560503478f3b115267087ef66f2f3c67cbbfa70573d14f3caebc13b591c27`。原command、条件、candidate/profile、数据字段和9次attempt均保留；operation原字段同样重建原hash。最新53b3 record SHA `8580f509326585a9d6540653d97ba0aa41a4760dc51c6a97ab22b3034f5a761a` 与report SHA `b96400b60fcf686ecc0c80854cb53c3ddce0cb789c1a9503b3c68422501ebf6c` 不变，historical_native_completion仍UNRESOLVED。

实际采用v4固定包 SHA `498a848bc1638573cd70e596e77adec3080c475121a2cb5e856b66197ba8a4d9`；不同作者独立报告 SHA `905abe6551c7b866774d9320588901612aa895298e5c6bc501057bd86e6ab215`、manifest SHA `434765346d73a4efbfa0fe9ad20a6cae67e4e7794de8412fc0b517d8cf881668`，34tests／0skip通过，默认入口raw2。9份旧回执49,152分配字节全部计量。为保留全部审批拒绝和新鲜原生证明，最终仅在同总额内分配RX143MiB／Other18MiB；分类合计251MiB、硬总额256MiB、1MiB终态及64KiB回执保留均不变。原30秒原生、60秒GO围栏未放宽。

两次CreateProcess前的审批拒绝和随后v3实际raw2 `Expired/future evidence` 全部保留，未提升为成功。最终先进入有界工具等待，父完成13个真实新鲜线程快照、精确执行turn、既有核验和预算后发出GO.ready，再由同一编排立即调用原入口正常审批，实际一次raw0；入口自行完成真实ps／lsof空闲核验、锁和事务。没有换入口或伪造快照。

执行证据及父核验在 `/private/tmp/gen11-retirement-execution-v4-1107/`。原活动02票执行时精确字节已另存 `ticket-at-execution.md`，SHA `d7d57762a3ec652cc4375519474e713e80499bc3825224760b207eb68529295f`，随后才更新活动状态；旧包和不可变回执不回填。

此终态只释放本次调度占用。未来设备任务仍须另行准入、唯一串口执行；先解决完整32MiB读回／地址别名UNKNOWN，完成可信双读备份、独立核验及原数据／预检／回退门槛，不能以本次退役替代。原候选与设备验收、性能后置和云CI停用边界均保持。
