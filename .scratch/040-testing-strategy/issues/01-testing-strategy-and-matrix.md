# 01 — 发布测试策略与需求矩阵

**Status:** resolved
**Blocked by:** None.

## Acceptance Criteria

- [x] 每个核心能力都有 Owner、测试层级、命令、门槛、证据类型和限制。
- [x] 矩阵区分当前入口与目标入口，不把 pytest-embedded、Unity 或 QEMU 写成已接入能力。
- [x] L0–L4 风险规则可由路径和人工提升解释。
- [x] 现有 `scripts/check.py`、`run_device_tests.py`、CI 和 Test Adapter 都有映射。
- [x] 运行文档检查并链接到 `docs/development/testing-strategy.md` 与 ADR-0025。

本票把 [`docs/development/testing-strategy.md`](../../../docs/development/testing-strategy.md) 与 [ADR-0025](../../../docs/adr/0025-layered-testing-and-evidence.md) 落成 requirement → test → evidence 矩阵。“当前入口”表示本 checkout 可调用的入口；“目标入口”是迁移目标，不表示已接入。Host 或 synthetic-input 结果永远不能满足物理验收。

状态语义：`PASS` 仅表示所列命令实际执行；`NOT_RUN`、`BLOCKED`、`NOT_APPLICABLE`、`STALE` 分别表示未执行、缺外部输入、不适用、输入 fingerprint 失配。每次 attempt 建立新不可变目录，重试不能覆盖失败。

## Requirement → test → evidence 矩阵

| Requirement / capability | Owner / risk | 当前入口与层级 | 目标入口 | 命令 / 门槛 | 证据与限制 |
| --- | --- | --- | --- | --- | --- |
| 文档、链接、ADR、仓库契约 | Docs / L0 | `scripts/docs/check.py --markdown`（`scripts/check.py` 聚合）静态 | Host profile | 非零退出失败 | 输出/fingerprint；不证明运行时 |
| 生命周期 parser、离线诊断 | System / L1 | `scripts/firmware/verify_m2_lifecycle.py --self-test` | Host profile | self-test 返回 0 | Host；无目标调度/硬件 |
| Agent 准入、工作流、证据保护 | Orchestrator / L2 | `python3 -m unittest discover -s scripts/agents/tests -p 'test_*.py'` | pytest 编排（未接入） | 真实 `scripts/check.py` 必须执行 | unittest；不证明设备 |
| Owner 状态、生命周期、清理、错误语义 | System/Shell/App / L1–L2 | components/native_apps/runtime_apps/host 的 unittest；`scripts/check.py` 发现 | Unity/CMake、pytest（目标） | `python3 -B -m unittest discover -s <owner>/test -p 'test_*.py'` | Host 断言；不含真实 HAL |
| Shell 导航 Watch Face/Launcher/Card/Quick Settings/Back/Home | Circular Shell / L2；显示输入 L3 | `firmware/components/shell_circular/test/test_host_*.py`、navigation host tests | pytest flow；device navigation/surfaces | Host 聚合 0；device 需 lease/profile/image | Host/合成不证明触摸/GPIO/视觉 |
| Native/Runtime App Root/Detail/Running Instance/恢复 | System+App / L2 | Host tests；`run_device_tests.py --suite apps` | pytest + pytest-embedded（目标） | hello、device-id、expected-image、profile、release/final snapshot | 无实体屏幕结论 |
| 协议 framing/序号/超时/错误/release | Test Adapter / L2 | Adapter host protocol/test_protocol 与 host runner tests | pytest protocol fixture | 覆盖 busy/error/stale seq/cleanup | 受控 transport；不能设备 PASS |
| USB Test Adapter 准入与 snapshot | Test Adapter / L2–L3 | `run_device_tests.py`、device support/e2e | pytest-embedded 烧录/复位/串口（目标） | 受管 wrapper + inventory ID/lease/hello/profile | `synthetic-input`；不证明物理 |
| Reclaim、stop、timeout、恢复 | System / L2；板级 L3 | host reclaim/core tests；device reclaim suites | pytest flow + fixture | Host 通过；device release/final snapshot | 不证明断电恢复 |
| 内存/存储预算、staging、cache | System / L2；目标内存 L3 | host resource/image/cache tests；device resources | pytest resource report + candidate manifest | Host + candidate；device 固定 data/profile | 编译/显示/Home 不足以通过 |
| Display rendering、截图、frame identity | Shell/Display / L3 | Host screenshot/cache；`capture_device_screen.py` | pytest-embedded screenshot（目标） | port/expected-image；chunk/offset/length/SHA-256 后 release | rendered-frame 不证明面板/亮度/物理输入 |
| Touch/PWR 输入语义 | Adapter+Shell / L3 | host touch tests；device `stimulus.touch`/`powerShort` | pytest-embedded（目标） | 单调 seq、预期状态、`inputBusy=false`；物理另测 GPIO/touch | synthetic 仅软件 |
| Audio 播放/静音/teardown | Audio Service / L3 | host audio/i2s；device audio-playback | pytest + fixture | Host + candidate/device；物理声学仪器/人工 | 日志不等于声学通过 |
| IMU 方向、I²C 恢复 | IMU/Board HAL / L3 | `firmware/components/espocket_imu/test/` fakes | pytest-embedded + 物理流程 | fake 通过；真实需板卡测量 | physical `NOT_RUN/BLOCKED` |
| Wi‑Fi/HTTP/store online/offline | Network/Store / L2；RF L3 | host wifi/http/store；device store-online | pytest controlled network（目标） | offline 受控；online 需网络/数据条件 | 排除 RF/云可用性 |
| Assistant/Session/Capability/取消结果 | System Assistant / L1–L2 | system assistant/brightness/activation tests | Unity/CMake + pytest（目标） | owner unittest；不得直调 AgentManager/Service | 不证明 voice/provider SLA |
| 固件配置、分区、Build Candidate | Build/Release / L2–L4 | workflow firmware-build：IDF 6.0.1、idf.py、build_patched_firmware.py | candidate manifest/artifact（04/06） | set-target/reconfigure/gen-bmgr-config/patched build | artifact/hash 不等于 flash/boot |
| Product Candidate 与 Test Image 身份 | Build/Release / L4 | build script + `--expected-image`/hello | 显式生产/诊断 manifest（目标） | candidate 绑定 checkout/config/resources/deps | Test Image 仅诊断 |
| QEMU startup/protocol smoke | System / L2 可选 | `NOT_APPLICABLE`：当前无 runner | 可选 QEMU（不替代硬件） | runner 前不得声称有命令 | 当前无证据 |
| 物理显示/触摸/GPIO/音频/IMU/I²C/Wi‑Fi/功耗/帧率 | Device+Release / L3–L4 | `BLOCKED`：无设备预约/候选；device suite 是 synthetic | pytest-embedded + 人工/仪器 | 固定 candidate、inventory、profile/data、serial、测量 | 只能物理证据 PASS，否则 NOT_RUN/BLOCKED |

