# 04 — 设备独占入口与恢复

**Status:** resolved
**Blocked by:** [01 任务契约](01-task-contract-and-ready-set.md)。

## Scope

依 [Spec](../spec.md)建立单主机设备入口，复用 Test Driver，覆盖部署、监控、测试、截图与人工阶段，不改变产品 Owner 语义。

## Implementation Plan

1. 复用 01 的共享执行状态，以设备清单 ID 预约唯一设备；配置串口只是本次连接参数。预约记录绑定批次、持有者、代次和预期候选。
2. 为受管部署、监控、`scripts/firmware/run_device_tests.py` 与 `scripts/firmware/capture_device_screen.py` 接入同一预约校验；同一预约内串行切换连接，冲突命令明确失败。实施时同时盘点其他直接串口入口。
3. 预检核对实际设备、hello、候选和用户数据条件；部署沿用既有产物与迁移流程。执行中按 attempt 保存结果，人工步骤单独展示，结束时核对恢复并释放预约。
4. 离线注入竞争、旧代次、子进程遗留和断连；不确认旧执行已停止或清理失败时进入待恢复，禁止自动重发。实际真机独占、受控中断与恢复留到 05。

## Acceptance Criteria

- [x] 按设备清单 ID 原子领取、校验代次；受管设备命令共用锁，端口变化不产生第二个设备。
- [x] 外部占用时报告阻塞；旧代次、遗留子进程、断连与清理失败进入待恢复，不因 TTL 自动重发。
- [x] 核对 hello、产物／部署分区及数据条件，保留迁移与回退；fresh LittleFS 不能冒充迁移镜像。
- [x] 独立 attempt、人工挂起／恢复、最终输入／截图／设置／镜像／串口状态均有明确记录。
- [x] 竞争及失败离线测试通过；真机独占与恢复由 05 验收，不把替身输出标为真机 PASS。

## Resolution

已实现唯一设备预约、候选／配置／profile／数据准入、受管串口入口、进程 fencing、不可变 attempt 与恢复。20 项设备离线测试通过；失败后保留预约和资源，真实受管 restore attempt 校验后才能释放。物理独占、迁移和中断验收继续由 05 持有，离线替身不产生真机 PASS。 结果与限制见 [实施记录](../records/2026-10-19-agent-execution-rollout.md)。
