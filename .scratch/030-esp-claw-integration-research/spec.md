# ESP-Claw 接入调研与方案

Sequence: 030

Status: resolved
Blocked by: None.

## Problem Statement

用户询问 ESP-Claw 如何接入 ESPocket，并进一步明确希望沿用已有小智，在一个交互界面中完成日常对话、设备和现有 App 控制，以及通过对话生成、修改 App。需要区分可以复用的对话/工具入口、尚未接通的授权语义，以及 ESP-Claw Lua 执行模型与现有 JavaScript Runtime App 的差异。

## Solution

核查乐鑫官方 ESP-Claw 与本仓库源码，提供以现有小智对话为入口、Owner semantic Action 为设备执行路径、Claw 为专项任务执行器的渐进接入建议。后续按用户要求形成最小任务核心的裁剪计划，明确模块取舍、源码依赖拆分、资源测量与 App 生成验收。交付为调研与可评审方案，不代表实施方案已获接受。

## User Stories

1. 用户在一个聊天界面中表达目标，无需手动选择小智或 Claw。
2. 用户能了解现有对话、受控设备操作与生成 App 分别缺少哪些实现。
3. 用户能评审生成候选、验证、安装确认和更新失败保留旧版本的流程。
4. 用户能评审 Claw 首版保留与关闭范围、裁剪步骤，以及在现有语音产品上验证资源成本的方法。

## Implementation Decisions

- 依据官方 `espressif/esp-claw` 固定 commit 与本地源码作判断；不把同名项目或 README 愿景视为已实现能力。
- 用户要求统一交互入口；建议先保留小智语音/日常对话，通过受控 MCP 工具访问真实 Owner，再引入 Claw 专项任务。
- 设备控制继续受 [009/03–05](../009-ai-native-foundation/spec.md) 的 Assistant、authorization、取消与结果语义约束；本 Effort 不改变其状态或实施范围。
- 对话生成 App 继续采用 Core 安装与信任规则；本项目当前接入 JavaScript 后端，但上游已有真实 Lua 后端。后续优先验证 Claw 生成 Lua → Brookesia Lua Runtime App 的路线，并保留沿用现有 JS 链路的比较方案；上游 Lua skill 不自动满足本平台 App contract。
- 本轮不修改产品契约或 ADR；所有新增模块、接口名称、任务状态和部署位置均为建议。
- 裁剪首版建议保留单任务 core 与受控工具/context Interface，移出完整示例与并行 manager/router/runner 装配；Lua 应用执行由 Brookesia backend/Core 承担，新增 Lua 的成本独立测量。具体范围和拟实施阶段由 02 持有。

## Testing Decisions

- 对上游事实给出固定 commit 的源码链接，将本地事实、方案与未验证项分开。
- 修改 Markdown 后运行 `python3 scripts/docs/check.py --markdown`。
- 不以源码核查代替 IDF 6 编译、内存、网络、语音、工具调用或安装真机验收。

## Out of Scope

实现或接入模型、修改 firmware 与现有 App、安装依赖、构建/刷写、重新定义正式发布信任，以及接受新的全局 manager、Lua App 执行模型或外部服务。

## Tickets

- [01 — 核查小智与 ESP-Claw 组合接入](issues/01-unified-assistant-design.md)
- [02 — 制定 ESP-Claw 裁剪与分阶段接入计划](issues/02-minimal-claw-plan.md)

## Further Notes

- [调研与接入建议](records/2026-10-17-esp-claw-integration.md)
- [Claw 能力图谱与资源成本边界](records/2026-10-17-esp-claw-capabilities.md)
- [裁剪依赖核查](records/2026-10-17-esp-claw-trimming-evidence.md)
- [小智与 Claw 的模块差异和复用](records/2026-10-18-xiaozhi-claw-reuse.md)
- [AI Native 架构](../../docs/design/architecture/07-ai-native.md)
- [真实 Owner 语义访问](../../docs/adr/0006-ai-semantic-access-stays-with-real-owners.md)
- [授权来源](../../docs/adr/0007-ai-authority-comes-from-user-goals.md)
- [Runtime 包信任](../../docs/design/product/05-runtime-package-trust.md)

## Comments

2026-10-17：用户说明目前尚不确定具体能力分工，最终目标是一个界面同时支持对话、控制设备/现有 App、生成/修改 App。方案因此以小智与 Claw 组合为主，不要求用户先选择一个模型或引擎。

2026-10-17：用户追问 Brookesia 的 Lua 支持。核查官方固定 commit 确认已有 `brookesia_runtime_lua 0.8.2`，依赖 Lua `^5.5.1`，与 Claw 的 Lua 依赖范围一致。此前 JS 生成建议基于本项目现有装配，不构成框架只支持 JS 的结论；记录已补充 Lua 后端路线、异步桥限制和未验证项。没有新增后端、更新依赖或改变产品执行模型。

2026-10-17：用户询问 Claw Service 并提出重量顾虑。记录已区分现成 Claw 组件组与需要实现的 Brookesia Service Adapter，并增加“小智 MCP + Lua backend + 外部生成/构建端”的轻量比较方案。Claw 尚未被接受为必要依赖，没有修改实施范围。

2026-10-17：根据用户要求重新梳理完整能力，增加独立记录，覆盖多轮工具执行、Lua、Skills、记忆、自动化、MCP、IM、联网、看图与多 Agent，并区分核心、可选模块和完整示例。明确本地规则执行可以绕过模型，完整项目资源要求不等于最小核心增量占用；此前专项 App 生成分工只是候选建议。

2026-10-17：用户要求给出 Claw 裁剪计划。02 完成核心/可选模块取舍、事件发布与模型/媒体依赖拆分、任务配额、P0–P5 推进顺序及资源回归门槛。当前只完成计划，没有把裁剪实现、Lua backend 接入或 App 生成闭环记为已完成，也没有新增 firmware 依赖。

2026-10-18：补充小智/Claw 模块对照和复用路线。小智设备客户端已有 MCP 工具入口，不能推断其服务端无法多轮执行；优先共用真实 Owner、受控草稿工具及系统会话，Claw 按需提供设备侧执行循环。当前 02 的页面退出语义已按 ADR-0021 改为 Assistant Session 跨页面存在，Chat 仅解绑呈现；历史记录保留原日期事实。本轮无 firmware 变更。
