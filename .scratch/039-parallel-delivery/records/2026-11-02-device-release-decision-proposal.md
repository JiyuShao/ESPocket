# 已恢复设备的历史未知占用：待用户决定

设备当前已恢复，旧任务有缺失证据，现有接口因此仍保留占用。本文件只是可审阅方案，不授权解除占用，不修改历史或设备状态。

## 已核实事实

- 同一设备 `espocket-s3-a0f262e30b68`、lease generation 1、coordinator generation 2、operation132028；82 项原始历史全部保留，当前 held／command=null。
- 实际受管恢复 attempt `device-attempt-9bf2910f32d843e78963eeeff4a42b85` 原始 0、RECORDED、cleanup_ok=true；hello dfe600f18、亮屏表盘、输入空闲、截图释放和串口关闭通过，restore_ok=true。
- 用户已明确接受两处宠物进度变化；16 项设置和其余 live NVS 条目已由实际新读回字节验证。没有声称完整 NVS 相等或物理体验通过。
- 父收件 `/private/tmp/espocket-final-B-parent-collected-20261102.json` SHA256 `fecdbaa5ad30535aa4f23cd0718aa30e579644701e3192c8f75738413c0aac4a`。
- 历史 missing／drifted 证据与 UNKNOWN 尚未闭合；当前无已知执行者、lsof 空及新命令完成不补造过去的结果。
- `scripts/agents/device.py` 的 release 与 recover 均明确拒绝 historical_execution_unknown。已有强制读取新恢复基线和 bootloader／App 写入授权没有明确授权归档旧未知或改变释放门槛。

## 推荐方案：保留未知，以新验收作有审计释放

只有用户批准后，才为既有后端新增窄的显式释放入口并独立复验；不直接改 SQLite、现有 release／recover 默认行为或历史报告。

入口必须绑定稳定用户决定、唯一协调者代次、设备与同一 token／lease、原 operation、全部历史指纹和上面的精确成功 restore attempt。还须重新核对当前设备身份、独占锁、command=null、当前已知执行者确实结束、无串口占用，以及原备份／候选／最终镜像和清理报告未漂移。任何漂移或活跃／未知当前执行均拒绝。

新不可变回执明确记为“历史未知保留，经用户接受并由后续受管恢复验收解除本次占用”，不能记为旧任务成功或旧闭包已证明。成功只结束这次设备预约和其 operation 资源占用，不改变旧 FAIL／UNKNOWN、备份、用户数据、物理验收或业务票状态，不刷写或擦除设备。其他设备和普通 release／recover 的门槛保持。

实现须通过原入口的失败拒绝、证据漂移、代次／token 错误、幂等／原子性与后继准入测试、独立审查、完整组合检查和实际受管回读，再回填原票与日期记录。用户批准本方案也不等于该入口已经实现或释放已经完成。

## 备选

维持当前 held 占用，继续保留旧未知，等待能够证明历史执行闭合的新证据。离线开发继续，但原设备 operation 持续占用一个 worker／CPU 预算槽位。

## 决定边界

项目 AGENTS.md「主动校验与冲突处理」要求可能改变安全边界或验收条件的变更先由用户决定。本方案把释放依据从“历史闭包已证”扩展为“用户接受历史未知且后续受管恢复已证”，因此等待明确决定；当前尚未实施依赖此决定的动作。
