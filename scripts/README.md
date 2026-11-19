# 仓库脚本

无需硬件的统一验证入口是 `python3 scripts/check.py`。默认运行 Markdown、离线 parser 与各 Owner 的 host tests；`--diagrams` 显式增加 Node／Chrome 图检查。编译和测试生成物只放入临时目录，固件构建与真机验收独立执行。

仓库自有操作入口统一放在 `scripts/`，按责任分组；测试用例与支撑实现归对应 Owner 或 `firmware/test/`，生成结果写入各入口指定的产物目录。

| 目录 | 责任 | 主要入口 |
|---|---|---|
| `docs/` | 文档结构、架构图生成与布局验证 | `python3 scripts/docs/check.py` |
| `agents/` | Matt/GitHub 手动流程、Orchestrator 账本、只读概览；Workflow Engine 当前停用 | `python3 scripts/agents/run.py --help` |
| `tracker/` | 迁移完成前保留的本地 Markdown tracker 脚手架 | `python3 scripts/tracker/new-effort.py` |
| `matt_github.py` | Matt/GitHub Issue 只读映射与一致性观察 | `python3 scripts/matt_github.py --help` |
| `licenses/` | 收集已物化第三方依赖的许可原文、来源与哈希 | `python3 scripts/licenses/collect.py --check` |
| `firmware/` | firmware 日志验证与目标板诊断 | `verify_m2_lifecycle.py`、`diagnose_syscore_boot.py`、`run_device_tests.py` |

`scripts/docs/generate-architecture-diagrams.mjs` 默认写入 `docs/design/architecture/assets/`。`scripts/docs/check.py` 使用临时输出重新生成并比较，不直接改写已提交 SVG。

设备诊断脚本可能需要串口设备、`pyserial`、`esptool` 和对应硬件授权；离线 parser self-test 不需要连接设备。

Agent 工作入口、初始化、任务包、原生分派和接管见 [主 Agent 协议](../docs/agents/coordinator.md)。`run.py integration --help` 与 `run.py device --help` 分别列出固定交付／构建和预约／恢复命令。共享执行状态与生成概览位于主 checkout 的未跟踪 `.agent-runtime/`；默认查询与检查不连接设备。

PR 创建后的当前提交 CI 取证、失败诊断与交付边界见 [PR 检查与交付](../docs/agents/pr-checks.md)；只读入口是 `python3 scripts/agents/pr_checks.py --help`。

`firmware/prepare_host_dependencies.py` 是显式的 host 环境准备命令，通过官方 Component Manager 物化锁定 Settings 测试资源；它不属于只读检查入口。

`firmware/run_device_tests.py` 在明确的设备开发者模式、镜像 identity 和输入 profile 下运行 USB 合成输入；协议、CLI、失败清理与证据分类见 [开发协议](../docs/development/interaction-test-protocol.md)。Driver 输出为独立 attempt 的临时报告与原始日志，不提交源码树，不替代物理或视觉验收。

设备测试用例与支撑代码位于 `firmware/test/device/`，本目录只保留 CLI 入口。目录分工与主机发现规则见 [Firmware 测试说明](../firmware/README.md)。旧 `interaction_driver.py` 保留为 CLI 兼容入口。

`firmware/check_resource_log.py --log <captured.log> --require-startup` 离线拒绝内存分配失败、驱动缓冲不足、堆／栈错误和文件系统写满；它与 USB 客户端、boot probe 共用分类器。退出码 0 只证明未发现已知错误，不能代替[资源预算实测](../docs/development/resource-budget-contract.md)。

Launcher 自有图标的源码、生成方式与资源归属见 [Launcher artwork](firmware/icons/README.md)。

`licenses/collect.py --idf-path "$IDF_PATH"` 从本地已解析依赖生成许可证副本、索引和清单；`--check` 仅校验现有副本与依赖输入哈希，不需要安装 SDK。准备方式、来源范围与许可边界见[许可证指南](../LICENSES/README.md)。

安全监视器的固定源码来源见[provenance 说明](agents/PROVENANCE.md)。
