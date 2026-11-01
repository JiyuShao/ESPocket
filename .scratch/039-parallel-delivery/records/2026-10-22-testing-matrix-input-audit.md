# 040/01 矩阵输入核对：执行侧故障期间的离线准备

关联：[空转修复指令](2026-10-22-idle-loop-repair.md) `team-idle-loop-repair-20261022-01`、[040/01](../../040-testing-strategy/issues/01-testing-strategy-and-matrix.md)。本记录由 Tech Lead 在执行侧两次服务端过载断流期间完成源码核对，供实际开发与复验使用，不代替原票验收、固定交付或 Orchestrator 的执行状态。

## 当前可核对输入

核对对象为主 checkout 当前工作文件，非干净提交；未运行完整 Host、固件、设备或远端 CI，不报告它们通过。主目录已有修改，最终矩阵应绑定执行者实际固定基线并重新核对差异。

| 能力与 Owner | 当前真实入口与来源 | 层级、门槛和证据 | 限制／下一步 |
| --- | --- | --- | --- |
| 文档与架构契约；文档维护者 | [docs/check.py](../../../scripts/docs/check.py)、[check.py](../../../scripts/check.py) 的 `--diagrams` 可选项 | 静态检查；非零退出失败；命令、退出码与诊断 | 静态通过不证明行为；图检查需 Node/Chrome |
| 系统与 Shell 生命周期；各生产 Owner | `python3 -B -m unittest discover -s firmware/components/espocket_system/test -p 'test_*.py'`；Shell 同目录约定 | 组件／Host；用例断言及返回码；由 check.py 显式发现 component test | 具体测试有源文约束、编译 harness 等不同证据，矩阵须逐类区分，不能统称完整业务链路 |
| Native／Runtime App；各 App Owner | check.py 发现 `firmware/native_apps/*/test`、`firmware/runtime_apps/*/test` | 组件／Host；原断言与测试日志 | 不能推断所有 App、硬件或端到端路径均已覆盖 |
| USB driver／Test Adapter；设备测试与生产 Owner | [test_device_test_runner.py](../../../firmware/test/host/test_device_test_runner.py)，受控 transport/clock 驱动真实 runner | 协议模拟；超时、不推进序号、资源错误、清理与请求匹配断言 | 无串口，不证明设备执行；须保留 synthetic/physical 区别 |
| 真机软件入口；Device Operator 与产品 Owner | [run_device_tests.py](../../../scripts/firmware/run_device_tests.py) 要求 `--port --device-id --expected-image`，使用受管预约 | 真机合成输入；新建 UTC+UUID attempt，serial.log/report.json，PASS 决定返回码 | 不自动刷写、复位或开启模式；`inputType=synthetic-input`，不能证明物理触摸、显示观感、声学 |
| 发布输入／构建；Integrator | [build_patched_firmware.py](../../../scripts/firmware/build_patched_firmware.py)，[firmware-build.yml](../../../.github/workflows/firmware-build.yml) 用 IDF 6.0.1 | 构建候选；锁定输入、实际产物、日志、上传 artifact | 工作区 workflow 与既有 PR 的固定版本可能不同；不得拿源码描述宣称远端 CI 已通过 |
| Host CI；开发／复验者 | [host-check.yml](../../../.github/workflows/host-check.yml)：Python 3.12、Node 22、锁定依赖准备、check.py --diagrams | 静态＋聚合 Host；CI 运行及对应 head | 当前工作文件声明 CXX=g++；工具链是否足以执行各 C++23 harness 必须用实际环境证据判定 |
| 物理硬件；物理验收责任人 | 原票、设备预约与固定 Product Candidate，沿 [测试策略](../../../docs/development/testing-strategy.md) | 物理验收；真实触摸/PWR、视觉、声学、连接、功耗与性能证据 | 无本次设备测量，保持 NOT_RUN/BLOCKED；不能用 Host／USB 合成结果替代 |
| Agent 调度；Orchestrator | [run.py](../../../scripts/agents/run.py)、scripts/agents/tests 与原生子 Agent | CLI 单测证明准入／状态；真实派工与固定交付证明实际执行 | init/authorize-effort 的 Effort 允许集合不等同票级用户目标；ready 也不等同原生派工。需交接、实际领取、交付和后继动作证据 |

## 当前与目标的差异

当前 check.py 聚合 `unittest discover`，并调用 lifecycle parser self-test；它没有 `host/build/device/release` 的统一 profile 参数。当前设备 runner 使用 pyserial 和既有 Test Adapter，并非 pytest-embedded fixture。不能把测试策略中描述的 Unity/CMake、pytest、pytest-embedded 或可选 QEMU 目标写成统一入口已接通；是否存在局部使用需执行者另行逐文件核对。

风险规则来源于 [ADR-0025](../../../docs/adr/0025-layered-testing-and-evidence.md) 与现行策略：L0 文档／无运行时影响；L1 单一模型／规则；L2 生命周期／协议／跨 Owner；L3 显示、触摸、音频、连接、调度或性能；L4 分区、启动、板级配置、发布输入或补丁。当前核对未发现 check.py 内实现路径到 L0–L4 的分类；矩阵需将人工判定规则与未来自动分类器分开，不把目标功能报告为当前能力。

## 故障与恢复依据

原生 wait_threads 观察到 Orchestrator 回合 `01a16231-50f6-7123-8230-e0f8169d6db8`、恢复回合 `01a16238-f198-7e42-a356-e8dcf2fa8da4` 均以 `stream disconnected before completion: Our servers are currently overloaded` 失败。尚无对应实际领取／交付回执；失败不能当作用户要求暂停，也不能抹去已送达的同号修复指令。

执行侧恢复时先核对原记录与实际活动，再复用这些输入交付矩阵；历史失败保留。Tech Lead 没有写执行账本或活动票，也没有创建第二个协调者。

后续恢复回合 `01a1623d-30e5-78b0-bdd5-be435fa53cfd` 再次以相同服务端过载错误失败。期间另一原生 heartbeat 回合曾报告 040/01 worker 正在执行；Tech Lead 的随后只读核对仅确认 worktree `/Users/jiyu/.codex/worktrees/040-01-testing-matrix/ESPocket` 存在且为 detached `f9546491e2f932138e43126d3109a3c2f527b07f`，当时 coordinator 的 Effort 集合仍为 019/035/039，未见未释放 claim／operation。这个快照不足以否认原生 worker 存在，但不足以确认其已按现有领取契约开工；差异已沿同号交接要求核对，不能重复派发或虚报正式交付。

本记录及空转修复记录完成后，`python3 scripts/docs/check.py --markdown` 通过 555 个 Markdown 文件。该检查只证明文档约束；不代表正式矩阵已由独立执行者交付和复验。
