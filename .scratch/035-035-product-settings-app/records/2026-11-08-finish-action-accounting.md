# 2026-11-08 — finish action accounting after restart

本记录核对 `control plan --finish` 的 32 个 action。核对输入为实际 plan JSON `/tmp/espocket-plan-finish.json`、当前 `.agent-runtime/state.sqlite3` 的 `status`、不可变 records，以及 2026-11-07 对 039 的用户取消决定。没有重跑旧 check、没有修改旧失败、没有访问串口或释放未知设备占用。

## 结论

32 项不是 32 个当前可执行任务。按 `(action, integration, delivery, attempt)` 去重后仍为 32 个账本条目，但其中 24 项属于已被后继、合并或取消范围取代的历史提示，5 项是已明确拒绝或没有现有收件证据的旧交付提示，2 项是当前设备跟进，1 项是 PR 证据刷新。`finish` 当前没有消费这些后继终态，因此仍返回 `action_required`；这属于 planner 的历史动作未收敛，不能据此重派旧矩阵。

### 已被后继取代或已关闭

- BLE/memory 组合 `integration-71c327...`（delivery `578e1c...`、`637a74...`、`532389...`、`f6e50...`、`92db1...`、`44d0fd...`）已进入 `a8a226...`，随后纳入当前 0f 业务组合。`check-591be4...` 七命令已 raw0，`operation-7a39...` 已 released；其 closure 和当前输入见 `batch-abb449...`。正常 production/manifest 仍是后继，不应重跑旧 08b 组合。
- Water `integration-448159...` / `delivery-3e047...` 的后继为 6cc 与 `build-d17b...`；Mario `integration-790d20...` / `delivery-563639...` 的后继为 11bd 与 `build-349f...`。两条旧 `check_current_combination` action 不再是当前输入。
- Settings/Startup 的 `integration-ac256...` 及 `integration-eea600...` 旧组合已被 PR14 合并后的 develop 及当前 0f 组合取代；当前 0f 窄 Host gate、normal production 和 Release Candidate 均已完成。
- Weather `integration-3ea4c...` 的 095a 交付已被 PR18 合并 commit `dcea769...` 及 develop tree `0e835e...` 取代；`delivery-d269...` 已接受，不能再对旧 integration 重跑。
- 039 监督/机制条目（`integration-153974...`、`1ad658...`、`1d553...`、`261d...`、`3153...`、`443d...`、`6862...`、`7673...`、`81b3...`、`9881...` 及其旧 failed-check successors）随 2026-11-07 用户取消 039 整体范围而停止。旧 records 保留，未执行新的机制修复。

### 仍有明确状态但不应被 finish 误报为可执行

- `delivery-32ea...` 已有 2026-11-06 独立拒绝记录：它把已淘汰的 `espocket_settings` 当作入口，未接受、未集成、未构建。正确后继是 `ef84c530...` 所在的当前 0f 组合及窄复验报告 `d1f823...`；不能对被拒交付执行 `review_delivery` 接受。
- `delivery-79aa...` 没有现有不可变收件记录，且属于已取消的 039 机制路径；没有受支持入口可以安全地把它补成已收件，保持为能力缺口。
- `refresh_pr_evidence` 的历史动作已被现有记录覆盖：PR15/16/17 已于 2026-11-06 核对为 merged，PR18 于 2026-11-07 合并；云 CI 仍为 `user_disabled / ci_passed=false`，不恢复付费检查。

## 首个真实后继

该批次的 normal production 与 Release Candidate 已完成：commit `0f66580049ed3b3214310742dc0c7a16cbb975bc`、tree `3af66b6f110d29a4816027c24eade75798209e7e`，build `build-68738e77e28945b6a9be22b1f432d817`，manifest `fb5f1cbedb29a072a0875a1b18068ade8925b271ae23aed1c8d19a1a32e51f48`，release `release-fe352817d5254d0bbf2af92ebcc54fd0`。因此首个真实后继是当前候选的设备安全边界：可信完整 32 MiB 双读备份、独立核验、预检及后续物理条件；不是重新 production build。当前 status 显示没有开发/build/integration claim；设备 operation `operation-2b02d9...` 仍为 gen12/recovery/UNKNOWN，且 process inspection unavailable。现场 `df` 当前可用 `36,538,188 KiB`（约 34.8 GiB），不构成生产构建阻塞；本轮仍不启动构建，也不触碰设备。

恢复条件是：设备线完成当前 recovery 的安全终态，并在现有明确授权下取得可信双读备份、独立核验和预检结果；未知占用仍保持。041 图标许可仍缺外部权利人/来源条款，恢复条件是取得可引用的权利来源，不凭无 LICENSE 记录推断结论。
