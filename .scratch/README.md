# Local work index

`.scratch/` 是任务、依赖、状态、验收结果与历史证据的唯一工作入口。每个 Effort 使用一个 Spec、按 Sequence 排列的 tickets 和可选 records；具体规则见 [issue tracker 指南](../docs/agents/issue-tracker.md)。

## Effort registry

| Sequence | Effort | 来源 |
|---:|---|---|
| 001 | [ESPocket System](001-m1-system/spec.md) | 已接受 System 工作回填 |
| 002 | [Native App Validation](002-m2-native-app/spec.md) | 已接受 Native 工作回填 |
| 003 | [Runtime App Validation](003-m3-runtime-app/spec.md) | 已接受 Runtime 工作回填 |
| 004 | [Device Capabilities](004-m4-device-capabilities/spec.md) | 设备能力工作回填 |
| 005 | [Application Ecosystem](005-m5-application-ecosystem/spec.md) | 应用生态工作回填 |
| 006 | [Home and Display State](006-m6-home-display/spec.md) | Home 与显示状态工作 |
| 007 | [Navigation Surfaces](007-m7-navigation/spec.md) | 系统导航工作 |
| 008 | [App Interaction Contract](008-m8-app-contract/spec.md) | Native/Runtime App 交互工作 |
| 009 | [AI Native foundation](009-ai-native-foundation/spec.md) | 既有 AI Native 设计 Effort |
| 010 | [文档重组](010-docs-reorganization/spec.md) | 文档迁移与工作入口整理 |
| 011 | [Home Space gesture hardware prototype](011-home-space-gesture-prototype/spec.md) | 2026-09-30 用户确认的交互样机 |
| 012 | [真机交互自动化开发契约](012-test-automation-contract/spec.md) | 2026-09-30 用户要求定义所有权、协议与 API |
| 013 | [Firmware structure refactor](013-firmware-structure-refactor/spec.md) | 2026-10-01 用户确认的结构整理 |
| 014 | [App Page、Card 与 Back 开发契约](014-app-navigation-card-contract/spec.md) | 2026-10-01 用户确认的导航开发契约 |
| 015 | [测试目录与设备测试职责重构](015-test-layout-refactor/spec.md) | 用户确认测试分层设计后要求整体实施 |
| 016 | [上游文档与兼容目录整理](016-upstream-maintenance-layout/spec.md) | 用户确认 compat 与 patches 分开并要求整理 upstream |
| 017 | [现有界面主题变量迁移](017-theme-token-migration/spec.md) | 用户要求现有页面按主题开发规范迁移 |
| 018 | [System 与 CircularShell 参考审计](018-system-super-reference-audit/spec.md) | 2026-10-04 用户在 grill-with-docs 中选择完整系统审计 |
| 019 | [System 与 CircularShell 整改及 Super 功能对齐路线图](019-system-shell-remediation/spec.md) | 2026-10-04 用户确认完整后续整改范围，并提出默认对齐 Super 已接通功能 |
| 020 | [聊天与计算器本地 Runtime App 包](020-local-runtime-apps/spec.md) | 用户要求将聊天与计算器迁为本地 Runtime App 包，并替换 Store 安装版 |
| 021 | [全局下拉 Quick Settings](021-global-quick-settings/spec.md) | 用户要求任何页面和场景下拉打开 Quick Settings |
| 022 | [Loading 呈现与全仓分层审查](022-loading-code-audit/spec.md) | 用户要求改进 Loading 并使用 code-review 全仓检查分层与硬编码 |
| 023 | [主题、渲染、电源与启动 Owner 整改](023-owner-seam-remediation/spec.md) | 用户批准 code-review 后四项整改方案 |
| 024 | [Shell Overlay 呈现集中与真实 interface 回归](024-shell-overlay-presentation/spec.md) | 用户选择架构候选01并确认范围与最终方案 |
| 025 | [前台恢复投影与隔离构建候选流程](025-restoration-candidate-flow/spec.md) | 用户批准 Running Instance 前台恢复投影与隔离构建候选流程 |
| 026 | [聊天 App 异步操作归属](026-chat-operation-ownership/spec.md) | 用户选择架构候选01并确认范围及旧结果失效语义 |
| 027 | [旧票核对、离线可靠性与统一验收候选](027-reliability-closeout/spec.md) | 用户要求核对 017、019/01–05、08，验证离线可靠性并准备统一真机候选 |
| 028 | [The-Badge Native App 迁移](028-badge-native-app-migration/spec.md) | 2026-10-09 用户指定迁移应用，grill-with-docs 第一轮已确认 |
| 029 | [电子吧唧开源调研与 App 方案](029-electronic-badge-research/spec.md) | 2026-10-17 用户要求调研 ESP32 电子吧唧仓库并分析 App 方向 |
| 030 | [ESP-Claw 接入调研与方案](030-esp-claw-integration-research/spec.md) | 2026-10-17 用户询问 ESP claw 如何对接 ESPocket |
| 031 | [Chronos 表盘兼容性调研与接入方案](031-chronos-dials-research/spec.md) | 2026-10-17 用户要求核查 Chronos Dials 下载与 ESPocket/fbiego 转换链 |
| 032 | [系统内存与存储约束](032-resource-contract/spec.md) | 2026-10-17 用户要求固化跨模块内存与存储约束 |
| 033 | [ESP32 开源系统设置页调研与复用决策](033-settings-open-source-research/spec.md) | 2026-10-17 用户要求比较市面开源设置页并决定复用或扩展现有 Settings |
| 034 | [Launcher 与黑白系统界面](034-radial-launcher/spec.md) | 环形历史保留；用户后续选定黑白六宫格，由统一验收会话实施与测试 |
| 035 | [ESPocket 产品设置应用](035-035-product-settings-app/spec.md) | 用户 2026-10-18 明确要求新建产品 Settings App 并实现 P0/P1 功能 |
| 036 | [AI 系统能力与执行策略方案](036-assistant-system-capabilities/spec.md) | 用户要求梳理 AI 能力并形成架构方案 |
| 037 | [中英文 README 与分类界面图集](037-bilingual-readme/spec.md) | 用户要求英文优先的中英文 README、完整第三方来源与主要功能分类截图 |
| 038 | [完整开发版迁移至私有远程](038-private-development-remote/spec.md) | 用户要求替换远程并提交当前完整开发版到 ESPocket-Private |
| 039 | [并行开发、可观测集成与单真机统一验收](039-parallel-delivery/spec.md) | 用户取消／退休；原合同与验收历史保留，业务与设备责任回各原票 |
| 040 | [分层测试体系与证据规范](040-testing-strategy/spec.md) | 用户确认按官方工具分层，覆盖全项目与分层发布门禁 |
| 041 | [Native Weather](041-native-weather/spec.md) | Weather Native App 与后续验收 |
| 042 | [轻量刷机路径](042-flash-path-simplification/spec.md) | 现行设备准入与轻量部署方案 |

