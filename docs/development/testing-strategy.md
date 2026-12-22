# ESPocket 分层测试体系

## 目标

ESPocket 的测试体系同时服务于两件事：让 Pull Request 快速发现软件回归，让发布候选获得真实硬件证据。Host 通过只能证明软件逻辑；真机合成输入只能证明设备上的软件入口；只有物理验收才能证明实体触摸、GPIO、显示、音频、I²C、Wi‑Fi、功耗和实际帧率。

测试结果必须保留证据类型、适用范围和限制。任何模拟、Host 或合成输入结果都不能升级为物理硬件通过。失败 attempt 永不被后续成功覆盖。

## 六层测试模型

| 层级 | 运行环境 | 主要问题 | 可以证明 | 不能单独证明 |
| --- | --- | --- | --- | --- |
| 静态检查 | 开发机/CI | 结构、接口、文档、依赖是否符合规则 | 格式、链接、契约和已声明的静态约束 | 运行时行为 |
| 单元/组件 | Host 或目标测试 App | 一个模型、组件或 Owner 是否正确 | 状态机、解析、生命周期、错误和资源边界 | 跨 Owner 真实调度与硬件 |
| Host 业务链路 | Host，真实生产代码加受控硬件替身 | 多个 Owner 串联时软件状态是否正确 | 启动、暂停、恢复、取消、失败清理和业务结果 | 真实屏幕、触摸、电气和声学 |
| 协议模拟 | Host，受控 transport | Test Driver 和 Test Adapter 是否正确处理协议、超时和清理 | 请求匹配、错误分类、序号、重试策略和证据生成 | 设备是否真的执行了请求 |
| 真机合成输入 | 真实产品候选或指定测试镜像、USB Test Adapter | 真实固件上的软件入口是否闭环 | Owner、Shell、App、snapshot、恢复和资源路径 | 实体触摸芯片、PWR GPIO、视觉观感和声学 |
| 物理硬件验收 | 真实设备和人工/仪器 | 产品在真实硬件上的表现是否达标 | 触摸、显示、音频、I²C、IMU、Wi‑Fi、功耗、帧率和断电行为 | 未覆盖的其他板卡或环境 |

前四层在设备不在时应持续运行。后两层只在固定的 Build Candidate、配置、资源、数据条件、测试版本和设备身份下运行。

## NAV-MIN-01：最小导航试运行基线

`NAV-MIN-01` 只冻结一条可追溯的导航闭环，不把场景调用链、测试层和证据约束混为一层。首跑路径固定为：

```text
hello → Watch Face/Launcher → Native Root → Detail → Back 返回 Root
      → PWR Home → release → final snapshot
```

- **测试层**回答“这层能证明什么”；仍是下表的六层。
- **场景调用链**回答“本次只观察哪条产品语义”；System/PWR、Shell、Native/Runtime App 是 Owner 边界，不是额外测试层。
- **证据约束**回答“输入、设备、报告如何绑定”；Product Candidate、Test Image、attempt 和报告身份不能互换。

### 六层边界、状态和证据矩阵

状态只允许使用 `PASS`、`FAIL`、`NOT_RUN`、`BLOCKED`。它们描述该层在本次基线中的结论，不把未执行层折算成通过：

- `PASS`：该层的必需断言和证据齐全，且结论没有超出“可证明范围”。
- `FAIL`：已执行并观察到断言失败、协议/状态错误、清理失败或证据自相矛盾。
- `NOT_RUN`：本次没有执行该层，且没有声称拥有该层结果；无设备时第五、六层默认使用此状态。
- `BLOCKED`：有明确前置条件未满足（例如候选身份、设备 lease、profile 或数据条件缺失），因此不能安全执行；不得用它代替已观察到的失败。

