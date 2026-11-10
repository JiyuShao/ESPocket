# 2026-11-10 — Workflow Engine 现场接入与 F1 后继

本记录由唯一 Orchestrator 持有，回链[040/08 原票](../issues/08-assigned-worktree-admission.md)。WF-ENGINE-LIVE-20261110-01 授权本次机制接入与修复；本次接入验收不以所有产品票完成为前提，也不替代原票的 PR、构建、设备和未来唤醒门槛。旧不可变记录未回填。

## 执行权威与实际加载

- Owner `codex-01a153ef`、generation `2`，普通聊天 `01a153ef-5bce-7053-bb82-44315bc10c87`；没有第二协调者、数据库或调度器。
- 实际执行目录 `/Users/jiyu/.codex/worktrees/workflow-engine-develop-live/ESPocket`，分支 `feature/workflow-engine-develop-live-20261110`；主 checkout 只持有既有 journal 和活动 tracker，不作为本次代码加载证据。
- canonical develop 为 `b83a32dfc61829ddc35505f090dac7d0e2d0f9ac`；机制组合 `970221a8c49208756e0f9ee107a04feb04b8547d`，F1 串行集成后为 `3e3314e24aae49fac68f0b098d92a09fb695c5b0`。相对 develop 的 tracked firmware 未改变。
- 从实际目录调用 Engine `identity`，确认 Engine、原 run/control/execution-status 模块加载。F1 后 policy SHA256 `62d58000ed751c17b00cca1cec9fc0e11d944b2af1375e55cc6c26bc9e380470`，固定 rules 与 accepted dependency 均为 `3e3314e`，没有将该配置接受误记为完整组合通过。
- 当前模块 SHA256：Engine `2164b3329e183a984f3ad612a763159e926217ad2ca8b8cd47bbbb53c8333137`；run `c5a916958f9b7bb71e22cf34c84122028d39f526a42e1563b53fab24a5501703`；control `03a3c3857979428972667ff71c0ec989cb56c688125e8f4e41a901cc71bb3d00`；execution-status `1c2a67b0bc7308fb7ec6cd69a0aa4ac5d18d2b5321222894056d3aa9dc08a5c2`。
- 原生 `get_goal` 仍返回 `blocked`，旧项目目标未被伪称为 active 或 complete。已授权工作继续沿原 CLI/Engine 适配入口运行。

## 修复与回归边界

绑定失败的原子性修复源 `2102ab40f3c1fb853e9d5387e459d801d83a341f`：原负控可复现 claim 在拒绝 turn 时已变化；修复后同一 Store 事务回滚 claim/events。15 条适配器回归通过，相关 162 条与独立 148 条通过。文件与 SQLite 之间仍不声称跨介质原子性。

术语入口改为 GLOSSARY 唯一权威；删除运行时 CONTEXT fallback，保留词条非空和定义句数校验。历史 CONTEXT 链接仅允许固定 pre-migration b83 中未改变的 records、精确目标、无 fragment/符号链接及正常 Git blob；不是运行时兼容。12 条术语/来源回归通过。根 AGENTS 仅迁移术语段，未混入 dirty primary 的其他指令改动。

旧指令 `tech-lead-20261109-permanent-workflow-01` 的原始 source 已被另一个编号的文本占用；固定原文在 `2026-11-09-permanent-workflow-goal-original-01.md`，normalized digest 仍为 `f9ef9cdce8e857480917d720abd2dfe5ec0edec6e8844fbc15706a513a6e7fef`。同编号所有来源必须一致；冲突只隔离受影响票。原 receipt 不修改，另追加同 digest 位置记录 `instruction-location-d798e3366cb6358cbdb85afa`，record SHA256 `7d1d0052748bbf6a007a57b13ab049032cb73cbd3e4a7de773b6cd75b3daf82a`。最终冻结来源回归 11 条及独立 11 条通过；实际 sync 前后旧 instruction 与设备对象保持不变。

Stop 路径已指向实际固定执行 checkout，主 journal 解析沿 `primary_root`；28 条相关回归通过。全局精确信任与真实宿主 Stop 调用尚未证实，不用手工事件冒充宿主调用。

## 原生审查、F1 与串行交付

