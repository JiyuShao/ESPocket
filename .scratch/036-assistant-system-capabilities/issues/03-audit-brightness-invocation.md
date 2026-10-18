# 03 — 审计亮度调用契约的兼容性与执行正确性

**Status:** resolved

**Blocked by:** 无；用户授权基于现有代码只读审计，临时测试允许，不修改生产代码。

## What to build

以现有亮度为唯一完整样本，核查依赖锁定、真实注册与调用、MCP 2025-11-25 和目标 Responses function tool 映射；用最小 host 复现核查执行边界。原设计为待验证主张，不扩大能力、架构或实施工作。

## Acceptance Criteria

- [x] 固定受审源码身份，区分锁定依赖、本地 SDK 源码与产品实际接通。
- [x] 追踪外部参数至 Owner 与结果，标出可信身份、准入、确认的真实缺失边。
- [x] 交付字段映射与规范/SDK/产品/验证四层证据，明确权限、风险和 annotations 的责任边界。
- [x] 复用既有 host 测试，以临时材料验证原始参数、重复、撤销/取消竞态及写后未知；未实现确认/过期不冒充验证通过。
- [x] 按必须修复、低成本、延后、不值得做提出最小改动与停止条件。
- [x] Markdown 检查和范围空白检查完成，生产代码未修改。

## Validation

既有 semantics unittest；临时 Brightness C++ 探针；真实 MCP SDK serializer/property/data 和原样抽取 engine 函数的 host 探针；`python3 scripts/docs/check.py --markdown`。完整固件、设备与真实 Provider/API 互操作不在本次验证中。

## Resolution

2026-10-18：交付 [审计报告](../records/2026-10-18-brightness-invocation-audit.md)，含 147 个输入的源码身份、MCP/Responses 映射、亮度链路实际断点、最小报文、执行不变量及按必要性排序的建议。既有 2 个 semantics unittest 通过；11 个 Brightness 探针、SDK 参数/cache/结果探针观察与断言符合报告。SDK 验证也已从保存的源码快照离线重跑。确认、过期、真实 Provider/API 和设备行为未验证；没有修改生产代码。

首次全仓 Markdown 检查仅报告并行 031 的 `15-japanese-companion-audio.md` 未可达及 spec 未链接该 ticket，本范围无报错；未修改该工作。后续全仓检查已通过，共 483 个 Markdown 文件。范围空白检查无误，147 个受审输入无漂移。可离线复现的源码快照、临时探针和规范原文打包在 `/tmp/espocket-invocation-audit-20261018.tar.gz`。后续修复仍由既有实施工作持有，本票交付不代表接入已通过。
