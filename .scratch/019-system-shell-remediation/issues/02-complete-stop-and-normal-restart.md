# 02 — 完成全量停机与正常重复生命周期

**What to build:** 实现 OVR-012、OVR-014 与 LIF-007–008，停止所有受管 App/产品执行入口，同一 System 对象正常 stop→start、deinit→init 不复活旧状态。

**Blocked by:** [01 初始化与失败清理](01-close-initialization-cleanup-gaps.md)。

**Status:** ready-for-agent

- [ ] stop 覆盖前台、后台受管 App 和产品入口；deinit 释放实例、GUI、绑定和订阅，Service 按实际 Owner/binding 寿命处理。
- [ ] 停止先失效外部访问，处理在途 callback 与 GUI 等待，明确失败结果；清理不依赖 Shell 仍可接收任务。
- [ ] 同对象正常重复运行重新建立输入/请求/订阅关系；旧 Running Instance、句柄和迟到结果不能作用于新运行。
- [ ] 回归覆盖 Native/Runtime、后台 App、pending input/dialog 与重复循环；连续三轮各自 stop→start 和 deinit→init 记录资源及身份结果。
- [ ] 统一检查、独立完整构建和新增真机重复生命周期路径记录通过；引用已接受 Runtime 隔离证据并验证本次相关路径不回退。

## Execution Notes

不承诺关键启动失败后的原地重试。通用导航与 App 回收证据继续引用既有 007/008，不重复其全部矩阵。

## Isolated Candidate

2026-10-04：本线在隔离副本实施并验证源码候选，详见[候选记录](../records/2026-10-04-isolated-lifecycle-candidate.md)。状态和未勾选门槛保留；原 checkout 未整合、设备未操作，不以 host 结果代替 callback/视觉/真机重复生命周期证据。


2026-10-05：隔离交付已三方整合入当前 checkout；新增 Core 补丁按当前组合重新准确应用，整合中两处空 Overlay 重试回归已修复。联合 host checks、构建和设备结果见[联合整合记录](../records/2026-10-05-joint-integration.md)。此前隔离阶段记录保留；本票未满足的条件继续开放。


2026-10-09 当前核对：已整合实现、离线证据及缺代码／物理条件见[统一收尾核对](../../027-reliability-closeout/records/2026-10-09-reliability-audit.md)。历史“原 checkout 未整合”只描述当时快照，不代表当前源码。

2026-10-12：新增隔离构建专用的[可靠性测试入口](../../../firmware/test/device/fixtures/reliability/README.md)，注入先于输入冻结。产品初始化关键资源边界、三轮外部生命周期协调及主题回退故障已有执行入口；不修改 NVS 偏好。未访问设备，完整 Core 分配点/GUI 锁/真实 callback 竞争矩阵仍开放，不据入口存在勾选真机条件。

新增入口的完整构建、九模式目标编译与未验边界见 [2026-10-12 离线证据](../records/2026-10-12-offline-reliability-fixtures.md)。

2026-10-16：本批确认现有重复生命周期、请求撤销和迟到结果 host 回归仍通过；未把没有真机的资源曲线或物理重复运行写成完成。
