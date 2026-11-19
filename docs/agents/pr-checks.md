# PR 检查与交付

PR 创建后仍属于 [Orchestrator 执行循环](execution-cycle.md)的未完成交付。
唯一 Owner 收取当前远端 head 的证据，执行下一步并更新同一个 PR；Tech Lead
可以读取证据诊断机制，不写执行账本。CI 通过、独立审查、产品验收和用户合并分别记录。

## 用户停用云检查

当前 `pr-check-policy.json` 的 `cloud_ci=user_disabled` 绑定用户决定
`disable-paid-pr-checks-20261029-01`，并记录原因。两个远端 workflow 已由 Tech Lead
禁用；版本化 workflow 仅保留手动入口，job guard 为 false。恢复付费云执行须新的用户决定，
再同步远端开关、触发配置和 policy；当前不恢复付款、不 rerun 云任务，也不修改分支保护。

停用模式的 `observe` 只读取前后两次真实 PR 身份；`plan` 仍要求五分钟内证据、正确
仓库／PR／完整 head 与 base SHA、有效生命周期及匹配固定候选。缺失或过期身份返回
`refresh_pr_evidence`，缺少发布仍返回 `register_pr_delivery`，关闭状态仍要求核对。
`state=user_disabled` 和 `ci_passed=false` 明确记录停用；Git 文本合并门槛另行核对，停用不能豁免它。历史失败与 billing receipt
保持原样，停用模式不再消费旧账户等待。Git 文本门槛满足后，draft 返回 `mark_pr_ready`，已 ready 的 PR
等待用户合并；这个结果只处理 PR 交付义务，不代替本机 checks、独立 review、当前完整
组合检查、适用构建／manifest、设备或物理验收。远端保护若仍要求云检查，只报告具体阻塞。

policy 缺省 `cloud_ci` 或显式为 `required` 时沿下述普通 CI 流程；停用模式也校验
完整 policy 结构和决定字段。配置损坏不能成为豁免入口。

## 只读证据入口

`scripts/agents/pr_checks.py --help` 提供 `observe`、`plan` 和
`failure-evidence`。命令不派工、不更新远端、不写账本，不持有独立重试或定时器。
使用现有 [GitHub REST 入口](../development/github-api.md)的凭据和网络权限；
不启用已禁用的 Codex GitHub 连接器。证据保存在既有 `.agent-runtime/`，保留原始退出码。

```bash
python3 -B scripts/agents/pr_checks.py observe \
  --owner JiyuShao --repo ESPocket-Private --pr 6 \
  --push-base <previous-pushed-head-sha> > /tmp/pr-observation.json
python3 -B scripts/agents/pr_checks.py plan \
  --observation /tmp/pr-observation.json \
  --policy scripts/agents/pr-check-policy.json \
  --repository JiyuShao/ESPocket-Private --pr 6
```

普通 CI 模式的 `observe` 读取 PR 前后身份、完整 changed files、所有 check-run suites 和 commit
statuses；读取途中 head/base/state/draft 变化或分页不完整时重取，不使用部分绿灯。
普通 CI 模式的 `plan` 要求五分钟内证据及明确 required-check policy；`--expected-head` 用于固定候选
身份，head 变化返回刷新动作。`--at` 仅供标记为 `offline_replay` 的离线复现。

普通 CI 观察同时包含完整 workflow runs。policy 的 `required_suites` 绑定 workflow 文件、
事件、GitHub Actions app 和 PR 编号，push 检查不能代替缺失的 PR suite。

普通 CI 模式的必需检查和路径适用条件由 `scripts/agents/pr-check-policy.json` 定义：
`validate` 必需；触发 firmware workflow 的路径还要求 `build`。
workflow 触发规则变化时同步修改 policy。缺失检查、空列表、默认 skipped/neutral
均不作为成功。显式接受 skipped/neutral 必须有项目契约依据，不能为消除红灯临时放宽。

相同 suite 内的后继 attempt 替代该 suite 的旧 attempt；不同 suite、事件或 app
的同名检查同时保留，push 绿灯不能覆盖 PR 红灯。失败证据按仓库、PR、head 和失败
检查名生成稳定编号，重试保留原日志和既有退避，不能盲目 rerun。

## 当前 base/head 的文本合并门槛

