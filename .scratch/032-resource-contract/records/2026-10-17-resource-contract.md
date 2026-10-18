# 2026-10-17 — 系统内存与存储约束

用户在 WiFi 热点列表为空的诊断后指出，应固化跨模块内存／存储约束，而非只约束 WiFi。本轮记录历史证据与验收工具缺口，不宣称已修复设备资源不足。

## 历史证据

- [语音／Firmware 说明](../../../firmware/README.md)记录 AFE 加入后只能分配 7/10 个 RX buffer；当时通过音频栈与网络缓冲配置释放内部 RAM。
- [2026-10-06 存储与圆屏记录](../../005-m5-application-ecosystem/records/2026-10-06-storage-round-runtime.md)记录 32 行显示缓冲导致 8/10 个 RX buffer、ESP_ERR_NO_MEM；降低实际显示缓冲恢复网络。同一记录也保存旧文件系统 free 319,488 bytes、缓存重复与保留迁移结果。
- [2026-10-06 Runtime 记录](../../005-m5-application-ecosystem/records/2026-10-06-runtime-store-gestures.md)记录原 Weather 的 QuickJS 分配失败；板级指令搬运占约 5 MiB PSRAM，单变量关闭后恢复真实原包启动。
- 本次已保存启动日志位于本地 ignored 的 `build/imu-horizontal-20261017/boot.log`，SHA256 `b832e250e87c189a065342cfc628b645c94be3ce85cd5299f74da68aaf8526fb`。对应 [028 横向候选](../../028-badge-native-app-migration/records/2026-10-17-horizontal-and-imu-recovery.md)的部署 identity 为 `5b8076f76`；不把此历史候选身份冒称本轮已重新读取到的当前设备身份。

该真实日志第 293 行为 `malloc buffer fail`，第 296 行为 `Expected to init 10 rx buffer, actual is 8`，第 304 行为 `ESP_ERR_NO_MEM`；同一日志稍后仍有 `ESPocket started`。这说明旧的启动完成标记检查不足以判断资源健康，不说明本次是哪项新增分配造成缺口。

## 本轮变更

[资源契约](../../../docs/development/resource-budget-contract.md)固定资源分类、总体与局部 Owner、现有预算事实源、变更复验与三层证据。缺少实测值时保持未验证，不新增无依据的全机安全阈值。

测试支持内的共用分类器拒绝已知分配失败、驱动缓冲不足、堆损坏、栈溢出、LittleFS／NVS 容量错误。USB 请求等待／quiet window、boot probe 和离线 CLI 共用判定；提前容量拒绝与协议正文排除。CLI 只输出摘要、类别和行号，`resource_budget_validated=false`。

## 验证

修改前，新增回归在真实 DeviceTestRunner 上出现七个失败断言：六种资源错误后整次 attempt 仍 PASS，quiet window 中 ENOSPC 也未抛错。修复后同组 25 tests 全通过；独立 classifier／CLI／实际 boot monitor 的 6 tests 通过。

执行 `python3 -B scripts/firmware/check_resource_log.py --log build/imu-horizontal-20261017/boot.log --require-startup` 返回退出码 1、`status=FAIL`，匹配上述三条错误。即使存在启动完成标记也不能覆盖失败。

`python3 -B scripts/check.py` 完整通过：全部 Owner suites 和末组 199 个跨模块 tests 通过（2 skipped）；Markdown 409 文件通过。该统一入口已执行本轮新增的回归。最终状态更新后的 Markdown 和差异空白检查同样通过。

本轮仅修改主机 Python 工具、测试与文档，不构建或刷写固件，不进行数值预算真机验收。当前设备的内部 RAM 缺口来源、全机安全余量及未采集的 capability／峰值／容量数据继续未验证；契约与日志门槛通过不能关闭这些条件。
