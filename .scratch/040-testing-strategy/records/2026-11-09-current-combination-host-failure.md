# 当前组合完整 Host 门禁失败与环境恢复

实际组合 `c84b59a46df18aaeaf029f4e2737b587deeac633` 的不可变完整检查 `check-3b3430f47c354befbc1d6d27e47ad7f2` 已自然结束，scripts/check.py 原始退出码 1，cleanup_unknown=false。最后 firmware/test/host 执行 370 项：1 failure、1 error、6 skipped；不表示完整门禁通过。其余分组通过不能抵销失败，skip 仍需按各项适用性判定。

失败的两个实际 Product assembly 用例均未获得 Ninja：实际 host_environment 会剔除 /.espressif/tools/ 路径，因而此前加入 PATH 的 Ninja 被过滤；CMake 缺 CMAKE_MAKE_PROGRAM，后续 build.ninja 不存在。源码未改、测试未删、门禁未降。

原命令日志 SHA256：`3a27c1356d2c68fc730c4f3fb7a7ada7907860059e7c1a4a3d94f9530eb76873`；不可变 record SHA256：`b6cd61eced5bb78c4b7dab4913bf44ed5749035ff4d7c92cf1ec57c7b7716094`。本机原始结果 `/private/tmp/espocket-develop-current-combined-check-20261109.json`，原日志在对应 .agent-runtime/artifacts/check 目录。

已把同一 Ninja 二进制复制到中性临时目录，SHA256 `a46eca0aae6e8b7792dde0580b766f948fba5fb58fca8127078f7374573af6d5`；实际 host_environment 现在可发现该路径且版本命令返回 1.12.1/退出 0。证据 `/private/tmp/espocket-host-ninja-recovery-20261109/report.json`，环境 `/private/tmp/espocket-host-ninja-recovery-20261109/environment.json`。这只证明工具发现恢复，不代表 CMake、两个失败用例或完整门禁通过。

后继：040/08 固定源码及独立审查完成、SOURCE 复验接受并串行集成后，在实际组合上使用修正环境创建新的完整门禁 attempt；保留本失败，不借用来源检查。不冻结发布候选、不声称 production/设备通过。设备 UNKNOWN 保留原预约，云 CI 保持 user_disabled / ci_passed=false。
