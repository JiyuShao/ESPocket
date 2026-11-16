# 040/07 observation-port attribution

本记录将已接受的 042 执行观察机制归入 040/07 的独立机制票。它只建立可追溯的引用关系，不改写历史 ticket、delivery、review、SOURCE 或 integration 身份。

## Authoritative links

- 原票：[040/07 — 042 独立机制归属](../issues/07-observation-port-attribution.md)。总体范围由 [040 testing strategy spec](../spec.md) 持有。
- 已接受净移植：`delivery-46449f36e4654b7c8099c16541d8dbf9`，source commit `366dfceb974380cbb1a720be514d68da2b7ec561`。
- 正式 SOURCE：`check-873ad53ff2e34f6687c72a6e5840c603`；不可变记录 SHA256 `65dea8f338ca1caa7a70c7af516c29068e6dc1a96933fb8aa5d77659cee9999e`。
- 独立 APPROVE：`review-fec71632d1604c088067133cc4cc6736`，报告 `/private/tmp/espocket-develop-042-port-review-evidence-20261109/report.json`，SHA256 `a038853917b69971b3c051c326fcafa1ded7e075e67eb8c52dcb7a748dc37758`。
- 当前组合：`integration-82c567e04a024896810a4e14b4bea8dd`，组合 commit `c84b59a46df18aaeaf029f4e2737b587deeac633`。对应完整门禁 `check-3b3430f47c354befbc1d6d27e47ad7f2` 仍单独保留，不能由 SOURCE 或本记录代替。
- 收件依据：[040 workflow-02 receipt](2026-11-09-workflow-02-receipt.md) 明确 042 SOURCE、独立 APPROVE 已收取，且 040/07 持有新机制归属；[current combination host failure](2026-11-09-current-combination-host-failure.md) 保留组合检查失败事实。

## Attribution boundary

上述 delivery、SOURCE、review 和 integration 均保留其真实历史 035 身份。本记录只作为 040/07 的当前执行观察入口：它不回填不可变 ticket 映射，不把组合检查转为通过，也不宣称 PR、production、设备或物理验收完成。后续 040/07 机制工作应沿本票继续，产品、production 与设备边界由各自票据持有。

## Execution

本记录由 claim `claim-feb33dae615d406598c447b47c28f8d8` 在固定 assigned inputs worktree `/Users/jiyu/.codex/worktrees/040-07-observation-port/ESPocket` 创建，基线为 `5ebe8e977f6753e74b7ba9e69fc3912da90b8bcd`。检查仅运行 Markdown 文档校验；没有设备、CI、PR、远端或主 checkout 写入。
