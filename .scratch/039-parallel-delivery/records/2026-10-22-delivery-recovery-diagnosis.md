# 已释放交付恢复缺口诊断

## 问题与复现

用户要求“你再看看，有没有问题”。最新 Orchestrator 虽已清零服务错误，仍将 040/01 的 `reconcile_missing_delivery` 报为等待且无新可执行变化。真实 `control plan --finish` 返回 3；原生回合显示 `integration deliver` 拒绝已释放 claim，独立检查创建 Git worktree 又受 sandbox 权限阻止。

隔离最小复现：使用现有 IntegrationTest 的真实 Git fixture，将 claim 保存为 released/delivered 后调用正常 delivery，稳定报 `Claim is inactive, fenced or has a stale token`。这与生产错误一致。候选原因依序为：缺失合法历史恢复入口、释放入口允许丢掉交付登记、权限失败被误作普通等待。前两项由接口复现确认；第三项由原生错误确认，恢复取决于宿主实际受控权限入口。

## 修正

- `integration reconcile-delivery` 允许当前协调者在同代次/token 下恢复已停止且以 delivered 释放的固定提交。原范围、真实 worktree/分支、基线、完整提交、owner checks 的原检查仍执行；当前原票 SHA-256、恢复原因与旧 claim 事实保存为 provenance，不改旧 claim、不复活 lease。
- 有活动替代领取时拒绝；同输入重复恢复返回原不可变交付；不同固定交付拒绝覆盖。恢复仍进入独立检查、review 与串行集成。
- 已接收结构化指令的 developer/research claim，`release delivered` 必须已登记固定交付，避免再次制造该死结；历史未迁移票契约保留。
- 退出检查仅能给出程序返回码，宿主没有强制出口 hook 的限制仍存在；successful native turn 的 healthy 只代表回合正常结束，不代表业务已交付。

Tech Lead 独占本轮实现和隔离测试，不写生产账本或活动票。生产恢复与活动原票由原 Orchestrator 执行；没有新增 Agent、聊天或调度服务。

## 验证与运行接通

新增回归先失败：恢复入口不存在，受管票先释放未被拒绝；修正后通过。新增跨模块测试从历史 released/delivered 经真实恢复登记、独立快照执行检查、accept 到 control 返回 integrate_delivery，覆盖上次手填 delivery fixture 漏掉的接口连接。实际 CLI 重复恢复也已验证。

最终 Agent 回归 92 项：77 项通过，15 项因原环境进程检查限制跳过；558 份 Markdown 检查通过，`git diff --check` 通过，原暂存补丁 SHA-256 仍为 `e8e8f8ed1e861889e3d2470b9cf8a073171e06e7a5d6f421b615495d05c3655d`。

冻结输入位于 `.agent-runtime/control-mechanism-20261022/v3/`，manifest SHA-256 为 `bdcbed1f41bee1aedede6e4b82fece7b6088247be5d018a514b960ed0f07676e`。2026-10-22 07:30:06 UTC，Orchestrator 已通过新入口恢复真实交付 `delivery-f8a5238ed0e244d088e73c947de1ab4c`（固定提交 `a2b1a0843e27d9f157cf45c48c9466c3a1d62d5f`）；原票 hash 保留，当前票 hash 单独记录。真实 `plan --finish` 已从 missing_delivery 转为 review_delivery，并出现独立复验 operation。复验、审查与集成尚未在本记录时完成，生产恢复不能以隔离测试替代。

2026-10-22 07:38:31 UTC，复用固定 worktree 完成第二次独立复验 attempt `check-1b621d1b191547e98b41bdeca15ed47b`。Git 快照创建已成功，实际结果为 Markdown 检查 exit 1（既有 managed_components 链接缺失），`scripts/check.py` 120 秒超时；因此 `integration accept` 明确拒绝“successful independently executed check”，未创建 review。`control plan --finish` 仍返回 3/action_required（review_delivery），等待真实通过复验或验收条件决定；没有进入集成、PR、设备或主线。

## 尚需衔接的范围