首次真实组合审查 claim `claim-fb1e0bd8b1fd42c3a4132ad265a8239d`，原生 thread `01a1c345-a16e-7570-9331-b93abb6c3241`，turn `01a1c345-a1ee-7dd2-afc2-813f9f754d0f`；实际独立目录、970 HEAD、14 个规则输入已验证。38 条适配器/来源/词汇回归通过，无机制代码 blocker；发现 team.md 的一处 CONTEXT 文字残留 F1。审查与原完整检查真实重叠。报告 SHA256 `351f1d9ab910d0877f231365ed2210dc7c7428cac078ccfbd49d608e4f035046`。

F1 开发 claim `claim-47b06875028b42468f9be0c133155943`，实际独立目录 `/Users/jiyu/.codex/worktrees/workflow-glossary-f1/ESPocket`，原生 turn `01a1c355-bd62-75f1-8b75-73e60dcef9fe`；固定源 `6130b97d078d4002f5ef175015ed3d78d6e880d5` 仅改 `docs/agents/team.md` 一行 CONTEXT→GLOSSARY。原交付 `delivery-cee467b2a5414447a9ec55d20adf8f24`，开发者 prep 与 626 文件 Markdown 均 exit 0。

F1 独立审查 claim `claim-d9398f0975bf45478acd2100ca574f5b`，turn `01a1c35c-3ad8-7e10-85c4-0a158aacf2ef`，沿固定 970 规则只读审查精确 6130 源。初次固定快照创建被 sandbox 拒绝，失败 `check-2332dcd1b0194f18ab78531bcdf39557` 保留；已授权提权恢复后 `check-3814c0e4f04d4603bb56f651d1628a76` passed，prep/Markdown 均 0，626 文件，cleanup_unknown=false。审查者独立核对原 record、SQL 索引、日志 hash 和候选 identity 后 APPROVE，无覆盖削减；报告 SHA256 `26c5505d1b3f110385e602189c07f354f3932b7a0a98b5abf2cdbfb7c46b9458`。接受与 claim delivered/released 均沿原后端登记。

唯一集成 claim `claim-aad39699bd39472682899085d6bb82ef`，turn `01a1c35f-a9fe-7283-a2fb-838bb0ef7f14`，实际970基线与规则核验后真实绑定。原 `integration-c522d05cb58d42c8b96685c70ae02e20` 成功生成 `3e3314e24aae49fac68f0b098d92a09fb695c5b0`，parents 恰为970与6130，一行 delta，目录 clean。不可变 record SHA256 `fb7479c2d596ac97650c9f73a98660d2823de29fb9ef18b245113de5d9c8e36c`。进程结束后合法释放集成预约；开发与集成的 execution 通过各自原不可变结果记录 succeeded。

## 已完成审查与观测契约缺口

两次审查工作都已完成，claim 均 delivered/released，没有等待 Worker 或外部资源。首次含 F1 发现，第二次批准精确修正；不重跑未改变的审查测试。

执行观测分别保留 `execution-b4fd76919afc49a7a482bb75d8cc32b0` 和 `execution-bb840acbedf348deb4f20928786035b6` 的 blocked。原终态接口只接受与 admission identity 匹配的 immutable check/integration；第一次检查没有 reviewer claim provenance，第二次 reviewer 的规则/工作目录 baseline970 与实际受审 source6130 不同，审查 JSON 本身不是该接口支持的证据。不能伪造 succeeded，不能把这种观测差异描述为仍在执行审查。

影响仅为这两条 review TaskExecution 无法用当前终态契约闭包；原 source check、独立接受、串行集成事实均保留。本次不声称所有阶段生命周期已经闭合。具体后继：后续 review 任务包在现有 policy 范围内对齐受审目标、实际执行目录与固定规则；若合法准入仍无法表达“固定规则970审查源6130”，由原040/08机制后继明确区分 rules identity 和 review target，并为独立 review 的受支持终态证据补齐契约与负控，独立审查后才能采用。不能为闭包静默更换规则、回填旧记录或扩大 result 接口。

## 完整检查、保留失败与资源

