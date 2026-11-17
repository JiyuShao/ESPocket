# 035/04 当前 develop Host 恢复

日期：2026-11-10。范围仅为[原票04](../issues/04-settings-native-app-and-bluetooth-pairing.md)已授权的 develop-based Host 文档收敛；验收清单与设备条件保持原票权威。

固定上下文与窄闭包来源见[当前 Host 输入](2026-11-10-current-host-fixed-inputs.md)。

## 固定执行输入

- assigned cwd：`/Users/jiyu/.codex/worktrees/035-04-settings-host-mainline-20261110/ESPocket`。
- baseline：`7d4277e087bcaafa1ede94fceb3130858b89eb2d`；branch：`feature/03504-current-host-recovery-20261110`；开始时 clean。
- claim：`claim-25f742d8e5b2495c9b62aad9ef802451`，generation 1；原 Owner `codex-01a153ef`／coordinator generation 2；共享状态仍在 PRIMARY 的 `.agent-runtime/state.sqlite3`。
- 真实 native thread `01a1c60e-b0ba-7c11-b4cc-03bd1f3d9636`／turn `01a1c60e-b0ef-7b01-b80c-7c2499a9c612`，父于 15:27:15Z 新快照确认 bind 后开始准备。
- 包中17个 assigned 文件摘要和 inputs manifest 摘要全部实际匹配。从 assigned 读取协议、原票、GLOSSARY、ADR-0025及指定 context。manifest SHA256：`065cf358ff1c2b510ff7105d30591fa9de3b62552fec3c520d617b74c1168a01`。
- `git diff b83a32dfc61829ddc35505f090dac7d0e2d0f9ac -- firmware` 为空，继承当前358产品输入。main/System 均查询 `settings`，原 Native guard 保持旧目录不存在与 managed Settings 不入产品 patch 集；稳定 App ID 为 `brookesia.general.settings`。未重演旧迁移或修改 guard。
- 父确认原当前组合 `check-a374364170344417b2243d275dc490af` 完整终态通过后解除容量阶段条件；本执行未重跑全量，也未以父结果替代本次定向结果。

## 依赖准备与原失败

所有命令在上述 cwd；`CC=/usr/bin/clang`、`CXX=/usr/bin/clang++`、`NO_DEVICE_GO=true`、`PYTHONPATH=scripts/agents`，`TMPDIR=$PWD/.agent-runtime/03504-current-host-recovery/tmp`，定向运行另设 `CMAKE_BUILD_PARALLEL_LEVEL=1`。未设置三个 opt-in 环境变量。

原命令：`/Users/jiyu/.espressif/tools/python/v6.0.1/venv/bin/python scripts/firmware/prepare_host_dependencies.py`。

1. 首次 raw exit 1：`Locked source inventory/hash mismatch: espressif/brookesia_agent_manager`。原目录为文档投影，不是已准备 SDK；日志保留，不归因为产品失败。
2. 按授权从 `/Users/jiyu/.codex/worktrees/040-native-retention-reviewed-fix/ESPocket/firmware/managed_components` 只读复制到本 checkout；复制前65文件（含首次 helper 产物），source/after 均26,104文件，逐文件 SHA256 inventory 完全相同。没有修改静态 lock，也不把静态 lock 清单等同于完整 SDK 清单。
3. 重跑同一原 helper，raw exit 0：实际 registry component 校验、host-crypto 与 real-owner lifecycle 输入均 ready。host-crypto 是本 checkout 原 helper 新准备，不复用其他任务的 prepared marker。

本地原始证据根为 `.agent-runtime/03504-current-host-recovery/`（忽略产物，保留供父复验），关键 SHA256：

| 证据 | SHA256 |
|---|---|
| `prepare-original.log`（raw1） | `238ec76d0066446db8dd70e2139067369b3e7bb19efe84cdfe8753769ec13127` |
| `prepare-complete.log`（raw0） | `5cd41e6d790b8fe233e8d2762971bd088db8c91f3846ee71b42e05b9329cb3eb` |
| `managed-before.json` | `20bac474559abef8f5ca6cc35692643b0a071085b48a4f6416167f18bcf03333` |
| `managed-source.json`／`managed-after.json` | `0c544d86f88a603ade1444474af6cc0bbdd726696d786240f9cd311703030ba3` |
| `seven-modules.log` | `4276c944219f6a2c8293401d9efb1fafb30689e94b8801ac37c381d94f83f336` |

`input-hashes.json` 保存实际 dependency lock、crypto lock、两个原 helper 和 real-owner inputs lock 摘要。各命令 `.exit` 保留原始退出码。完整日志／报告／输入与冻结产物清单及 SHA256 见本地 `evidence-manifest.json`。

## 实际检查

```sh
python3 -B -m unittest firmware.test.host.test_product_theme firmware.test.host.test_gui_parser_allocation firmware.test.host.test_settings_native_version_build firmware.test.host.test_settings_startup_preparing firmware.test.host.test_real_settings_developer_enforcement firmware.test.host.test_ble_connected_return firmware.test.host.test_ble_complete_product_chain
python3 scripts/docs/check.py --markdown
```

七模块：23 tests，20通过，3既有 skips，0 errors／failures，229.909s，raw exit 0。三个 skip 分别为 GUI parser 的 `ESPOCKET_SETTINGS_PARSER_INPUTS`、Settings preparing 的 `ESPOCKET_SETTINGS_PREPARING_DESCRIPTOR` 和单独完整 Product budget 的 `ESPOCKET_BLE_COMPLETE_PRODUCT_RUN`；没有新增 skip 或修改测试。

真实 Settings save/poll/Core enforcement 已实际编译并执行，其独立 attempt 为 `tmp/espocket-settings-live-enforcement-llguh5xb`；原报告与逐命令日志保留。BLE connected-return 实际执行 old-transport control 及 synchronous notify callback，两者 raw0，包含 `CLEAR_BUTTONS_EXIT`／`STOP_COMPLETE`，不是物理 peer 证据。版本测试执行完整生产版本函数并核对当前 manifest 0.8.3。

Markdown：`documentation check passed: 651 Markdown files`，raw exit 0；`markdown.log` SHA256 `585fc1965ad693caa2bf2cdb301a0575e0d98dc54b166fd2c2e6c057ec2c67a0`。

Enforcement 原报告 SHA256 `989f2e0d0117abb369564e0fb8329e9c03856b207f9067553e66060bc8f88391`；200个编译单元，14条子命令全为raw0、无超时、reaped=true，包含8个 preload／running-paused／stop-fault 场景。生成的 Host binary SHA256 `71558b6bb480398a9f98474ec02b0dd319def72527b2ad4a6cf1a875e179ea4a`。

## 限制与清理

本次仅提交此活动记录，未修改源码、测试、Spec、ticket、共享规则或共享DB，未增加历史文档闭包。没有发现新的产品断言失败；没有运行全量第二轮、production build、candidate、CI、串口、设备、持久蓝牙状态或电脑互操作。本票验收条件不升级；descriptor/完整 Product 跳过的路径仍未验，独立 review 和正式 check 由父继续。

资源预约为1536MiB磁盘／1024MiB内存／1 CPU；起始约2.3GiB可用，SDK约860MiB、hostcrypto约70MiB，测试按原768MiB空间门槛运行。原始失败、SDK与 attempt 均保留；未删除未知输入。命令结束后 `/bin/ps` 审计没有本任务仍运行的 helper、unittest、clang、cmake 或 native_proof；14条 enforcement 子命令均 reaped=true，受管命令 session 已终态。`cleanup.json` 保存审计及剩余空间，不自行 release claim。
