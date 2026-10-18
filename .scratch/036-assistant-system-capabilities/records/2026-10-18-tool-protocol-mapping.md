# MCP / tool calling 映射与权限风险声明

日期：2026-10-18。用户询问契约是否符合 MCP/tool calling，以及权限和风险是否需要单独声明。本轮核查官方文档并补充目标契约，不修改 firmware。

## 官方来源与结论

- [OpenAI function calling](https://developers.openai.com/api/docs/guides/function-calling)：工具以 name/description/parameters 和 function 类型声明，strict schema 要求额外字段关闭和必填规则；执行代码仍在应用侧。Responses 与 Chat Completions 的封装不同。
- [MCP 2025-11-25 Tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)：inputSchema、可选 outputSchema/annotations、structuredContent 和 isError；annotations 不等于实际权限。
- [MCP 最新 Tools](https://modelcontextprotocol.io/specification/latest/server/tools)：本次页面标示 2026-07-28，协议版本和结果格式有演进，不能把最新页面直接当作锁定 SDK 已支持。
- [ToolAnnotations schema](https://modelcontextprotocol.io/specification/2026-07-28/schema#toolannotations)：readOnly/destructive/idempotent/openWorld 均为可选 hints，destructive=false 表示仅增量添加，不能简单映射“可逆=非破坏”。
- [MCP Authorization](https://modelcontextprotocol.io/specification/latest/basic/authorization)：授权属于传输接入语义，HTTP 可采用 OAuth/scope；不替代设备逐次操作准入与本机确认，本地工具不因此必须启动 OAuth server。

现有契约可经 Adapter 映射，但此前 `schema_version` / `input_schema` 示例是内部中立描述，不能称作可直接发送的 MCP/OpenAI 标准对象。现已在[契约](../../../docs/development/ai-capability-contract.md)明确字段映射、返回 envelope、权限要求与实际 Permission 区分，以及风险和 annotations 的不同地位。

## 本地 SDK 证据

锁定 `firmware/managed_components/espressif__mcp-c-sdk/src/esp_mcp_engine.c` 声明 `MCP_PROTO_LATEST_KNOWN=2025-11-25`、`MCP_PROTO_DEFAULT=2025-03-26`；具体协商取决于实际配置与连接，不能说当前都协商到最新版本。

`include/esp_mcp_tool.h` 已有 `esp_mcp_tool_set_annotations_json`、`esp_mcp_tool_set_output_schema_json`、structuredContent/result builder 与扩展 callback 的公开 seam。Brookesia 包装是否完整投影这些字段、业务 Owner schema 和授权是否接入，仍须逐项实施验证；有底层函数不等于产品链路已经接通或符合全部规范。

内部访问要求依操作/字段/目标/caller 声明，风险基础与副作用事实归 Owner，System 装配固定产品执行策略；最终 Permission 每次及提交前计算。不添加平行 registry 或权限存储，工具参数不接受模型自报的授权。

## 验证

本轮 `python3 scripts/docs/check.py --markdown` 通过（478 个 Markdown 文件），范围空白检查通过。此前 034 的格式阻塞已不再出现；该任务文件未由本轮修改。未执行 firmware 构建、设备操作或协议互操作测试。
