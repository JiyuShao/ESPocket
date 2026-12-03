# ESPocket 开发契约

本目录面向 Native App、Runtime App 和设备测试工具开发者，规定 ESPocket 产品框架额外提供的声明与协议语义。这里描述目标 API；实现完成情况和可执行工作以 [GitHub Issues](https://github.com/JiyuShao/ESPocket/issues) 为准。

- [App Page、Card 与 Back 开发 API](app-navigation-card-api.md)：App 声明、导航、Back、Card 生命周期及错误处理；包含[主题开发规范](app-navigation-card-api.md#主题开发规范)，界面优先使用主题样式与颜色变量。
- [App 暂停与用户活动](app-suspension-and-activity.md)：同次实例、重叠暂停原因、异步完成及有效活动准入。
- [Native App 自绘与多点输入](native-content-api.md)：App 容器挂载、token 失效、资源清理与受控多点帧。
- [Native App 的 IMU 与鼠标输入](device-input-api.md)：共享传感器使用权、样本有效性、标准 HID、安全连接与有界配对。
- [Runtime 包发行输入](runtime-release.md)：签名包、metadata 和真实发布门槛。
- [交互自动化测试协议](interaction-test-protocol.md)：开发者模式、USB 命令、快照和证据边界。
- [分层测试体系](testing-strategy.md)：六层测试模型、官方工具分工、风险门禁和不可变证据。
- [The-Badge PC 模拟器核查](research/the-badge-simulator-analysis.md)：共享产品代码、Host 适配层、GUI 控制和 ESPocket 方案比较。
- [原生 Host 模拟器规范](host-simulator-spec.md)：`espocket_sim` 的构建、平台、协议、截图、证据和验收契约。
- [Host 依赖审计](host-dependency-audit.md)：直接依赖矩阵、真实 production fixture 边界、风险和验证基线。
- [PC 端模拟器与端到端测试调研](research/pc-simulator-and-e2e-testing.md)：现有 Host、真机测试能力、ESP-Brookesia 模拟后端和后续最小可行架构。
- [NAV-MIN-01 分层证据索引与收口报告](nav-min-01-closure-report.md)：ESPO-6～ESPO-10 的状态、identity、限制和 attempt 保留规则。
- [本地 GitHub REST API](github-api.md)：只读仓库／PR／CI 核对与带版本漂移保护的批次 PR 入口。
- [内存与存储资源契约](resource-budget-contract.md)：跨模块预算归属、资源类型、变更复验与构建／设备证据要求。

- [系统能力兼容 seam](system-capability-seams.md)：状态、调试、环境刷新、Files、显示源与配网的目标接口边界。
- [系统能力调用契约](ai-capability-contract.md)：Owner 能力声明、可信调用关联、参数化准入、确认提交、结果与生命周期的目标契约提案。

产品必须呈现的行为以[产品设计](../design/product/README.md)为准；模块所有权以[架构视图](../design/architecture/README.md)为准。本目录的示例名称与字段是接口设计草案，具体语言绑定及线缆格式需在对应实现工作项中确定并版本化。