970 的原完整检查 `check-6c6ae4b060cf4cc69af0d9d7e3b50e5a`：prep exit0、Markdown626通过、548 backend tests通过，产品组件/App 检查通过；最终 firmware/test/host 仍在正常编译运行时到达1200秒时限，命令 exit -15、timed_out=true，整体 failed。清理 EPERM/unknown 保留，不称完整门槛通过。随后实际主机进程表与 signal0 确认 PID86777/21103/22018、PGID86777及快照后代均不存在，才沿 finish-operation 释放 Host `operation-85ddab2f72ab4b7bb8c6f7ca73e83cab`；原失败和保留快照未改。

3e3314e 的原完整检查 `check-1a8389ceb03c4406a791e4ece44b387c` 已终态 failed，CLI exit1、cleanup_unknown=false；没有超时。原 `python3 scripts/check.py` 耗时2979秒：Markdown626、548 backend tests及组件/App suites通过；最终 Host 370项，1 failure、1 error、6 skips。不可变 record SHA256 `218c38214dd0538048bcbc213052b00942743f56ebb25009d5a82fb8fc07ab3d`，原日志及失败保留。

完整汇总明确：error 属于 `test_00_managed_inheritance_and_internal_stop`，因 Ninja 配置失败未生成 build.ninja，读取该文件时 FileNotFoundError；failure 属于 `test_actual_product_assembly_unwinds_before_destruction`，配置命令0.36秒即 exit1，CMake 报 Ninja/CMAKE_MAKE_PROGRAM 缺失，尚未进入产品编译。Runtime uninstall 实际 PASS，八条命令全部0；后续 Weather hook PASS 不覆盖前两项失败。

## Ninja 环境诊断与改变后复验

实际 shell PATH 找不到 Ninja；现有固定宿主二进制为 `/Users/jiyu/.espressif/tools/ninja/1.12.1/ninja`，version1.12.1、SHA256 `a46eca0aae6e8b7792dde0580b766f948fba5fb58fca8127078f7374573af6d5`。原 `scripts/check.py` 会过滤所有 `.espressif/tools` PATH 条目，因此只 source SDK export 或加回该目录仍会被删除。原 `_host_tool` 的 CC/CXX 目标编译器隔离保持不变。

最小实际 CMake project在缺 Ninja 环境 exit1；仅显式指定上述 Ninja 后配置0.3秒 exit0。窄环境修复使用 `/private/tmp/espocket-engine-ninja-environment-diagnosis/bin/ninja` 的固定符号链接，目录本身独立，经过原 Host PATH 过滤后仍可查到该宿主工具；并固定 CC=/usr/bin/clang、CXX=/usr/bin/clang++。原 actual host_environment 下哈希、版本、cmake/ninja/node/npm/nm/otool 准入前校验通过。没有改源码、测试断言、源锁、编译器隔离或设备门槛。

诊断沿原 `reserve-operation` 领取 Host `operation-56dc1bd62a384420b0e29845bda228ec`，在原固定3e snapshot复验两条实际失败测试，耗时471秒、exit0、无 unknown cleanup。Product interruption与完整 Product assembly 均通过；后者完成886步构建以及全部12条配置/构建/运行命令，每条 exit0/waited，固定输入 inventory 保持。原始目标日志 SHA256 `e2f38d6dd45030d00f600d8f6f28fd7852e6133291f342748a8fb524c3bd33ba`。诊断预约在命令终结后单独释放。释放 reason 将命令数误写24，实际12；更正证据 `release-reason-count-correction.json` 已另存同一诊断目录，原释放回执不回填。

改变后环境已启动原完整后继 `check-84935205ca04430c8a183e8fd8daf160`，Host预约 `operation-9632e6b22c164dfab8d54c874da13b98`：源仍为3e3314e，独立新快照、原 `scripts/check.py` 全部门槛，未借用目标两项通过替代完整检查。时限5400秒，基于原2979秒+目标471秒=3450秒，留1950秒余量；memory1536MB、disk4096MB。准入前工具校验先通过才调用原 CLI；正式命令另有原 Host filter下固定 Ninja/编译器的前后校验。当前正式前置校验、锁定依赖准备、Markdown626和生命周期检查通过，backend suite在途，终态待收取。原两次完整检查失败均保留，不报告完整门槛通过。

