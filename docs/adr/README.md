# Architecture Decision Records

ADR 记录替代方案代价显著、需要长期保持可追溯的 ESPocket 决策。产品行为以 `docs/design/product/` 为权威，当前与目标结构以 `docs/design/architecture/` 为权威。

`Recorded` 表示 ADR 被正式补录和接受的日期，不代表决策最早出现的时间。无法从历史证据确认首次决策日期时，`Origin` 明确写为未知；迁移来源见[文档拆分记录](https://github.com/JiyuShao/ESPocket-Private/issues/84)。

| ADR | Status | Decision |
|---|---|---|
| [0001](0001-espocket-is-a-product-layer-over-brookesia.md) | accepted | ESPocket 保持为 Brookesia 之上的产品层。 |
| [0002](0002-watch-face-is-the-only-home.md) | superseded by 0011 | Watch Face 是唯一 Home；旧 Root Back 决定已替换。 |
| [0003](0003-native-and-runtime-share-the-system-core-contract.md) | accepted | Native 与 Runtime App 共享一套产品 lifecycle 契约。 |
| [0004](0004-core-owns-the-runtime-package-trust-gate.md) | accepted | Core 持有单一 fail-closed Runtime package trust gate。 |
| [0005](0005-launcher-projects-core-committed-app-state.md) | accepted | Launcher 投影 Core committed App state。 |
| [0006](0006-ai-semantic-access-stays-with-real-owners.md) | accepted | AI semantic access 保留在真实 Owner 边界。 |
| [0007](0007-ai-authority-comes-from-user-goals.md) | accepted | AI authority 来源于已确认用户目标。 |
| [0008](0008-app-ai-capabilities-follow-the-running-instance.md) | accepted | App AI capability 跟随一个 Running Instance。 |
| [0009](0009-ai-native-is-a-foundational-design-dimension.md) | accepted | AI Native 是底层设计维度。 |
| [0010](0010-app-cards-are-app-surfaces-in-home-space.md) | superseded by 0011 | App Card 是同一 App 在 Home Space 的专门形态；旧 Root Back 决定已替换。 |
| [0011](0011-app-root-has-no-back.md) | accepted | App Root 无 Back；ESPocket 保存 App 页面栈。 |
| [0012](0012-official-settings-keeps-its-navigation-owner.md) | accepted | 官方 Settings 保留导航事实源；ESPocket 适配快照与 Back。 |

| [0013](0013-app-controls-back-presentation.md) | accepted | 所有 App 可定制 Back UI 与手势，不要求可见按钮。 |
| [0014](0014-runtime-card-starts-declarative.md) | accepted | Runtime Card 首版声明式呈现，框架管理生命周期，独立 JS 业务回调延后。 |

| [0015](0015-runtime-async-stack-patch-exception.md) | accepted | Runtime JS 0.8.3 异步栈配置补丁的限定例外。 |

决策变更时新增 superseding ADR，并让新旧记录相互链接。不得静默改写已接受 ADR 的决定。

| [0016](0016-maintained-upstream-fixes.md) | accepted | 允许维护真实 Owner 内的上游 bug 修复，精确应用锁定版本补丁。 |
| [0017](0017-overlay-arbitration-preserves-request-ownership.md) | accepted | Shell 仲裁 Overlay 输入；Core 保持请求身份、队列与期限。 |

| [0018](0018-developer-mode-allows-unsigned-packages.md) | accepted | 仅开发者模式允许未签名 Runtime 包；Core 安装边界与其余验证要求继续有效。 |

| [0019](0019-reuse-protected-package-verification.md) | accepted | 安装完整验证，保护内容修改，重启与启动复用绑定版本和信任配置的持久结果。 |
| [0020](0020-shell-navigation-commits-on-release.md) | accepted | System 默认导航手势只在 Release 提交，防止持滑误触发点击。 |
| [0021](0021-assistant-session-survives-page-navigation.md) | accepted | Assistant Session 独立于前台页面，复用既有 Service 会话边界。 |
| [0022](0022-assistant-activation-reserves-top-center-touch.md) | superseded by 0023 | 旧 Assistant 顶端按住入口及保留触区，已由运行时 AI 键替代。 |
| [0023](0023-assistant-uses-dedicated-runtime-key.md) | accepted | 正常运行时 BOOT 复用为 AI 键，PWR 保留原职责；取消 Assistant 触摸保留区。 |
| [0024](0024-fixed-ai-vocabulary.md) | accepted | Assistant 领域固定六个 System 核心概念和三个应用可见概念，其他术语降为契约属性或实现细节。 |

| [0025](0025-layered-testing-and-evidence.md) | accepted | 采用六层测试模型、官方工具执行基础设施与 ESPocket 业务证据层，Product Candidate 和 Test Image 分离。 |

| [0026](0026-development-integration-and-verified-release-promotion.md) | accepted | 开发集成与已验发布批次晋升分离，固定 release 独立验收。 |
| [0027](0027-formal-vertical-slice-release-gates.md) | accepted | 闭环功能切片以形式化字段准入冻结候选，开发线与发布线并行。 |
| [0028](0028-execution-status-separate-from-matt.md) | superseded by 0029 | 以独立执行记录表达实际工作流的早期方案。 |
| [0029](0029-delivery-stage-and-execution-observation.md) | accepted | 用 `Delivery Stage` 表达用户主阶段，用 `Execution Observation` 记录后台事实，并由正式代码校验锁、依赖和证据。 |
| [0030](0030-agent-workflow-engine.md) | superseded by 0032 | 用 Agent Workflow Engine 统一事件入口、工作流看板、唯一 Scheduler Loop 和资源并行边界。 |
| [0031](0031-shared-develop-checkout-and-child-worktrees.md) | accepted | Tech Lead 与 Orchestrator 共用 `develop` 集成 checkout；只有子任务使用独立 worktree。 |
| [0032](0032-disabled-workflow-engine-manual-matt-github.md) | superseded by 0034 | 暂停本地 Workflow Engine，恢复手动 Matt/GitHub 流程；自动派工入口 fail closed。 |
| [0033](0033-read-only-github-issue-migration.md) | accepted | 先以只读适配器观察 GitHub Issue 映射，再切换任务权威。 |
| [0034](0034-github-issues-authoritative-local-tracker-retired.md) | accepted | GitHub Issue 成为唯一任务权威，退役本地 tracker 与调度引擎。 |
| [0035](0035-native-host-simulator-for-product-e2e.md) | accepted | 使用 The-Badge 风格的原生 Host 产品组合承载 PC 端到端测试。 |