原空转修复记录文字授权了 040/01 后继续 039/08 的可独立调度缺口，但其已接受 JSON 只列 040/01。控制器只规划精确指令票，不能据此宣称全部文字授权已处理。原 039/08 还保留 039/07 和 040/01 的依赖；Orchestrator 须按已有授权拆出可独立交付步骤并补正式交接，保留原依赖和验收，不能编辑已收到指令的同号 JSON 或自动放开历史产品票。

## 后续审查：失败后空等与终态漏验

用户再次要求审查。真实独立复验 `check-c507f6b1a40f46c89ea2e0c157cecae6` 和 `check-1b621d1b191547e98b41bdeca15ed47b` 均失败；前者完整检查退出 1，后者完整检查被 120 秒 timeout 截断。控制器此前完全未读取 check 记录，仍返回 review_delivery；最新 heartbeat 因而继续等待已失败的复验。

新增真实失败回归先报 review_delivery 与 resolve_failed_check 不符；另一回归把未验交付的原票标为 resolved 后，旧 plan 错误允许结束。两条修正分别为：按实际检查事件区分跟进／失败处理／通过后 accept，以及终态票仍核对已登记未集成交付。检查同秒完成时使用现有事件 seq 消除随机 ID 排序；已有 accepted review 后若出现更新的失败检查，失败继续保留为待处理。没有新增监督 Agent 或后台服务。

真实 plan 已返回 resolve_failed_check 并附失败命令与日志；不是把该动作判为无事可做。日志显示新 Git 快照缺少 ignored managed_components。现有 integration check 可在同一 commands 列表前置锁定依赖准备，原必需检查保留；只准备 source worktree 不会传入新快照。已交接原 Orchestrator 使用 Firmware README 的环境准备入口核对覆盖和实际运行时长。

本轮最终回归 94 项：79 项通过、15 项原环境限制跳过；控制模块22项通过。真实失败→修复动作→通过后accept、同秒事件先后、旧审查后出现新失败、活动检查跟进、终态票漏验均有覆盖。原index hash保持不变，diff-check通过。固定输入为 `.agent-runtime/control-mechanism-20261022/v4/manifest.json`，hash另由该文件字节核对。Markdown检查发现并行活动票040/01误用不支持的 blocked Status，已交由唯一写入者Orchestrator按triage规范纠正；原票Blocked by保留具体失败原因。此前生产 delivery 已恢复，独立检查仍失败，review和集成未通过。

## 2026-10-22 08:22 UTC 自动修复交接与依赖准备复验

- `team-autonomous-repair-20261022-01` 已由 `control sync` 返回 `received`；同号 `team-idle-loop-repair-20261022-01` 返回 `already-received`。039/10 已加入 039 Spec 的 ticket index，未改变 039/08、039/09 依赖。
- 票状态修正为规范 triage role `needs-info`；`python3 scripts/docs/check.py --markdown` 当前通过（558 files）。
- 在固定 delivery `delivery-f8a5238...` 的全新 Git snapshot 内执行新 attempt `check-f9b82bd396384677853eea6ec66ebde8`。临时前置脚本按 `firmware/dependencies.lock` 物化并校验 13 个非产品 Settings 组件，exit 0；它跳过已由产品自有 Settings 替代且已从 lock 移除的 registry Settings。
- 原必需检查均真实执行但仍失败：Markdown 检查发现历史 records 还引用未物化的 service/helper/manager/agent/audio/runtime 等组件及生成的 `gen_bmgr_codes`；Host check 250 tests 运行约 245.6 秒后失败，具体包括环境未传 `ESP_IDF_VERSION` 导致 idf.py TypeError、PATH 未包含 Node 22、以及多个未准备组件源码缺失。失败记录和日志保留，未创建 review。
- 当前 `control plan --finish` 已给出 `resolve_failed_check`（attempt、失败命令和日志）以及 039/10 `dispatch`，不再把失败检查当作泛化 review 等待。下一修复假设需补齐 snapshot 的完整锁定 host 依赖/生成输入，并提供 `ESP_IDF_VERSION=6.0.1` 与 Node 22 PATH；在新证据前不重复同一 commands。

## 2026-10-22 08:34 UTC 039/10 固定交付现场

