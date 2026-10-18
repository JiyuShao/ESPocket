# 02 — 设计系统能力调用契约

**Status:** resolved

**Blocked by:** 无；[01 功能基线](01-capability-policy-design.md)已获用户确认。

## What to build

基于既有 espocket_semantics 与 Brightness，交付系统能力调用契约提案，明确 Owner 定义、可信调用、参数化执行策略、确认和提交、进度/结果、观察/失效及会话音频的 Interface。设计提案可评审，不实施 firmware，不重复 009 的开发票。

## Acceptance Criteria

- [x] 核查现有类型及亮度实现，明确复用部分和具体缺口。
- [x] 在 development 权威位置写出供应商无关的目标契约，含具体调用示例。
- [x] 模型可填参数与系统可信关联分开，确认绑定参数和目标代次；Owner 提交重查具备同步边界。
- [x] 结果、进度、重复、取消、观察和生命周期规则与已接受功能一致。
- [x] 明确类型化 Owner Interface 与 Provider JSON seam，不增加并行 registry、权限库或状态机。
- [x] 执行文档检查并核对本范围错误，实施依赖回接既有 009 工作，未实施或宣称固件支持。

## Validation

运行 `python3 scripts/docs/check.py --markdown` 和范围内空白检查；本票不运行 firmware 测试或设备操作。


## Resolution

2026-10-18：交付 [系统能力调用契约提案](../../../docs/development/ai-capability-contract.md)，包含能力声明、模型请求/可信调用区分、类型化准备和参数化准入、确认提交序列、结果进度、事件/生命周期及会话音频规则。已只读复核与现有 Registration/Permission/LifetimeScope/Brightness 兼容，不增加并行 manager 或状态库。提案未升级任何 C++ ABI 或 Provider 实现；009/04、05、08 已关联后续实施约束。

已运行 Markdown 与范围空白检查，本范围无报错。全仓 Markdown 检查当次被并行 034 的 `02-monochrome-system-ui.md` 标题、Status 和 blocking edge 格式阻塞，详见[核查记录](../records/2026-10-18-invocation-contract-baseline.md)。不修改该任务文件，不声称全仓通过。

2026-10-18 后续澄清：用户询问 MCP/tool calling 兼容与权限风险声明，已核对官方规范并补充标准字段映射、strict 约束、结果 envelope、annotations 与内部准入分工。中立 schema 示例不能原样发送，最终互操作需按锁定协议/实际客户端验证。记录见 [协议映射核查](../records/2026-10-18-tool-protocol-mapping.md)，不改变本票设计提案交付或宣称固件实现。
