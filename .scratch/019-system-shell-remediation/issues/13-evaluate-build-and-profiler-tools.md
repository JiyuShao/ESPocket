# 13 — 评估构建与 Profiler 工具

**What to build:** 单独评估官方构建分析、ccache/目标级并行策略与只读 Profiler 查询，给出可复现的采用建议。

**Blocked by:** None.

**Status:** resolved

- [x] 对照固定上游 analyze_build.py 与 compile_tuning.cmake，核实锁定产品工具链/Ninja 元数据兼容性。
- [x] 在同环境记录 clean/incremental 构建时间、资源开销与缓存条件；不直接复制固定并行数或放宽 warning policy。
- [x] 核实已存在的 Profiler/Console 入口，记录可用指标、开销边界和开发模式/USB 约束；实际设备开销测量保留。
- [x] 构建分析、编译策略、Profiler 三项分别给出收益、代价、采用/延后建议；实际采用有独立范围与验收票。
- [x] 记录命令、工具/版本和测量值，Markdown 检查通过；未测量项明确保留，工具工作不阻塞首批可靠性。

## 本线隔离进展

2026-10-16：完成源码入口审计。产品没有通用 Console REPL；可用入口是按配置启用的 M2 生命周期堆快照、M6 PWR 资源/RuntimeJsAsync 栈采样、Runtime render/timer profile，以及复用既有 Developer Mode USB 测试协议的只读快照/截图。指标、开销边界和设备待验条件见[离线审计记录](../records/2026-10-16-offline-theme-profiler.md)。

2026-10-04：源码、工具和真实 staging/镜像实验见[隔离核查记录](../records/2026-10-04-resource-staging-tools-audit.md)。记录只属于独立源码快照；未合入原 checkout，状态和未完成验收保持开放。


2026-10-05：隔离交付已三方整合入当前 checkout；新增 Core 补丁按当前组合重新准确应用，整合中两处空 Overlay 重试回归已修复。联合 host checks、构建和设备结果见[联合整合记录](../records/2026-10-05-joint-integration.md)。此前隔离阶段记录保留；本票未满足的条件继续开放。


## Resolution

2026-11-01 独立证据对账确认本票五项评估条件均已完成，本次只修正原票状态，没有新增工具采用、固件构建或设备结论：

1. 固定 Super commit、analyze_build.py／compile_tuning.cmake SHA 与锁定 Ninja／工具链兼容性已实际核查。
2. 同环境 clean 486.35 秒、未改输入 incremental 2.88 秒，以及 time -l／缓存与并发限制已有实际记录；不将该数值解释为 ccache 收益或隔离性能基准。
3. 实际 Profiler／Console 入口、指标可用性、配置与 USB 限制已核查；设备真实开销明确未测。
4. 构建分析器建议手动 artifact 使用，编译调优延后实测，Memory 有条件复用／Thread 延后；没有擅自采用并行数、编译 flags 或新 USB reader。
5. 命令、版本、测量值与当时 257 项 Markdown 检查通过已归档；未测量项保持显式限制。当前恢复 checkout 的文档 gate 另行运行，不能用历史通过替代本轮结果。

证据：[工具与构建观测](../records/2026-10-04-resource-staging-tools-audit.md)、[Profiler 入口审计](../records/2026-10-16-offline-theme-profiler.md)、[联合整合](../records/2026-10-05-joint-integration.md)、[本次独立对账](../records/2026-11-01-build-profiler-evaluation-reconciliation.md)。实际调优采用、设备开销及其他票的物理／性能门槛不由本次关闭。
