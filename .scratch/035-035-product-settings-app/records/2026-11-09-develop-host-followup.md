# 035/04 develop Host follow-up

日期：2026-11-09

## 固定输入

- 执行快照：`origin/develop` 当前本地镜像 `b83a32dfc61829ddc35505f090dac7d0e2d0f9ac`。
- 执行目录：`/private/tmp/espocket-035-04-host-20261109`，branch `feature/035-04-host-20261109`；该目录是只读验证 clone，未写回主工作区。
- 尝试登记正式 claim 时，项目准入拒绝该临时 clone（`Task worktree belongs to another repository`），因此本记录不伪造 claim、delivery 或 worker 绑定。

## 实际结果

- `python3 -B -m unittest firmware.test.host.test_settings_native_version_build firmware.test.host.test_settings_startup_preparing`：6 tests，1 skip，exit 0。
- `python3 -B -m unittest firmware.test.host.test_ble_connected_return firmware.test.host.test_ble_complete_product_chain`：2 tests，1 skip，exit 0。BLE connected-return fixture 的 stop/clear-buttons 顺序和同步 notify callback 路径均实际运行；这只是 Host fixture 证据，不是设备互操作验收。
- `python3 -B -m unittest firmware.test.host.test_real_settings_developer_enforcement`：无法执行完整链，因当前 develop 快照没有准备好的 host-crypto 输入，`firmware/build/host-crypto/prepared.json` 缺失；原始错误明确要求先运行 `prepare_host_dependencies.py`。
- 全量 Host discover 在未准备依赖的 clone 上为 305 tests、145 errors、2 failures、6 skips；错误主要是锁定 managed component 缺失或 inventory/hash mismatch，不能作为产品代码回归结论。
- `/Users/jiyu/.espressif/tools/python/v6.0.1/venv/bin/python scripts/firmware/prepare_host_dependencies.py` 已实际尝试，锁定输入检查开始通过，但在 `components-file.espressif.com` DNS 失败，未改变任何源文件或主工作区。

随后仅在该临时快照中补入主机已有的 `firmware/managed_components` 只读副本，再次运行 Settings/相关 Product 定向组：12 tests，2 skips，7 通过，3 个错误均是缺少 `firmware/build/host-crypto/prepared.json` 或其连带的实际 Product interruption 依赖；没有发现新的 Settings Native 断言失败。该副本不回写主工作区，也不构成正式依赖准备或完整 gate。

追加 Settings 覆盖：`test_product_theme test_gui_parser_allocation test_settings_native_version_build test_settings_startup_preparing test_real_settings_developer_enforcement` 共 21 tests，2 skips，20 通过，唯一错误仍是缺少 `firmware/build/host-crypto/prepared.json`。资源、主题、GUI parser、Native version 与 startup 测试均通过；实际 developer-enforcement 链仍待 host-crypto 输入。

## 边界与后继

本轮结果只证明当前 develop 快照上的 Settings Native version/startup 与 BLE Host fixture 定向路径；不证明完整文档门禁、production build、candidate、真实蓝牙电脑互操作、设备刷写或物理验收。依赖恢复后，需在项目认可的 linked worktree 重新登记 claim，再运行完整当前 Host/check gate；设备 gen12 recovery/UNKNOWN operation 继续保留，不能借这些 Host 结果打开串口或刷写。
