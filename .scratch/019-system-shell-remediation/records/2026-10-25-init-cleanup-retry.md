# 2026-10-25 — 019/01 初始化失败清理离线复核

## 输入与范围

原票：[019/01](../issues/01-close-initialization-cleanup-gaps.md)。基线为
`f9546491e2f932138e43126d3109a3c2f527b07f`，分支
`feature/019-system-shell-cleanup-retry`，隔离 worktree 为
`/private/tmp/espocket-019-init-retry`，开始时 Git 工作区干净。
本次仅交付证据记录，无 firmware 源码、补丁或 tracker 状态变更。

领取为 `claim-9b68809ea45c47f8af5f40922adc8863`；主控 generation 2，
领取自身 generation 1，执行 Owner 为 `espocket-worker-019-init-cleanup-retry`。
共享状态为主 checkout 下 `.agent-runtime/state.sqlite3`，开始及阶段变化已发送
heartbeat。只通过协调入口更新共享领取状态，未修改主 checkout 源码。

## 实际命令与结果

所有测试命令均在上述隔离 worktree 中执行，使用本机 `python3` 和默认
`clang++ -std=c++23`，未连接网络或设备。

领取包前三条原命令分别为：

```sh
python3 firmware/components/espocket_system/test/test_display_initialization_cleanup.py
python3 firmware/components/shell_circular/test/test_start_failure_cleanup.py
python3 firmware/components/espocket_system/test/test_startup_diagnostic.py
```

三条均返回 0、无输出，但脚本没有 `unittest.main()`，不算测试通过证据。
随后通过 unittest 显式发现并执行原有用例：

```sh
python3 -B -m unittest -v firmware.components.espocket_system.test.test_display_initialization_cleanup firmware.components.shell_circular.test.test_start_failure_cleanup firmware.components.espocket_system.test.test_startup_diagnostic
```

结果：`Ran 3 tests in 2.984s`，`OK`。实际产品方法在受控替身上验证：

- Display 八个失败点中，已获得 binding/source 被释放；角色选择失败后 source 停止一次。
- Native Shell 的启动失败返回及 launcher 异常分支释放 binding、连接、timer 和关联状态。
- 诊断页仅在成功呈现时保留 Display；获取失败、GUI 锁失败、screen/label 分配失败分支保持失败标志，锁成功后解锁，必要时停止 Display。

领取包 Core 命令：

```sh
python3 -B -m unittest firmware.test.host.test_core_initialization_cleanup
```

返回 1：`Ran 1 test`，`FAILED (errors=1)`，在 `prepare_patched_component.prepare`
抛出 `ValueError: Locked source inventory/hash mismatch`，尚未编译或运行 Core harness。
额外存在性检查确认 `firmware/managed_components` 与其中 Core 目录均不存在。
这是锁定依赖未物化的环境准备阻塞，不能报告为 Core 行为回归或通过。
按领取要求，未下载、复制其他 checkout 依赖、改锁或绕过 hash 检查。

## 限制与清理

三项通过只支持受控 host seam 的失败资源关系；Shell 替身中的 GUI 锁恒成功、
timer stop 恒成功，未覆盖真实 callback 并发、GUI 调度/锁失败和全部资源清理。
Core partial-init、GUI cleanup result 及 callback 停止矩阵在本次环境中仍无新执行证据。
错误日志持久性、真实显示、关键失败后的显式设备重启仍需独立物理验收。
未运行完整统一 firmware 检查或完整构建，未据此勾选原票开放条件。

测试 subprocess 已结束；已执行用例的临时 C++ 源码和 binary 由
`TemporaryDirectory` 清理。Core 在创建其临时目录的 context 内失败并退出。
未创建构建、Runtime dist 或设备产物，未操作设备、远端或原始 managed source。
隔离 worktree 与证据 commit 保留供主控复验；领取由主控核对停止后释放。

文档验证命令 `python3 scripts/docs/check.py --markdown` 已执行：首次失败包含
新记录未被链接，已从本 Effort 的既有离线记录补上入口；此外既有文档指向
缺失的 `firmware/managed_components` 和 `firmware/components/gen_bmgr_codes`。
修复入口后重跑，仍因上述生成依赖缺失而失败；未创建占位文件掩盖准备阻塞。
