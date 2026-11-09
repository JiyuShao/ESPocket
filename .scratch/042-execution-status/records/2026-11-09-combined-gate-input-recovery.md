# 042 当前组合完整检查输入恢复

2026-11-09 延续[安全入口实际加载](2026-11-08-safe-entry-integration.md)，保持唯一 owner codex-01a153ef／generation 2，实际集成 commit `f0fcfc26a4c94b49f647953d646cd0e26a391c8e`。042 的独立审查和 58 项机制检查，与当前产品组合完整门禁分别记录。

## 保留的失败

- `check-5d064d1474d6452188e750c4f403bb9a`：官方 SDK Python 准备锁定 registry 输入成功；完整 `python3 scripts/check.py` 退出 1。Host 260 项／4 errors／5 skipped，四处缺少 crypto prepared 输入；Markdown 因基线缺失 039 Spec 失败。
- `check-9d8e918927794fa8bc812bc84833a97c`：同一固定提交的新快照中校验并运输 26104 个准备文件，调用公开 crypto prepare／verify 成功。完整命令退出 1；Host 260 项／1 failure／1 error／5 skipped（761.652 秒）。两处均为 Ninja 不在 PATH：真实装配 CMake 找不到 Ninja，interruption control 因而缺失 build.ninja。此前四个 crypto 错误不再出现。Markdown 缺口仍在。不可变失败和日志不改写，cleanup_unknown=false。

运输 manifest SHA256：`686620680aa1e41606c077968341b97301ffc1ef46b2439b309c0bc196fbac3c`；原始输入和新快照在复制前后逐文件校验，原输入来源 HEAD 与当前固定提交相同。

## 环境恢复与在途后继

本机已安装 `/Users/jiyu/.espressif/tools/ninja/1.12.1/ninja`，SHA256 `a46eca0aae6e8b7792dde0580b766f948fba5fb58fca8127078f7374573af6d5`。仅在检查环境 PATH 前置其目录，不修改源码、测试或系统安装。既有组合准入拒绝只跑单模块的请求（没有创建 attempt）；按原门禁运行完整命令。

后继 `check-89a152f3ece14000b84292041c58172e` 在新快照运行同一完整门禁，保留原始失败。输入准备已经通过，终态待收取，不提前认定通过。原始输出 `/private/tmp/espocket-f0fc-ninja-fullgate-check-20261109.json`，工具环境 `/private/tmp/espocket-f0fc-ninja-environment-20261109.json`。

## 边界

不导入 145 份历史文档、不弱化文档检查、不将缺少 039 Spec 的全局门禁记绿，不改旧 records。云 CI 保持 user_disabled／ci_passed=false；不启动 production build、设备操作、刷机或释放 UNKNOWN。保留的设备 operation 与最初指纹核对后另记结果。

## PR 后继核对

在当前干净 f0fc 提交对本地 `origin/develop=dcea769afd44bf3003c190dff3b7411abfc71f46` 重新只读审计：左右提交数 421／60，临时对象目录中的 merge-tree 退出 1，有 23 个冲突路径，涉及后端 run／overview／state／device、产品装配及其他原 Owner 的领域。证据 `/private/tmp/espocket-f0fc-pr-base-checkpoint-20261109/facts.json` 与同目录 merge-tree.txt。临时冲突树不是交付候选；这次没有重新取远端 freshness，也未修改集成 refs／index／worktree。

现有 PR 前置为按原授权批次明确净范围、原 Owner 语义消冲突，再对 develop-based 实际后继独立审查、完整检查及适用 production build；当前本地组合的检查不能替代新组合证据。现有账本仍返回 PR 登记动作，不把没有登记或历史动作视作完成；不盲目重播退役 039。恢复 PR 后继需上述范围和冲突决策，属于 Tech Lead／原 Owner 的权威。

## 后继实际终态

`check-89a152f3ece14000b84292041c58172e` 已自然结束：运输校验退出 0、公开 crypto 准备／校验退出 0，原始 `python3 scripts/check.py` 退出 1，唯一失败 section 为 Markdown（基线缺 `.scratch/039-parallel-delivery/spec.md`）。全部其他 section 通过；Host 260 项中 255 项通过、5 项跳过，零 failure／error，耗时 1126.146 秒。完整 attempt 因 Markdown 仍为 failed，未覆盖任何旧失败。

真实产品装配报告绑定同一 clean f0fc，result=passed，12 个实际命令全部退出 0，guard_failure 均无；原两处 Ninja 输入失败均已修复验证。原报告 `/var/folders/f_/4wr7x8bj0071ppb30w4nmh600000gn/T/espocket-real-product-assembly-l5mzttnu/report.json`，没有用隔离逻辑测试替代实际装配。5 项 skip 包括三项显式 opt-in 的真实 receipt／descriptor 场景与两项缺少 littlefs 模块的类，不表示这些场景通过。

完整检查不可变记录 SHA256 `ec5dd9a864172d295a014c990e04fdfed26d8c81bc17d423c0f07cdbd6e2ffc9`；原始完整命令日志 SHA256 `324f0770e6fc8f00219642ebdb538a6bcd794dec7a589c71214aad8c6ac7ab4b`。cleanup_unknown=false，检查 operation 已由原 helper 结束，没有活动 claim／检查 operation；只剩原设备 operation `operation-2b02d9a639d747568943dd1ca4b20b57` 的未知占用。

设备原始 payload SHA256 仍为 `f8f2da5e3da8e212a4180428dec65ab4fc61d3d6290c25ddc79bed13f3ebfe85`；保留 operation payload SHA256 仍为 `2e7e4a692566538fc8df153e700aa5474a5ed283b2839c4d8ca9213a356cbb49`。两者逐字节身份与最初输入一致，没有设备动作或释放。

下一步由 Tech Lead／原领域 Owner 收敛实际组合的文档输入及 PR 净范围／语义冲突，再对新固定组合重跑门禁；不重复当前已解释的环境失败，不将当前 Host 结果移植到未验证后继。042 的机制及安全入口交付完成，与全局组合 gate、PR、production 和设备验收分开。