| 层 | NAV-MIN-01 的可证明范围 | 必需证据 | 限制与非结论 |
| --- | --- | --- | --- |
| 1. 静态检查 | 文档链接、声明的命令和现有契约结构可检查 | `python3 scripts/docs/check.py --markdown` 输出或等价 CI 记录、提交标识 | 不证明运行时导航或设备行为 |
| 2. 单元/组件 | 已覆盖的导航/输入/生命周期组件断言 | 相关 Host/组件测试命令及其原始结果 | 不证明跨 Owner 调度或硬件 |
| 3. Host 业务链路 | 在受控替身上的 hello、Root/Detail/Back/PWR/cleanup 业务语义 | `python3 scripts/check.py` 中相关测试结果，或独立 Host 测试结果 | 不证明真实固件、屏幕、触摸或 GPIO |
| 4. 协议模拟 | Driver/Adapter 的请求匹配、错误、序号、`inputBusy` 和清理处理 | 受控 transport 的协议测试结果；ACK 不得单独作为通过证据 | 不证明设备真的执行请求 |
| 5. 真机合成输入 | 固定镜像上由 Test Adapter 注入的同一条软件导航闭环 | 独立 attempt 的 `hello` identity、步骤快照、原始串口日志、release 和 final snapshot | 不证明实体触摸、PWR GPIO、视觉、声学；无设备只能 `NOT_RUN`/`BLOCKED` |
| 6. 物理硬件验收 | 真实触摸、PWR GPIO、显示观感及其他明确人工/仪器项目 | 独立人工或仪器记录，并标明设备和候选身份 | 不由 Host、协议模拟或 synthetic-input 替代；本基线不执行 |

### 基线排除项

本票不覆盖 Brightness、Quick Settings、Back 超时/确认分支、灭屏唤醒、全 App 矩阵、性能、在线 Store、资源压力、物理触摸、物理 PWR/GPIO、视觉、声学或其他硬件验收。它们可以在后续票据中单独建基线；把这些路径的结果写进本基线会扩大范围。

### 证据模板与当前字段边界

每个层级记录一条不可变结果，至少填写：

```text
baseline: NAV-MIN-01
layer: L1 | L2 | L3 | L4 | L5 | L6
scenario: hello | launcher | native-root | detail | back-to-root | pwr-home | cleanup
status: PASS | FAIL | NOT_RUN | BLOCKED
evidence_type: static | component | host | protocol-simulation | synthetic-input | physical-input
command: <实际执行的命令>
started_at: <RFC3339>
finished_at: <RFC3339>
result: <可观察断言和结果>
limitations: <不能证明的内容>
artifacts: <报告、日志、快照或人工记录的引用>
```

上述是记录模板，不是对 runner 已有 JSON schema 的新增承诺。当前设备 runner 实际报告已有 `attempt`、`startedAt`、`finishedAt`、`deviceId`、`deviceIdentitySource`、`transport`、`inputType`、`physicalInputVerified`、`visualVerified`、`limitations`、`profile`、`testSuite`、`status`、`identity`、`error`、`steps`、`snapshots` 和 `cleanup`；CLI 失败报告另有 `expectedImage`。现有 runner 的 `status` 只产生 `RUNNING`、`PASS`、`FAIL`，不产生本矩阵的 `NOT_RUN`/`BLOCKED`，也不自动产生 `baseline`、层级、场景 ID、源码 commit、候选产物 hash、配置/资源/数据 fingerprint 或人工证据引用。

因此，缺少上述外部绑定信息时只能把证据标为 `BLOCKED` 或 `NOT_RUN`，不能臆造字段或把已有 `PASS` 升格为完整基线通过。每次重试仍须新建 attempt；失败报告、原始日志和清理结果不得覆盖。

## 工具分工

官方工具提供执行基础设施，ESPocket 保留产品语义和证据判断：