## 当前工作入口

- 历史 develop/release/main 分支迁移与 loop 设计保留在已退休的[039](039-parallel-delivery/spec.md)，不恢复其派工；当前授权、角色与执行入口见[项目团队协议](../docs/agents/team.md)。测试与证据责任见[040](040-testing-strategy/spec.md)，具体业务验收仍由各原票持有。
- 系统导航源码与真机验收：[007](007-m7-navigation/spec.md)。
- Navigator、Back、Native/Runtime 绑定及 Card 实现：[014](014-app-navigation-card-contract/spec.md)。
- Native/Runtime 回收与共同交互验收：[008](008-m8-app-contract/spec.md)。
- 设备能力剩余发布条件：[004](004-m4-device-capabilities/spec.md)。
- Store、包信任、Runtime isolation 与分发发布条件：[005](005-m5-application-ecosystem/spec.md)。
- 测试自动化、结构整理和 AI Native 分别见 012、013、009 的 Spec 与依赖。

本页提供入口，不复制 Spec/ticket 的状态。迁移与去重结果见 [010/08](010-docs-reorganization/issues/08-unify-task-acceptance-records.md)。

## 分配与推进

- Effort 首次登记时获得三位全局 Sequence；目录格式为 `<Sequence>-<slug>`。Sequence 不重排、不复用，标题变化时保留。
- 001–008 的目录保留历史名称中的 m1–m8，以保持路径及来源可追溯；这些编号不再定义阶段或状态。
- Spec 定义范围、整体状态和完成条件；ticket 定义执行内容、依赖和验收。records 保存有日期的历史事实，不决定当前状态。
- 新 Effort 通过 `scripts/tracker/new-effort.py` 分配 Sequence。已完成与 wontfix 的工作继续保留。
- 在用户已授权的 Effort 中，依赖已解决且为 `ready-for-agent` 的票组成就绪集合；按 [主 Agent 协议](../docs/agents/coordinator.md)核对范围、Owner 与预算后并行领取。`ready-for-human` 是人工／设备待办。跨 Effort 依赖优先于编号；外部 blocker 未解除时保持等待。