设备 `operation-2b02d9a639d747568943dd1ca4b20b57`、`espocket-s3-a0f262e30b68` generation12、recovery/UNKNOWN 继续占用；没有打开串口、探测、刷机或释放。PR21/22/23 沿既有固定集成交付维持 draft；云 CI 保持 user_disabled / ci_passed=false，不恢复收费检查。本次未扩大三份固定提交的外部发布授权。

## 唤醒与出口

已读取保存的 `espocket-orchestrator` ACTIVE15分钟配置，目标仍为原普通聊天，提示沿实际 execution-cycle。配置保存、当前实际加载和 after-turn 唤醒是三类证据。本回合重叠到达的 heartbeat 不充当新规则回合结束后的自动恢复证明；15分钟 after-turn 与30分钟 TL 监督仍需分别收取真实事件。原生 Goal blocked 与真实宿主 Stop 未验保持准确。

本次原后端 `control plan --finish` 的在途原始 JSON 为 `/private/tmp/espocket-engine-native-ninja-finish-inflight.json`，原退出码3单独保存于同前缀 `.exit-code`，outcome=action_required。对本次集成的实际动作是 follow_check/follow_operation，指向9632预约；已接续原命令会话2212并读取849的正式日志，确认检查仍推进，没有把 gate 调用或资源占用误记为完成。全图还有历史组合复验、失败后继、验收与PR等义务，未被本次接入范围取消或声称完成；当前新机制发布也未借用先前三个固定提交的授权。完整检查结束后仍须收取终态并再次运行原出口 gate。

曾并发调用 status 与持有写事务的 finish planner，status初始化返回 database is locked/exit1；原失败保留，planner结束后串行调用原status已exit0，确认只有设备UNKNOWN与新849检查两项operation活动。后续共享Store CLI串行调用，不更改数据库、超时或隔离规则。更新接入记录后的主目录文档检查exit0，共797份；实际代码门槛仍以独立3e快照的检查为准。活动原票保持 ready-for-agent；没有把接入机制的阶段性进展写成整票验收完成。


## 04:04 UTC 同回合恢复核对

恢复后从实际 live checkout 再次运行 Engine identity，HEAD仍为完整3e3314e，clean；owner codex-01a153ef/generation2及policy62d58000保持。实际读取 team、execution-cycle、coordinator、control 和 agent-team-start；原生 Goal 再次返回blocked。control sync 原编号均already-received，没有重新领取或建立协调者。原生快照显示F1审查/集成worker均completed；以现账本已完成释放为准，不按旧worker摘要重复释放。

沿原会话2212接续849检查，组件、Native/Runtime Apps已运行通过，Host套件在途；没有重启健康检查。真实只读刷新PR21/22/23并顺序pr-record，三次exit0，原integration_ids保持；全部open/draft且head分别f0fcfc26、c84b59a4、5ebe8e97，base仍b83a32df，user_disabled/ci_passed=false。原始证据及登记位于`/private/tmp/espocket-engine-resume-pr{21,22,23}-{identity,record}.json`。配置仍ACTIVE15分钟且指向原聊天；当前恢复核对不提升为after-turn验收。


## 04:46 UTC 完整组合终态

原会话2212返回exit0，849 immutable check=`passed`，精确source3e3314e/tree c3a4f1cbee313c1deda412a5197bf8b58f6fc56f；record SHA256 `16720d4fc4878fade06d021ec417ebcfe3287e20f679af3e1d0be6aec7c8da3f`。四条命令全部0且无error/timed_out/cleanup_unknown：真实Host工具前检、锁定依赖准备、原封不动的`scripts/check.py`、同工具后检。原JSON与退出码保存在`/private/tmp/espocket-engine-native-ninja-unified-check.{json,exit-code}`，JSON SHA256 `378116136c20acc5b8c2ee1b252dd44b927155bc8803fa0f25f6b83529512d0f`；已逐一核对canonical record及四份原日志哈希。辅助汇总脚本首次误把commands argv列表当result对象，解析exit1；修正后只读核验通过，这不改变原检查exit0。