| 工具/层 | 责任 |
| --- | --- |
| Unity + CMake | C/C++ 单元和组件测试，包含目标测试 App 与 Host 构建 |
| pytest | 跨组件流程、状态断言、故障注入编排和报告 |
| pytest-embedded | 真实 ESP32 的烧录、复位、串口、日志和设备 fixture |
| idf.py + esptool | 固件配置、构建、分区和部署校验 |
| QEMU | 可选的启动/协议 smoke；不承担显示、触摸、音频、I²C 或帧率结论 |
| ESPocket Test Adapter | `snapshot`、合成触摸/PWR、截图、release 和开发者模式准入 |
| ESPocket 业务层 | Launcher、App Page、Running Instance、Assistant、Owner、恢复、清理和证据限制的判断 |

现有 `scripts/check.py` 继续作为 Host 快速入口；现有 `run_device_tests.py` 和 `firmware/test/device/e2e/` 继续持有真机业务用例。目标是增加显式的上层编排 profile，而不是把六层压成一个默认会刷机的命令：

```text
host     -> 静态 + 单元/组件 + Host 业务链路 + 协议模拟
build    -> host + 锁定依赖 + 完整 Build Candidate
device   -> 指定候选 + pytest-embedded + USB Test Adapter
release  -> 六层门禁、物理待办和不可变证据索引
```

默认 profile 不连接设备、不刷写、不清除 NVS、不调用真实云端。`device` 和 `release` 必须显式提供设备清单 ID、端口、期望镜像 identity、profile、配置和数据条件。

## 测试代码与用例契约

测试代码按 Owner 就近放置：组件测试放在对应组件的 `test/`，跨 Owner Host 流程放在 `firmware/test/host/`，真机流程放在 `firmware/test/device/e2e/`，中心入口只负责编排和选择范围。

每个用例固定写五段：

1. **前置状态**：镜像、配置、数据、权限、网络、静音和设备状态。
2. **操作**：调用正式接口或 Test Adapter，不复制导航规则、不直接操作私有控件。
3. **可观察结果**：状态、序号、Owner 结果、资源计数、截图或测量值，以及 deadline。
4. **清理**：release、停止、Home、恢复输入、释放截图和最终 snapshot；清理失败就是失败。
5. **证据限制**：明确该用例能证明和不能证明的内容。

用例必须等待真实状态变化和单调序号，不使用固定 sleep 冒充完成。对同一输入重复运行产生新的 attempt；任何重试都保留原始失败。

## 测试镜像与产品候选

维护两类不可混用的固件输入：

- **Product Candidate**：发布或真机最终验收使用的完整产品固件，包含真实配置、资源、补丁和 App。它必须单独通过发布门禁。
- **Test Image**：使用同一生产代码边界、但打开诊断、故障注入、延迟注入或 sanitizer 选项的测试镜像。它用于制造异常场景和定位问题，不能替代 Product Candidate 的发布证据。

正式产品固件可以保留受开发者模式保护的 Test Adapter；默认关闭，命令能力以 `hello` 协商为准。Test Image 的额外能力必须在 manifest 中声明，并且不能被报告误标为产品候选身份。

## 选择范围与风险门禁

路径规则先选择基础测试，变更作者可以声明风险扩大范围。以下变化自动提升门禁：

| 风险 | 典型变更 | 最低要求 |
| --- | --- | --- |
| L0 | 文案、测试、无运行时影响的文档 | 静态检查和相关 Host 测试 |
| L1 | 单一模型、解析、业务规则 | 组件测试 + 相关 Host 链路 |
| L2 | 生命周期、导航、协议、资源或跨 Owner | Host 链路 + 协议模拟 + 构建候选 |
| L3 | 显示、触摸、音频、IMU、I²C、Wi‑Fi、调度或性能 | L2 + 真机合成输入 + 对应物理验收 |
| L4 | 分区、启动、板级配置、发布输入或上游补丁 | L3 + 完整 Product Candidate 发布验收 |

风险不能被作者降级。自动规则产生的范围、人工扩大范围和未覆盖原因都写入 attempt manifest。

## 证据与报告

每个 attempt 至少记录：