## L0–L4 风险选择

路径规则先选最低门禁，作者/评审只能提升，不能降低：

| 风险 | 典型变更 | 最低门禁 |
| --- | --- | --- |
| L0 | Markdown、records、test-only、无运行时影响工具 | 静态 + 相关 Host |
| L1 | 单一模型、parser、业务规则、一个 Owner | 组件 + 相关 Host 链路 |
| L2 | 生命周期、导航、协议、资源、存储、Assistant、跨 Owner | Host 链路 + 协议模拟 + Build Candidate |
| L3 | 显示、触摸、PWR/GPIO、音频、IMU、I²C、Wi‑Fi、调度、性能 | L2 + 真机合成 + 发布前对应物理验收 |
| L4 | 分区、启动、板级配置、发布输入、依赖或上游补丁 | L3 + 完整 Product Candidate 发布验收 |

Attempt manifest 保存自动规则、人工提升和每个 `NOT_RUN/BLOCKED` 原因。当前 `scripts/check.py` 没有 L0–L4 自动分类器；后续编排票实现自动选择。

## 当前入口与目标差异

- **当前、源码可核验：** `scripts/check.py`、`scripts/docs/check.py`、unittest discovery、`.github/workflows/{host-check,firmware-build}.yml`、`scripts/firmware/run_device_tests.py`、`firmware/test/device/e2e/`、USB Test Adapter、受管 device wrapper。
- **目标、未接入统一入口：** Unity/CMake C++ runner、pytest 跨 Owner、pytest-embedded ESP32 fixture、显式 `host/build/device/release` orchestrator、Product Candidate/Test Image manifest、可选 QEMU。
- **默认边界：** `scripts/check.py` Host-only，不连接设备、不刷写、不清除 NVS、不调用真实云端。设备 CLI 要求显式 `--port --device-id --expected-image --profile`，不自动刷写、复位或开启模式。

## 复验与链接

本矩阵基于执行侧源码核对，并链接 [testing strategy](../../../docs/development/testing-strategy.md)、[ADR-0025](../../../docs/adr/0025-layered-testing-and-evidence.md)、[interaction protocol](../../../docs/development/interaction-test-protocol.md)、[Firmware README](../../../firmware/README.md) 和 [012/03 Host Driver](../../012-test-automation-contract/issues/03-host-driver-evidence.md)。离线命令结果与限制见 [`records/2026-10-22-testing-matrix-offline.md`](../records/2026-10-22-testing-matrix-offline.md)。

## Resolution

2026-10-22：从 `f9546491e2f932138e43126d3109a3c2f527b07f` checkout 完成矩阵；真实入口、CI、runner、风险与目标差异均有映射。未声称 pytest-embedded、Unity、QEMU 已接入，未执行设备或物理验收。
