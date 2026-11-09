# HTTP/Store 当前候选证据对账

本记录仅对账 005/06 已有实现与当前固定候选，不运行新的设备操作，不用历史在线成功替代当前候选验收。

## 固定采用与源码边界

PR11 的固定组合 `7b6c7055a963fef5d1fc46f902fac8b6cd3e1009` 采用 HTTP 0.8.2，源码 commit `e9f22576bb4d19ca190a8105134010d514574a6b`，manifest 列明 001 queued terminal、002 owner completion drain、003 dispatched callback tail、004 independent completion tracking。HAL 0.8.4 固定源码 `6a087b6d76e989802b72fdb835928b273af76af8` 含 001 cooperative HTTP cancel；另含本轮接受的 ServiceBase EventState/epoch 修复。不是“候选尚未采用”的 2026-10-03 快照。

独立 HTTP review 报告 SHA-256 `a81ef31b0ead0e2595cdfa37db3ace0093eec40d3497ddb0ebac8ea06c6ef5ac`；正式源码检查 `check-72b022a87efa4bdcaf8b53c5225e8829` 与独立接受记录已保留。当前组合另有 `check-e82aaf4a23f246c08bde8e80f662ad03`：固定 SDK 准备、HTTP 3、GitHub 22、完整统一检查及 diff 均 raw 0；完整检查 778 discovered、775 executed、3 个既有 skip，Host 279/2 skip。组合检查并未借用源码检查替代。

`test_http_request_terminal` 的 retry/cancel/single-terminal 使用确定性 transaction seam，其中 timeout-shaped RequestFailed 不等同真实 TLS 超时；HAL cancel race 调用实际 ESP transaction 方法，open/read 外部调用使用 stub。`test_http_lifecycle` 保留真实 Manager/Scheduler/HTTP Owner 生命周期、active owner 和 callback tail drain 的证据。首项剩余边界是活动 TLS handshake 与当前产品 Refresh 的实际 retry/timeout/cancel 路径，不能以这些 Host 证据勾选整个条件。

## 新构建与候选身份

批次 `batch-50ef9febfe05445c9b4cc592238965c0`，构建 `build-d7b189d6feaf4754adb5e646a5207534`，全新 workspace，固定 IDF 6.0.1，实际单线程 ninja，production profile，reliability_fixture=null。构建 raw 0，cleanup_unknown=false。独立不可变构建记录 SHA-256 `8eab7b7bd8763facc19043379fa12913ab6c183c66976426d8c1cdce2a2f3e0a`，构建日志 SHA-256 `193d62b3587423ce0fffcb4e234d14009f510a7bcc5a4680e56f896e3b9e8fb9`。

候选 manifest SHA-256 `a5d89030bfeed0ff98e34537d7188756d8ba43b0b5df8428a7f31ef3c014385b`，输入 fingerprint `1625c36073186382d9784aac2ceea09d76d709caf35dff7554baf0a38cf28868`；父级使用现有 verifier 核验全部 167 个产物。`espocket.bin` 14,250,544 bytes，SHA-256 `d7e241b396e8a51fac50594be8c42f1e0bc24719856fbb59f903ef9445342cd0`。固定源码经核验包含修复 f3bb65 的真实祖先；未使用旧 150d9b5fa。

原始构建结果在本机 `/private/tmp/espocket-http-production-build-result-20261102.json`，父级核验 `/private/tmp/espocket-http-production-parent-verification-20261102.json`。以上足以勾选原票独立 clean build/identity 项；deployed=false、physical_validation=false，尚无当前候选 hello、自动功能、视觉/物理及最终恢复通过。

## 交付与后继

[PR11](https://github.com/JiyuShao/ESPocket-Private/pull/11) open、non-draft，当前 head 为上述 7b6，base develop 为 `858a476221c37f36b9c359d4456ab6e9b79b0d40`，已完成真实 ready 转换及回读，等待用户合并。云 CI 是 user_disabled、ci_passed=false，不恢复收费检查。

真机后继仍需复用同一 recovery lease，先解决历史执行 UNKNOWN、设置恢复与 pet_v1 待决定事项，不能释放未知占用或盲刷。设备可用后对固定候选完成 non-download Refresh 的 retry/cancel/TLS 边界，分别保存 offline/cached/online、串口、无 panic/watchdog/assert/重启及合法恢复证据；当前不重复已知不安全复现。动态安装和远程 App exposure 的原限制保持。
