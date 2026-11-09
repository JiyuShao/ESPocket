# 2026-11-08 — Provenance 提交、独立审查与设备三栏回执 18–20

## 基线比对

在独立 clone `/private/tmp/espocket-repair-isolation-20261108` 建立了两层提交：

- `5b1c5cd0507db18cc2c1dad406e584fa79a25182`：provenance baseline。提交说明列出来源快照、scope SHA、device/runner SHA、继承的前序 security-stage split 与 cleanup 范围；不是 mechanism-only patch。
- `ee600d5f4e649a29505e6905ce8a931b9083c712`：其上的 fresh-observation／显式端口／固定 Python successor delta。

适用检查：fresh-observation tests `2/2` exit `0`；runner tests `3/3` exit `0`；带 `PYTHONPATH=scripts/agents` 的快照 security tests `12/12` exit `0`；compile exit `0`；`git diff --check` exit `0`。无 `PYTHONPATH` 的通用 discover exit `1`（3 个快照测试因目录布局 import error），已保留为入口限制。隔离 clone 的 docs check exit `1`，原因是该 clone 缺少历史 firmware targets；主 worktree 的 docs check 已独立 exit `0`。

独立审查结论：**暂不可集成**。审查确认 ancestry 正确、两层 commit SHA 与提交内容一致，但发现三项门禁问题：

1. 记录中的 final-successor manifest 对 `adapter.py`、`device.py`、`security_monitor_runner.py` 的 SHA 与快照实际文件不一致，`source_provenance` 还指向另一目录／旧 SHA；来源权威性需要 Tech Lead 决定。
2. `_fresh_observation()` 返回的 observation hash 没有写入 lease/attempt immutable record，后续审计无法证明准入使用过哪份 observation。
3. CLI 的显式 `--port` 只传给 runner，而 recovery admission 仍从 `ESPOCKET_DEVICE_PORT` 或 lease port 读取；显式端口与 lease port 不同时会错误拒绝 fresh observation。

因此没有申请或执行唯一 integration claim，也没有把两个 commit 推入共享集成线。最小恢复条件是：Tech Lead 确认 authoritative snapshot／SHA，并批准补丁把 observation hash 与显式端口绑定写入 immutable attempt，再由唯一 integration writer 重新复验。

## 设备准入

只读节点检查发现 `/dev/cu.usbmodem2101` 与 `/dev/tty.usbmodem2101` 可见；未打开串口、未发送命令、未创建 attempt、未改 lease。账本仍记录 gen12/op2b 的旧 port `/dev/cu.usbmodem101`、`state=recovery`、`candidate_verified=false`、`preflight_ok=false`、`restore_ok=false`、`physical_verified=false`，operation 仍由 `stub-backup-device-operator` 占用。当前设备准入结论：**NO-GO / UNKNOWN**；节点可见不等于 identity、FD、进程或 ROM 已验证。

## 刷机条件

刷机条件仍未满足：没有可信双读 backup、独立 verify、回退证据、候选设备准入或物理验收。保持禁止 flash、erase、eFuse、release 和 automatic reconnect；设备串口继续单占用，未知 lease 不释放。

## 唯一集成 claim

修复后的 clone 已重命名为 `feature/integration-035-provenance-20261108`，并以精确 contract 尝试申请 gen2 integration claim。准入入口返回 exit `0` 但拒绝对象：`{"error":"Task worktree belongs to another repository"}`。原因是该隔离 clone 有独立 `.git`，不是主仓库可注册的 linked worktree；此前主仓库 `.git/worktrees` 注册也曾返回 `Operation not permitted`。因此没有伪造 claim、没有共享集成写入。最小恢复条件是提供可注册的同仓 linked worktree／权限，或由 Tech Lead 明确批准改变现有 claim 后端的仓库归属规则。

### Managed worktree follow-up

支持的 managed worktree 已成功创建：`/Users/jiyu/.codex/worktrees/provenance-integration-20261108/ESPocket`，branch `feature/integration-035-provenance-20261108`，当前 HEAD `db0d0c00543de6d2acbec315823d22e2c13082a`。在授权提升下导入并 checkout reviewed ancestry，保留 `5b1c5cd → ee600d5 → 3418806 → 87b45cf → db0d0c0`。

随后按当前 managed worktree 的实际 baseline 生成 contract 重试 claim；入口以 exit `0` 返回 035/02 的外部设备 blocker，仍未创建 claim。当前最新恢复条件是建立不依赖设备的 Host 票据或解除该外部 blocker，然后以该 managed identity 重新申请 claim，按 deliver → check → accept → integrate 串行推进。没有改后端规则、没有复制伪造 claim，也没有触碰设备。

修复后的独立复验：manifest 绑定 immutable commit、无 pycache；observation SHA 写入 lease/command/attempt；explicit port 同时绑定 admission 与 runner。target fresh tests `3/3`、runner `3/3`、security tests `12/12`、compile 和 diff-check 均 exit `0`；临时 Store recovery end-to-end 复验确认三处 observation SHA 一致。