统一门禁：Markdown626；backend548；组件与Native/Runtime Apps全部通过，原组件skip共2；最终Host370（2577.193秒、原skip6），All host checks passed。原统一命令03:49:04–04:46:33 UTC，3449秒，无超时。完整门禁中的真实Product Assembly完成886步骤、12命令均exit0/waited；Settings enforcement14命令及Weather hook通过。它们仍是Host证据，不是production/目标设备验收。

9632 Host operation由原后端自动released，终态04:46:34 UTC；snapshot按原生命周期retained，分配字节1,019,088,896，原因modified/untracked/unknown ignored content。资源释放与物理留存分别记录，未直接删除或重复无变化清理。设备2b02 UNKNOWN仍保留。F1的当前组合门槛已完成；review execution契约缺口、真实Stop信任/调用、after-turn恢复及原票其余边界仍未提升为通过。

恢复期间新增的10规则实际字节/commit核对保存在`/private/tmp/espocket-engine-resume-rules-proof.json`，全部匹配同policy；本记录Markdown检查最近exit0/797文件，最终写入后继续复验。第二次在途原finish gate为`/private/tmp/espocket-engine-resume-finish-inflight.{json,exit-code}`，原exit3，48动作，已实际接续其follow_check至上述终态，未将gate输出当完成。


## 固定机制批次 PR24 交付