观察保留 GitHub 原始 PR 响应中的 repository、number、base/head ref 与完整 SHA、
state、merged、draft、mergeable、mergeable_state 和观察时间。前后身份变化拒绝本次
观察；head 或 base 变化必须重新观察、登记，不能沿用旧输入的文本合并判断。
`plan --expected-base` 可额外固定预期 base SHA；已有 `--expected-head` 保持原含义。

只有 `mergeable=true` 且 mergeable_state 为已知非冲突值时，
`git_merge_passed=true` 才表示这对 base/head 当前能够文本合并。`dirty` 或
`mergeable=false` 返回 `resolve_pr_conflicts`，由合法原票修复分支后复验。
缺失、null、unknown 或不识别状态返回 `refresh_pr_mergeability`。
`blocked` 可能来自 draft、审查或保护规则：它不单独证明文本冲突，也不阻止合法 draft
转换；输出始终不声称分支保护已通过。clean 不证明 CI、独立 review、Host、语义／范围、
产品／设备验收或人工 merge；这些门槛继续由原检查和原票负责。

`observe` 的 API 读取失败仍退出 2，但输出可登记的失败观察（仓库、PR、时间和安全错误
分类）；Owner 应登记该失败事实，使旧绿灯立即失效，不能因命令非零而丢弃失败观察。
缺页、无效响应或身份漂移同样不能产生 ready 动作。
登记失败／未知后，原 Store 保留 30、60 秒退避，第三次相同输入仍未知时转为
`reconcile_pr_mergeability`，要求核对 API 权限或计算状态，不再自动反复重查。
退避动作携带 `deferred` 与 `not_before`；唯一 Owner 到期后才读取，不新增定时器。
已有发布的远端 head 漂移观察会替换旧绿灯，并保留固定候选身份要求重新核对；不同 head 的已合并状态不能收起旧候选义务。更早时间的观察拒绝覆盖新证据。
重复登记同一原始观察不增加事件、不增加尝试次数、不重置退避；新 base/head 或结果
重新建立观察。所有未知和退避期间 `can_finish=false`，正常 CI 失败仍保留原诊断优先级。

## 执行动作

| 动作 | Owner 的后继 |
|---|---|
| `inspect_failed_ci` | 读取 check ID 对应原始失败、annotations 和 job steps；诊断后派发限定修复，固定提交，更新同 PR 并重取 CI |
| `follow_pr_ci` | 跟进已有检查，同时推进独立工作；不能当作 CI 通过 |
| `refresh_pr_evidence` | 在用户停用云检查模式重新读取、登记真实 PR 身份；不查询或重跑云任务 |
| `refresh_pr_ci` | 核实新 head，废弃旧候选的 CI 结论并复验受影响审查 |
| `reconcile_missing_ci`、`reconcile_ci_evidence` | 核对 workflow 触发、规则、权限与 API 完整性，记录具体阻塞或修复 |
| `resolve_pr_conflicts` | 在合法原票分支修复冲突，固定新提交并重新观察当前 base/head |
| `refresh_pr_mergeability`、`reconcile_pr_mergeability` | 遵守登记的退避和三次上限；核对 GitHub 计算／访问条件，再收取新观察 |
| `mark_pr_ready` | 当前文本合并门槛已满足；普通模式表示 CI 已满足；用户停用模式保持 `ci_passed=false`。再核对当前完整组合的独立审查和原票条件，通过受支持接口转为可审阅并读回状态 |
| `reconcile_pr_state` | 核实关闭／合并与实际交付关系，不把 closed 自动判通过 |

读取失败入口要求完整 head SHA，例如：

```bash
python3 -B scripts/agents/pr_checks.py failure-evidence \
  --owner JiyuShao --repo ESPocket-Private --check-id 121084628192 \
  --expected-head b852f519d8283b507f9ee0241292d15d36b9757f
```

GitHub Actions job 还核对 run/job/check/head 身份。annotations 和 steps 可能只显示
“exit code 1”；这时仍需原始 job log，不能据此猜定根因。适配器不下载任意 details URL。

## 既有控制接口接入

创建或更新 PR 后，Owner 对真实 `observe` 输出调用
`python3 scripts/agents/control.py pr-record --help` 中的登记命令。
`--head` 必须是已核实的固定候选；`--integration` 可重复传入该 PR 实际包含的
集成编号，命令通过 Git ancestry 校验。主 checkout 的既有 Store 保存 `pr-delivery`
对象和原始证据事件；没有另建数据库或队列。只接受当前 Owner/generation，暂停停止时
不写入；Tech Lead 不执行该写命令。

