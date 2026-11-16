# ADR-0025: 分层测试与不可变证据

- Status: `accepted`
- Recorded: 2026-10-19
- Origin: 用户确认的分层测试体系与官方工具迁移方案

ESPocket 采用六层测试模型：静态检查、单元/组件、Host 业务链路、协议模拟、真机合成输入和物理硬件验收。官方工具（Unity/CMake、pytest、pytest-embedded、idf.py/esptool 和可选 QEMU）负责执行基础设施，ESPocket 保留 Owner 语义、Test Adapter、业务断言和证据限制；这样可以获得标准化设备编排而不丢失 Launcher、Running Instance、Assistant、恢复和清理等产品契约。产品候选与可注入故障的测试镜像分离，Host/模拟结果不能升级为硬件通过；每个 attempt 使用不可变报告，失败不能被后续重试覆盖。

## Considered Options

- 只使用官方框架：无法表达 ESPocket 的 Owner、snapshot、恢复和证据边界，仍需要重新实现业务语义。
- 只保留现有脚本：业务覆盖完整，但设备编排、目标 C/C++ 测试和 CI 约定不够标准化。
- 采用分层组合：官方工具承载执行，ESPocket 层承载语义和证据，允许逐步迁移并保持两类结论清晰。

## Consequences

PR 默认可以在无设备时运行 Host profile；硬件相关变更仍需在发布前补齐真机与物理证据。新增测试层和报告字段会增加维护成本，但能避免把模拟结果、合成输入或一次成功误报为整机通过。
