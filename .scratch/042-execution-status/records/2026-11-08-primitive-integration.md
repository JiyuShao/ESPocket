# 基础执行观测机制实际集成

2026-11-08：用户选择只追加执行观测、复用原资源账本，详见[变更决定](2026-11-08-append-only-first-decision.md)。

## 固定来源与集成

- 当前票据 claim-d9b92daf7ea94f20ab25b872ca2e6944；原生作者 UUID 01a1baae-ec97-7953-ace6-3ee7784acd05。
- delivery-46864cb53ff243a184f2e5efdaf79476；source f2fc969e898c8db6afee5ac94ba9a6c2969e5801。
- reviewer claim-ddc503057dfc44548bb42adc7fc0ad59；不同原生 UUID 01a1bacd-a52c-7fb3-b253-ce1a061fa1a5；独立报告 SHA256 2f8d999c7a0ca4f4ad3f1138023fa337171e0297e88ce7d50639361197e6bac9。
- 正式 SOURCE check-46d8edeae62c4dc58905d8a59e98905c passed，45项零skip；初次Git快照沙箱拒绝的失败attempt保留。
- integration-cf18f7a5ba3f46c3bf5ceeab75bd4295；实际唯一集成目录 `/Users/jiyu/.codex/worktrees/provenance-integration-20261108/ESPocket`，完整 commit `19d15a8fdf873cce3abac92f2642e12f329d4f12`。
- owner/generation：codex-01a153ef／2；实际组合重新19＋15＋7＋4均通过，CLI help通过。

## 限制与后继

原始Markdown命令仍失败：基线缺失039 Spec；没有弱化checker或宣称全gate通过。主checkout权威tracker文档检查曾747项通过，与实际组合的全gate分开记录。

旧claim／delivery903的票据标题哈希不匹配经历保留，不作为接入依据；以当前票字节重新领取并绑定的后继delivery46864为准。标题格式修正不改变scope或acceptance。

不迁移旧状态、不新增锁或scheduler、不操作设备或恢复Device Lab，UNKNOWN设备预约及ci_passed=false保留。只完成[01](../issues/01-execution-status.md)，[02安全入口](../issues/02-safe-cli-overview.md)仍需实现／独立review／实际集成。

原始日志和JSON在本机 `/private/tmp/espocket-execution-status-current-integration-checks-20261108/` 与现有runtime的不可变records；本记录只提炼判定事实。