本次发布权限按040/08现行ready实施授权、WF-ENGINE-LIVE-20261110-01范围及实际加载coordinator“已获执行授权交付包括推送批次并自动创建/更新PR”执行，未借用用户先前三个固定head的单独许可。完整组合与审查齐备后，仅推送精确3e3314e至新feature/workflow-engine-develop-live-20261110，git push exit0，无force或develop/main写入。受保护原REST入口核对固定base b83a32df与head3e3314e后创建[draft PR24](https://github.com/JiyuShao/ESPocket-Private/pull/24)，exit0；46机制/文档文件、无firmware变更，production固件构建不适用本批次源码交付，设备验收不随之通过。

PR24已attach当前聊天，并通过真实前后身份observe和原pr-record（exit0）关联integration-c522d05cb58d42c8b96685c70ae02e20；证据`/private/tmp/espocket-engine-live-{draft-pr,pr24-identity,pr24-record}.json`，本地审阅说明`/private/tmp/espocket-engine-f1-successor-pr-body.md`含原票、完整检查与失败诊断、限制和回退。保持draft、user_disabled/ci_passed=false及用户merge边界；尚未取得真实Stop信任/调用、after-turn15分钟恢复与30分钟TL监督，不将PR等同原票完成。两个review观察的终态契约缺口仍需原040后继，已完成的worker不重派。


## PR后出口与待验边界

PR24后的原finish gate保留为`/private/tmp/espocket-engine-pr24-finish.{json,exit-code}`，原exit3/action_required，共47动作。相较在途gate，849的follow_check与Host follow_operation已消失、register_pr_delivery已由真实PR/登记完成；本批接为reconcile_acceptance及mark_pr_ready。已实际对原票逐项核对：当前组合门槛成立；after-turn15分钟、30分钟TL监督、精确信任/真实Stop调用仍待原生事件与宿主证据，review执行终态契约仍有明确040后继，因此不关闭票或把全图写成WAITING_FOR_EVENT。当前REST入口github_api.py显式拒绝draft状态转换（unsupported），不把CI停用结果等同readiness完成；PR24保持draft供独立审阅。

原全图还保留20个组合检查、14个失败后继、其他验收、Weather集成/终态交付、设备UNKNOWN核对和旧PR21–23 readiness；本次activation按明确验收边界不要求完成所有业务票，但这些义务没有取消或虚报完成。PR21–23已于本次交付前再次真实刷新/顺序登记（各exit0）；没有因单票外部等待释放设备或改写旧不可变记录。当前无健康Host worker/check遗留，设备UNKNOWN仍占用。后续在同owner/gen2和实际3e规则恢复，先收真实after-turn/Stop/监督证据并继续原前沿；无需重跑通过的849或重建PR24。宿主未来唤醒尚未被本次在途heartbeat证明。


## 04:56 UTC 首次真实 after-turn 恢复

原生read_thread核对前回合01a1c31f-32a1-7081-9a3d-e6ad6e9bc5c1已completed（04:55:22 UTC）；其后04:56:08.321原espocket-orchestrator heartbeat进入新回合01a1c3d0-4385-7b42-b8ca-9462e6886078，无人工继续消息。新回合实际cwd为live执行目录，Engine identity仍精确3e3314e、owner codex-01a153ef/gen2、policy62d58000；10规则字节与固定commit逐一匹配。已实际运行control sync和资源核对，未新建Owner/Goal/协调者；唯一active operation仍为设备2b02 UNKNOWN。原生Goal再次真实返回blocked，没有伪称active。

当前原生read_thread原始envelope保存`/private/tmp/espocket-engine-afterturn-0456-native.json`，SHA256 `204c563560e5c52128d311c7e81f9ea26b7d05eed03886d7cc14cd695e5cb8ad`；previous/current元数据投影单列`/private/tmp/espocket-engine-afterturn-0456-proof.json`，明确不是control.observe原生envelope。identity/sync/status为同前缀独立JSON。此证据确认一次真实回合后恢复，配置15分钟与本次实际结束后46秒触发分开报告，不把这一次事件提升为准确间隔或持续可用性保证。

真实Stop仍未通过：主journal supervision的stop-invocation/stop-hook最新仍为2026-11-01 08:51:59、turn01a1964d-01fa-7ff3-92a4-38a8189a9f11；没有为本次已结束回合伪造手动Stop事件。TL原生read_thread再次返回ephemeral threads do not support thread/turns/list，30分钟独立监督证据继续pending，等待宿主提供可读原生结果；未把聊天标题/配置当监督完成。两个已完成review的观察终态仍受原契约限制，公共证据接口变更需原040明确后继设计，不能无声扩大result API。既有PR24/check849不重建、不无变化重跑，设备不打开/释放。


本次进一步保存read_thread返回的两回合原始snapshot（工具请求maxOutputCharsPerItem120，保留其返回截断标记，未自行改写turn/items），文件`/private/tmp/espocket-engine-afterturn-0456-full-native.json`、SHA256 `9f436d40489bf48941e26a2eb6b404cdedca8089122091cc79144bf108ac85d6`；通过原control observe登记上一已结束回合，exit0、recovery state=healthy/failures0。它是原后端恢复观察，不能改变原生Goal blocked。最初metadata projection不被冒用为该登记证据。四份原PR身份再次只读刷新并顺序pr-record，各exit0，head/draft不变，CI仍user_disabled/false。

配置保存证据`/private/tmp/espocket-engine-afterturn-0456-config.json`核对原automation仍ACTIVE、15分钟、原thread，原toml SHA256 fd0b02f3093286810bc59491495472e3e5a2d87ffd7fd758a7c9c8890cd550d8。TL读取原始错误另存`/private/tmp/espocket-engine-afterturn-0456-tl-read-error.json`。记录更新后重跑Markdown，再运行同原后端finish并保留原退出码；新after-turn证据只收敛本批验收一部分，不能抹去原47个后继或将其变成完成。


## 05:11 UTC 后继证据缺失诊断与修复准入

实际执行仍为live checkout的3e3314e，owner/gen2及10规则未漂移；原生Goal真实blocked。尝试将Weather旧组合095a766经当前通过849接续时，原reconcile-successor退出1，错误为Predecessor already has an explicit successor；未产生新后继，不重复登记。检查原successor-f1a5383d7bf8445bab70d2da76936b4d确认原Weather映射有效，目标67f972与交付aead7c均已在当前谱系，不能重复集成已合入源码。

根因是8份历史作者原生证据的临时原文件缺失，10条旧后继回执因此无法重新验证作者身份；当前successor_edges按既有全局fail-closed契约返回空映射，使有效Weather边也被隐藏。对1183份持久native JSON作精确哈希搜索，无字节相同备份。原始诊断与搜索结果已额外保留在主journal artifacts/native-proof-loss-20261110并附SHA256 manifest；没有修改、删除或补填旧不可变记录。恢复旧证据须找回匹配固定哈希的原始字节，或经明确授权设计新的恢复契约；不把重读的新快照冒充原证据，也不静默改成局部放行政策。

在040/08现有机制修复范围准入前瞻修复：新绑定的原生证据按原始字节持久保存，保留原身份、哈希、同事务回滚与后继验证门槛。独立worktree为040-native-evidence-retention/ESPocket，固定基线3e3314e，feature/040-native-evidence-retention-20261110。首次窄claim-051e32e已在未编辑、clean、无子进程且原生执行受控中断后cancelled；因为Engine外层事务亦须清理新artifact，将workflow_engine.py加入必要共享模块范围后，以原入口重新原子准入claim-cc1560e4d09b41c0858d9dbebff6bc44并真实bind running，均exit0。worker原生thread01a1c3e8-5e49-7533-8bb0-c26c6a6ed9d4，新turn01a1c3ea-8dc2-7243-aba2-03443f14af7f，实际命令cwd/HEAD/branch核对完成；原始绑定envelope直接保留journal artifacts/native-retention-20261110-expanded-bind.json。

此次修复仅防止未来新证据再次随临时目录消失，不宣称恢复8份旧证据或解除10条旧回执。开发需先红后绿回归、完整backend、固定提交、独立review与当前组合检查；PR24及当前849通过版本保持原样/draft，云CI仍user_disabled/ci_passed=false，设备2b02 UNKNOWN不打开也不释放。

扩大只读恢复搜索覆盖/private/tmp和主journal全部非symlink JSON（单文件上限5MB，读取阶段45秒边界；连同文件枚举总55秒），实际读取47,102文件/2,059,306,510字节，另94,518项因时间/大小等限制跳过，仍无匹配8个固定哈希。未声称穷尽全盘；详细边界及结果保留artifacts/native-proof-loss-20261110/expanded-recovery-search.json。

在途出口首次参数位置错误产生原exit2（未写状态），原输出保留/private/tmp/espocket-wake-0511-finish-inflight.{json,exit-code}；纠正为plan子命令后的owner/generation后，原finish返回exit3/action_required，共48动作。新增worker原生证据需要随回合刷新；旧组合/失败后继受上述原始证据缺失门禁影响。4份PR新鲜身份随后均真实刷新、顺序pr-record exit0，原head/draft不变，CI继续user_disabled/false。实际开发回归已先红后绿，首轮Engine16测试通过；完整backend在途尚有失败，保留原日志并接续诊断，未提升交付。

PR24同base/head的受保护说明更新已exit0，新增历史原生证据缺失与前瞻修复尚未包含的限制，并将after-turn更新为一次真实恢复、其余Stop/TL持续验收仍pending；没有更新源head或解除draft。原始回执/private/tmp/espocket-engine-pr24-runtime-limit-update.json。开发checkpoint dba68834c6902204d45a7107bd4b8bd4831d95e5仅3个源码/测试文件，尚非通过交付；完整sandbox backend遇进程查询权限失败，保留原失败后沿受控提权复验，文档经固定依赖准备626通过。独立固定review开始准备，不等待heartbeat。

作者dba688原生回合完成，无剩余runner；提升权限后的完整backend553/434.124秒exit0，5项新增回归且原15项Engine测试未删除，准备后Markdown626通过。提交登记时原deliver拒绝inactive/fenced/stale，原因经现账本核对为suspended：作者心跳已发现assigned票据0847与primary票据进度记录差异。差异仅既有现场记录、PR24及after-turn进度8行，未改Scope/Acceptance；这是本次准入未先固定最新活动票据上下文的失误，不绕过安全门禁或声称已交付。原delivered释放也被正确拒绝。已确认原生终态与无进程后cancelled原claim，dba688及全部检查证据保留；补充磁盘operation78ace已安全释放，物理依赖约930MiB留存，下一次声明1536MiB。

恢复采用普通版本化上下文闭包：从已验3e准备独立目录，固定当前08活动票据及其现场记录为新的文档基线，再以同范围原补丁重新准入。不修改heartbeat/交付授权门槛，不扩张历史provenance恢复接口；新实际交付仍经独立检查。已准备review在作者领取期间被同票并行门禁拒绝，尚未产生review claim/worker；后继需对新固定版本重新创建manifest。