每次 head 更新或证据过期重新观察、登记。同一 PR 的历史失败保留在原有 events；
新 head 的证据替换当前记录，不能复用旧绿灯。登记 CI 失败本身会成功保存事实，
下一次 `control plan --finish` 返回诊断动作和退出 3；不要将登记退出 0 当作交付通过。

项目 policy 的 `require_integrated_publication` 让当前授权 Effort 的集成批次缺少
PR 关联时返回 `register_pr_delivery`，避免忘记登记后成为空前沿。原有控制规划器
在所有正常返回路径组合 PR 义务；Stop 只读投影和 Tech Lead 监督复用它。
既有 Owner 恢复冷却保留，PR 动作带原证据延后，不重置退避。全局停止仍受尊重。
远端确认已合并且 head 匹配的登记可收起该 PR 义务，但不将合并改写为 CI 或真机通过。

## 固定交付 refs 与远端改向

首次成功登记固定 `expected_base_ref`、`expected_head_ref`，与后续观察的
`base_ref`、`head_ref` 分别保存。即使 SHA 相同，后续 PR 从 develop 改向 main，
或 head 改为其他分支，也不能覆盖固定交付身份。原观察照常保留，原 planner 返回
`reconcile_pr_identity`，不产生 ready／等待用户 merge，改向后 merged 也不收起原义务。
恢复原 refs 并重新观察、登记后可恢复；refs 漂移不属于需自动反复重查的未知计算状态。

已有但未固定期望 refs 的旧记录（包括旧 merged 记录）要求明确核对登记，不从最新
观察自动推定原始交付身份。唯一 Owner 核对原票授权、正确 base 与批次分支后，可在
`pr-record` 同时提供 `--expected-base-ref` 和 `--expected-head-ref` 明确登记／重新登记；
两参数必须同时提供并匹配本次新鲜原始观察。这是明确的 Owner 身份登记路径，不授予
跨原票变更交付目的的权限；分支授权与独立审查仍需照原协议核对。
只读 `pr_checks.py plan` 同样支持这两个参数，以固定 refs 核对当前观察。

## 账户 CI 启动阻塞

仅在普通 CI policy 下，当前 head 的原始证据明确证明账户付款／额度阻止 job 启动时，唯一协调者才调用 `control pr-external-wait`，参数以 `--help` 为准。先登记新鲜 `pr-record`，保持 PR 为 draft，再传入每个失败 check 的原始 `failure-evidence` 文件和明确恢复条件。入口核对全部失败 check IDs、head、GitHub Actions app、run/job/check URL、runner_id 为 0、steps 为空、完整 annotations 数量与明确 billing 启动消息；失败 workflow 必须关联到已证明的 job。代码失败、缺页、缺失／待运行／未知检查和身份漂移均拒绝。

回执在既有 Store 中不可变保存完整原始 observation、失败证据及哈希。登记后的输入文件变化不改变已保存事实；receipt 篡改会恢复具体核查动作。原始失败保持失败，`ci_passed=false`，不产生 ready 动作。CLI 校验提供的原始响应及关联，不能独立认证远端或替代实际只读 API 取证。

已证外部账户条件允许超过普通观察时效而继续等待；它不是最新远端状态或 CI 成功。任何后续登记的 observation、head、check ID、状态、结论、proof 或 policy 变化都会使旧等待失效。恢复条件必须包括账户侧恢复后重新观察当前 head 并实际运行 CI；成功后的普通 CI、审查和 ready 门槛照常执行。该等待只替换对应 PR 的重复失败诊断，不阻挡无关离线前沿。

## 完成边界

`plan` 退出 3 表示仍有动作，退出 2 表示证据／API 无效，退出 0 只表示此 PR 的 CI
交付部分已满足（通过或用户明确停用）、当前文本合并门槛满足且等待用户合并。它不证明产品验收、分支保护或人工 review 通过。
调用方必须将 PR 义务组合到原有 plan/finish、Stop 只读预览和监督，业务票没有动作时
也不能漏掉。独立 CLI 通过不证明该接入已经部署；真实接入及远端恢复验收由日期记录持有。

本次固定输入、通用技能补丁与尚未完成接入见[日期证据](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F039-parallel-delivery%2F%22)。
