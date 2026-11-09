# 2026-11-08 — TECH-LEAD-START-ACTUAL-REPAIR-20261108-13

## 现场与范围

- worktree：`/Users/jiyu/Code/personal/@projects/ESPocket`
- HEAD：`6937a6a0e452ebcf8685fa837d734b305897b52a`
- owner/generation：`codex-01a153ef / 2`
- 设备范围：`espocket-s3-a0f262e30b68` / gen12 / `operation-2b02d9a639d747568943dd1ca4b20b57`
- 本回合不执行设备动作；复用此前唯一 fresh observation，不重复 identity、process 或 FD 检查。

## 实际修复

1. `scripts/agents/device.py`
   - recovery admission 接受显式 `--fresh-observation`，校验 device/generation/operation/
     identity/当前端口、空 process/FD 集合及 kill-0/lsof 探针。
   - 该 observation 存在时，旧 command descendant closure 作为独立历史收尾缺口处理，
     不再把同一回合的新接口 admission 反复阻断；UNKNOWN lease 与 operation 不释放。
   - managed child 支持明确的当前端口覆盖，并在系统 `ps` 不可用时使用受限 signal-probe
     标记，避免把同一环境限制转成无限 retry。
   - security-monitor 支持显式 `--port`，将端口绑定传给 runner。
2. `scripts/agents/security_monitor_runner.py`
   - 新增 `--port` 与 `selected_port()`；显式当前端口优先于旧默认 `/dev/cu.usbmodem101`。
3. `scripts/agents/tests/test_security_monitor_runner.py` 与
   `test_device_admission_record.py`
   - 覆盖显式端口优先级，以及一次性 admission 的 scope、expiry、失败后继和禁止动作。

## 验证与边界

- `py_compile`：通过。
- security-monitor runner tests：3/3 passed。
- admission record test：1/1 passed。
- `python3 scripts/docs/check.py --markdown`：通过。
- `git diff --check`：通过。
- 未创建新的设备 attempt；未重试、未开串口、未 reset/query、未 backup/verify/flash/erase、
  未释放 UNKNOWN。

当前 worktree 原本已包含大量用户/历史未提交内容，且本修复未提交 commit；因此回执以
实际路径和 HEAD 为准，不声称已形成独立 commit。