- requirement/ticket、测试层级、用例和风险等级；
- 源码 commit、补丁 manifest、配置、资源和测试版本 fingerprint；
- 镜像 identity、候选产物 hash、设备清单 ID、profile、数据条件和工具版本；
- 命令、开始/结束时间、步骤结果、原始日志、截图或测量文件；
- `PASS`、`FAIL`、`NOT_RUN`、`BLOCKED`、`NOT_APPLICABLE` 或 `STALE`；
- 清理结果、人工待办、可证明范围和限制。

报告是不可变 attempt。后续成功必须创建新目录和新报告，不能改写旧失败或把部分通过拼成整轮通过。主索引只引用权威报告，不接受手工把状态改成通过。

## 失败、超时和 flaky

验收用例不自动重试。超时、迟到回调、`invalid_state`、资源错误、输入清理失败和未解释的日志都保持失败。只有经过单独复现、记录根因和明确责任人的用例才能标记 `flaky`；隔离后仍不产生 PASS，也不能进入发布门禁的绿色统计。

失败处理顺序固定为：停止继续刺激 → release/停止清理 → 读取最终 snapshot → 保存串口和诊断日志 → 关闭设备占用 → 创建新的诊断 attempt。不能用失败后的 Home 或一次成功 snapshot 覆盖前面失败。

## 性能、资源和物理验收

性能门槛属于契约，不因测试不稳定而降低。报告必须区分模拟、转色、提交、音频等待、调度间隔和实际 HAL 完成，不能把 wall-clock 间隔直接称为 CPU 占比。

资源验收至少覆盖 Host/构建、启动正常路径、生命周期和空间不足；“能编译”“能显示”“能回 Home”不能单独证明内存或存储稳定。

物理验收集中在少量最终候选批次，覆盖：实体触摸与 PWR、真实屏幕观感、声学静音/播放、IMU 方向、I²C 恢复、Wi‑Fi、功耗、断电重启和实际帧率。没有设备时这些项目标为 `NOT_RUN` 或 `BLOCKED`，不伪造通过。

## CI 与发布门禁

PR 快速门禁运行 Host profile；固件变更触发 ESP-IDF 完整构建并上传不可变候选。设备和发布 profile 只在明确预约设备、候选和数据条件后运行。

按 [ADR-0026](../adr/0026-development-integration-and-verified-release-promotion.md)区分开发集成与产品晋升：普通软件变更可由 Host 证据经 PR 进入 develop；L2 变更必须有构建和协议/链路证据；L3/L4 变更在发布前必须补齐对应真机和物理证据。固定 release 的发布候选必须满足软件层全通过、相关硬件层通过、没有未解释失败，并保存最终状态和回退条件，才可自动创建／更新晋升 main 的 PR，由用户合并。

已验固定内容晋升不增加第二次产品人工确认；首次必要物理判断仍由原票持有。验收证据绑定源码、配置、依赖、资源、补丁、测试版本、数据条件和产物；main base、release head 或实际组合内容变化时重新核验并补齐受影响证据，不能只凭 release 名称或源码相同判定通过。详细操作及迁移状态见[主 Agent 协议](../agents/coordinator.md#分支与集成位置)。

## 迁移顺序

1. 发布本策略、证据 schema、风险标签和需求到测试矩阵。
2. 用统一编排入口包住现有 `scripts/check.py` 和设备 runner，默认 profile 保持 Host-only。
3. 将 C++ 组件逐步迁移到 Unity/CMake 约定；将跨组件流程迁移到 pytest；不改变业务断言。
4. 接入 pytest-embedded 管理真机生命周期，把现有 USB Test Adapter 作为 ESPocket fixture。
5. 建立 Test Image 与 Product Candidate 的 manifest、构建和报告边界。
6. 选择一条完整业务链路试运行，再扩展到全 App、性能、资源和物理验收。

在迁移完成前，旧入口继续有效；新入口不得把尚未接入的层级报告为通过。