- 新授权 `team-autonomous-repair-20261022-01` 已收件；039/10 已入 Spec index。当前 v4 控制文件冻结清单为 `.agent-runtime/control-mechanism-20261022/v4/manifest.json`（94 项回归：79 passed、15 environment skip）。
- 尝试为 039/10 建立独立 claim 时发现固定实现还依赖同一批次已有的 `scripts/agents/run.py` 与 `scripts/agents/integration.py` 修改；初始 contract 以旧 `2642547` 为 baseline，独立 worktree 中控制测试因此无法通过，且该 worktree 不含当前主 checkout 的未跟踪控制/记录文件。该 claim 已以 failed/confirmed-stopped 释放，未保留文件、未修改主 checkout。
- 当前可核验的是 v4 隔离回归与主 checkout Markdown 通过；尚未形成 039/10 的固定 commit/delivery/review。下一步需在包含 v4 依赖的干净集成基线重新领取并固定交付，不能把 manifest 或测试回归自称为 delivery。

## 2026-10-22 09:32 UTC — 039/10 交付与 040/01 复验

- 039/10 固定交付：commit `839c6b605766e91b998b8857c8049cf7ad515894`，delivery `delivery-3569e446aa1e48e581c42262818760c0`，独立 review `review-e70e9e26e2e5457eb10c668ba6fad891` accepted；22 项 control 回归测试通过。Claim `claim-197ededdb95f428abb6838747442fe58` 已按协议释放为 delivered。
- 040/01 新 attempt `check-7f9cbb63494d4230980834c8de2939f6`：IDF 依赖物化脚本因使用默认 Python 缺少 `idf_component_tools`，Markdown 与统一检查均失败；不作为修复结论。
- 040/01 新 attempt `check-99110167f2034a7d8803a199626041a8`：改用 `/Users/jiyu/.espressif/python_env/idf6.0_py3.14_env/bin/python`，依赖物化和 Markdown 通过；统一 `scripts/check.py` 在 64 项 Agent、全部组件／native/runtime 测试后进入 host suite，最终出现 `[Errno 1] Operation not permitted`，未通过。
- 040/01 新 attempt `check-b2fb6d3920ba49379266dc098ce0c6ed`：将 `scripts/check.py` 单独作为新假设运行，依赖物化通过；统一入口在 host suite 后段 10 分钟超时（exit -15），没有完整通过证据。直接在同一准备快照运行 `firmware/test/host` 已独立通过 255 tests、2 skips，但不能替代统一入口门槛。
- 当前限制：真机、远端、main、PR 均未操作；040/01 保持 needs-info，统一检查仍阻塞。下一步是定位统一 host suite 串行资源／权限超时后再次独立复验，禁止重复同一无新假设的失败。

## 2026-10-22 10:30 UTC — 完整统一检查通过与流程缺口

- 新 immutable attempt `check-9fec0b2b397f4a4f8a885f1b815da8d4`：先物化锁定 `managed_components`/`gen_bmgr_codes`，链接已验证的只读 `firmware/build`、`sdkconfig`、`sdkconfig.old`；逐组件 lock hash 校验通过；`scripts/check.py` exit 0（Agent workflow 94 tests/15 skips、host 255 tests/2 skips、其余组件/native/runtime 全部通过）；清理命令 exit 0，快照 clean。
- 尝试将相同命令组登记到 040/01 delivery 时，受控审批流多次超时/断开；无沙箱调用则因 Git worktree 写权限失败。保留 `check-9fec...` 作为真实独立复验事实，不伪造 accepted review。
- workflow conformance audit 已核对：当前无活动 developer/reviewer claim；039/10 固定 delivery/review 已完成，但没有新的 integration/batch/PR 证据；039/07 迁移仍未实施。环境复验与控制缺陷当前不可再拆成两个独立写入线：039/10 代码已固定且 claim 已释放，040/01 只有一项独立检查；因此本轮无安全的第二条开发线可派发，避免重复派工。
- 下一步：在不重复完整检查的前提下，解决 review/delivery 登记和本地串行集成权限；完成后按 039/07 既有 PR 门槛核对远端规则。未操作设备、origin、main 或 PR。

后续集成后准入缺陷、实际原生绑定与正确 delivery 关联检查接续见[进展判定修复接续](2026-10-22-progress-repair-continuation.md)。
