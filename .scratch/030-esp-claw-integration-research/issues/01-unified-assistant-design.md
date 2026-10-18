# 01 — 核查小智与 ESP-Claw 组合接入

**Status:** resolved
**Blocked by:** None.

## What to build

基于乐鑫官方 ESP-Claw 固定源码与现有小智/Runtime/语义实现，提供统一交互入口的组合方案。仅完成调研与设计建议，不实施集成。

## Acceptance Criteria

- [x] 明确所研究 ESP-Claw 身份、固定 commit、许可、模型/工具循环、可嵌入接口和版本限制。
- [x] 核查现有小智的 MCP 工具入口、Chat 呈现与语义授权缺口。
- [x] 根据用户统一界面目标解释日常对话、设备/现有 App 控制与生成 App 的分工。
- [x] 解释 Lua skill 与 Brookesia JavaScript/BPK 的差异，给出候选、验证、安装和失败语义。
- [x] 根据用户追问核查真实 Brookesia Lua 后端，修正 JS 路线并非唯一选择，记录 Lua 的接入限制。
- [x] 根据用户追问完整梳理 Claw 能力、可选性、模型与本地执行分工，以及资源成本的证据边界。
- [x] 保存带来源的调研记录，运行 Markdown 检查并记录结果。

## Resolution

已形成[源码调研与组合接入建议](../records/2026-10-17-esp-claw-integration.md)：以现有小智对话为主路径，受控 MCP 工具连接 Owner semantic Action，Claw 仅承接受委托的 Runtime App 草稿任务；通过官方 SDK 构建候选，并由用户确认后沿用 Core 的统一安装/更新路径。

`python3 scripts/docs/check.py --markdown` 通过。没有修改 firmware、构建或访问设备；IDF 6 兼容、可信请求关联、长任务回填、Lua 后端接入、JS/Lua 生成与安装链路保持未验证。后续实现仍需单独收敛范围与验收条件。

## Comments

2026-10-17：官方 Brookesia 已有真实 Lua 后端，不能由本项目只引入 JS 推导出框架不支持 Lua。接入记录新增 Lua 路线，优先做兼容性验证；原 JS 生成流程保留为沿用现有链路的备选方案。

2026-10-17：补充解释 Claw 没有现成 Brookesia Service，包装为 Service 也不自动裁减其依赖；根据用户重量顾虑，增加设备端保留小智 MCP/Lua Runtime、外部生成构建的候选。未测量 Claw 实际资源占用，未新增集成实现。

2026-10-17：新增[完整能力梳理](../records/2026-10-17-esp-claw-capabilities.md)，按核心、可选能力和完整装配解释 Claw 的作用。特别区分长期记忆与历史、本地规则直达动作与模型推理、Lua 脚本与可安装 Runtime App；没有扩大集成实施范围。Markdown 检查通过（399 个文件），`git diff --check` 通过；没有修改 firmware。
