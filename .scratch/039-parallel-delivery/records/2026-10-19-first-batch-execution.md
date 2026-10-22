# 首批两票执行现场

## 恢复与基线

2026-10-19，核对旧聊天 idle／interrupted，当前原生 Agent 起初仅主 Agent；本地没有活动 claim、operation、batch、build 或 device。检查进程后确认没有业务构建或串口执行者遗留。按协议将协调者转移至 `codex-01a153ef`、generation 2，保留全部历史；授权 035 与 019 仅供既定两票领取。

原 checkout 保持 `feature/mario-assistant-integration-20261019`、`f9546491e2f932138e43126d3109a3c2f527b07f`，现有未提交内容完整保存在本地快照 `9ed820e3b26a26b26c4f2fc0c3c7545b3b53194d`、`feature/baseline-first-batch-20261019`；快照前后 status 一致。快照仅用于恢复，不作为本批 PR 祖先。

当前 checkout 与 `origin/main` 相差 12 个提交、288 个文件；两张票的主要实现文件在远端 main 已存在。本批改从 `956f3285a005c9463141f666ac73e2ed3000441e` 创建隔离任务分支，PR 不捎带无关历史。当前主 checkout 的原票和领域规则继续作为权威输入。

## 活动任务

| 原票 | 原生子 Agent | 独立 worktree | 分支 | 唯一写入范围 |
|---|---|---|---|---|
| [035/03](../../035-035-product-settings-app/issues/03-settings-long-text-layout.md) | `settings_layout` | `/private/tmp/espocket-loop-20261019-settings` | `feature/035-03-settings-layout` | `firmware/components/espocket_settings` |
| [019/06](../../019-system-shell-remediation/issues/06-design-status-validity-and-presentation.md) | `system_status` | `/private/tmp/espocket-loop-20261019-status` | `feature/019-06-system-status` | `firmware/components/shell_circular` |

两条开发线已先领取后分派，模型继承父会话，推理显式 `medium`。项目并发上限按 3 计入主 Agent；开发线最多 2，完整构建与集成写入各 1。每条开发线声明 CPU 1、内存 1536 MB、磁盘 1024 MB。原票在活动领取期间保持不变，避免原票 hash 漂移；阶段结果由不可变交付及本记录承接，释放领取后回填。

## PR 与设备边界

本轮实时读取 GitHub PR 列表为空，`allow_auto_merge` 仍为 false；main protection API 仍返回 HTTP 403，要求 Pro 或公开仓库。保持私有仓库，先完成离线交付、独立复验、组合构建和可提交的 PR，远端强制门槛缺失时保留 PR 并暂停。当前还没有 PR／构建候选，不计作端到端跑通。

原生 GitHub connector 对本私有仓库返回 404；现有项目 API 凭据只读访问成功。后续 PR 操作可使用同一项目已授权访问方式，凭据不写入任务包、日志或 records。

本轮无设备安排，不领取、刷写或占用设备；真机与物理条件保持未完成。

## 固定交付与首次独立复验

两位开发者已完成并退出，工作树干净；协调者核对无自有测试／构建／串口进程后登记不可变交付并释放开发领取：Settings `5aa9e821b7c68ffcf1eaa25376e6dfd1a882e064`（4 文件），Status `499a4924f5d67185aab41a0d7ddf40c251317b56`（10 文件）。Owner 定向分别为 4／38 项通过；各自统一检查因独立 checkout 缺 Board Manager 生成目录的两处 Markdown 链接失败，不能记 PASS。3 项既有 skip 保留。

协调者为固定 Settings 交付运行全新 detached snapshot 统一复验，复制真实锁定组件与 Board Manager 生成输入，和作者的工作目录分离。另由独立 reviewer 复查两个精确 diff、原票、实际 LVGL 几何及状态边界。

Status 首次独立复验发现 P2：JSON percentage `100.5` 在真实 BatteryIface State 解码到 `uint8_t` 时截断成 `100`，`75.5` 截断为 `75`；范围检查在有损解码后，因此把无效值显示为有效百分比。复现日志 `/private/tmp/espocket-first-batch-review/battery-boundaries.log`。该固定交付尚未接受，退回原 Owner 校验原始数值类型／范围并加真实路径回归。Settings 定向与 LVGL 几何复验通过，仍等待统一检查与完整构建。

本批集成分支已从重新 fetch 的 `origin/main` `956f3285a005c9463141f666ac73e2ed3000441e` 创建为 `feature/integration-first-batch-20261019`，worktree 为 `/private/tmp/espocket-loop-20261019-integration`。暂未组合未接受版本。

## 修复后固定复验与串行集成

Settings 全新独立快照检查 `check-be28d98b0acc4bfcb93b2d42d01c8b55` 退出 0，统一检查通过；已独立接受并通过受管集成合入专用分支，保留原提交身份。协调者另固定四个必要文档变更：仅同步 SCA-001/002 与状态采样段；把两处指向 ignored Board Manager 生成目录的链接改为 tracked 配置步骤，保证干净 Host CI 不依赖本机生成目录。

Status P2 修复为 `531f3e51349c5f3179ba612001200785e5cdb751`，保留 `499a492` 祖先。新增真实生产路径矩阵先红后绿，原始 percentage 在解码前严格核对整数类型与 0..100 范围。作者统一日志有 `All host checks passed`，但外层 time 的 sysctl 计时失败使观测退出为 1；保守记录失败，不据此接受，转全新固定快照独立复验。

原 P2 修复交付记录持有 499→531 差异。为完整审核 956→531 的累计 10 文件范围，另从原共同基线创建 `feature/019-06-status-reviewed`，先领取再快进同一 531 提交并交付；没有重写作者历史，也没有接受旧拒绝版本。累计交付 `delivery-e771a6d304324ac58816c2306b56f083` 正在独立统一检查。首次快照创建因 Git 元数据 sandbox 权限失败，原尝试保留；获自动审批后创建新快照，实际运行检查。

Status 累计独立检查 `check-d56f736442134468a0504219e440c5c9` 退出 0 后接受，并通过唯一受管集成写入合入。最终组合暂固定 `d582e1c97e8c5641ed42d27050fc146dea784f08`；集成 worktree tracked/untracked clean。两张原票回填 ready-for-human，保留新候选设备与物理条件，版本化证据及统一真机清单见 [首批离线记录](../../035-035-product-settings-app/records/2026-10-19-first-batch-offline.md)。

释放集成写入后，新独立快照运行 `python3 scripts/check.py --diagrams`，仅复制真实锁定组件、不复制 Board Manager 生成目录；同时由原独立 reviewer 复核最终 P2 修正及协调者文档差异，共用两个执行预算。最终组合检查与全新 production 构建仍待实际结果，不预先计通过。

## 最终 Spec 复验退回：bitmap 未知电量

独立 reviewer 重新判定普通 bitmap Watch Face 为未完成的 Spec 缺口：未知 Battery/BatteryLevel 的 frame 为 nullopt、节点被隐藏；当时间有效且无 notice 时反馈为空，因此没有 ?。先前仅列视觉限制的判断过宽，撤回整体验收及原票电量复合条件勾选。P2 小数校验修正仍有效，旧实现与统一检查历史不删。d582e1c 的组合检查可完成，但不能冻结为最终候选。原 Owner 将在本票既有范围复用反馈 label 补齐未知／恢复／notice优先；不新增页面、缓存或glyph资产。

旧组合 `d582e1c` 的 CI 式统一 `--diagrams` 检查 `check-edd1b7832c634a889c33ef7649174fdb` 退出 0，证明 Host 检查无需 ignored Board Manager 目录；该通过不能覆盖发现的 bitmap Spec 缺口，未冻结、未构建、未发布。

bitmap 修正已固定为 `282ab1aafc9b7c5e3a0f4b6cdcbd77e41ca86f19`，原 Owner 沿用 medium 和独立范围，不改历史提交；真实 poll 回归对旧代码负控失败，修复后通过。复用现有反馈显示未知电量和时间，保留错误/notice优先；统一检查和独立 reviewer 正在并行执行。

bitmap 作者统一检查真实退出 0，独立 reviewer 固定源与 parent 负控通过，报告 SHA256 `ab6adaa998dbeb8a52e786031df2ac75ba9ad969f6bcc26c3aedf064cfbf336e`。登记元数据时出现两次准入失败：空 limitations，以及 declared Python 命令被 env wrapper 包装导致精确 argv 不匹配；实际检查和源不变，正规化字段并保留 observed_wrapper_argv、真实环境与退出码。协调者误在登记成功前释放领取，已明确纠正：从现有 531 交付分支重新领取、快进同一 282 提交，成功登记 `delivery-c9f505593d0141a681c5ef53e625e26d` 后再释放，保留失败与旧领取历史。

尝试仅登记定向独立检查被任务包的完整统一入口门槛拒绝，未跳过门槛；转完整新快照 `python3 scripts/check.py`。原 reviewer 已做的实际定向/负控证据仍保留，最终组合另重跑统一 `--diagrams`。

最终 bitmap 交付的完整新快照检查 `check-3a2ce73205c045d88b4ddc65d2799bf2` 退出 0 后接受，通过受管唯一写入串行合入。最终组合为 `a1df5de29511b313797aee6cbd96d4f860362a29`，tracked/untracked clean，旧提交身份与失败均保留；两票重新回填 ready-for-human。该版本开始全新独立快照统一 `--diagrams`，通过后才冻结并运行 production 构建。

既有 skips 的适用判断：1 项 registry Settings override 因改用产品 Owner 而不适用；2 项依赖 littlefs-python 的既有 App 更新／迁移测试在普通 Host Python 环境跳过。本批没有修改迁移实现或持久化 schema，fresh filesystem 只作构建产物，设备迁移仍需备份和统一验收，不把 skip 记 PASS。

## 最终组合与冻结

`a1df5de29511b313797aee6cbd96d4f860362a29` 全新组合检查 `check-18b270005f6a432d9f2fccf9856814ce` 完整 `python3 scripts/check.py --diagrams` 退出 0。已冻结 `batch-eddea4d910024985942d70493c236d1e`，映射 Settings、Status 累计原始校验、bitmap 修正三份已接受交付到两张原票。冻结实际 sdkconfig、锁文件、分区、defaults、Board Manager 输入及466 profile；设备数据迁移和回退前置分别列出。

production 构建已在从未存在的新目录 `/private/tmp/espocket-production-first-batch-20261019-a1df5de` 启动，ESP-IDF 6.0.1，Ninja 限 2，完整构建槽位 1。没有复用旧 firmware/build，不操作设备；待真实构建结果、资源和 manifest 后再发布 PR。

## 构建失败与范围阻塞（等待用户）

全新 production attempt `build-0fdb3d3944874baca45d5b12d372fc93` 退出 1，准备阶段抛出 `Audio dependency constraints overlap production`，尚未编译，无候选 manifest，不记构建通过。日志 SHA256 `f0af3ddbd09560a463647f233c30b55854089e0d3bc6dcb50d80de011e448340`。执行与子进程已结束，build operation 自动释放，没有设备占用；冻结与旧失败记录不改写。

定位：远端基线构建脚本在 stage 和 verify_registry_lock 两处将交集直接判为错误。真实锁文件和补充依赖交集为 11 项，逐项版本/hash 完全一致，无冲突。主 checkout 既有 `54ed61c` 中已有幂等合并修正及两项回归，但该提交还含无关产品／补丁变更，不能整批导入。本轮不扩大两票范围，也不通过删除约束、改锁文件、跳过验证或更换未冻结脚本冒充构建通过。

已准备可审阅的最小补丁 `/private/tmp/espocket-first-batch-build-blocker/proposed-build-prerequisite.patch`，只涉及 `scripts/firmware/build_patched_firmware.py` 与 `firmware/test/host/test_patched_firmware_stage.py`。临时内存导入真实 verifier：相同锁输入在旧代码明确触发原错误；提案接受同一身份，版本或hash不同分别拒绝。结果 `/private/tmp/espocket-first-batch-build-blocker/diagnosis.json`。提案未应用到冻结集成分支，也不作为固件构建结果。

需要用户将这一个构建前置修复纳入本批后，重新领取范围、独立复验、最终组合统一检查、重新冻结并在新 workspace 构建，再按门槛推送并创建同批 PR。当前 production 必需门槛未满足，因此尚未推送本批分支、未创建 PR，main 未变。GitHub 强制保护仍为403／main未protected，未来PR也不能在现套餐条件下自动合并。统一真机清单已备齐，两票未关闭。

按本轮“新增范围或需用户输入且无法继续时暂停”的停止条件，暂停 `espocket-loop`，保留全部工作树、固定提交、证据和提案。

## 2026-10-20 用户确认后继续

用户明确确认把最小两文件构建前置修复纳入本批，恢复 heartbeat 并补充授权边界。现场核对所有原生子 Agent completed，账本无活动 claim/operation/device，无旧构建或串口进程，协调者仍为 codex-01a153ef generation 2，无需接管。原主工作区未提交内容保留。

受管唯一集成领取下应用已审阅补丁，固定 `39d09bb87edf410596fbb19768e63b727c552807`：仅构建脚本、对应测试和批次记录三文件。Owner test_patched_firmware_stage.py 退出 0，Markdown 与 diff检查通过。没有导入主checkout其余12提交、依赖或patch_set变更。释放写入后，原reviewer独立定向/负控与全新快照组合 `--diagrams` 并行，均不占设备。


## 2026-10-20 构建前置独立复验

用户确认的最小两文件修复已固定于 `39d09bb87edf410596fbb19768e63b727c552807`。独立 reviewer 从精确版本导出快照，34 项测试通过；真实锁输入含 11 个相同身份交集，合并为 79 项，stage 与 registry verifier 均接受相同版本/hash，拒绝版本或 hash 差异。替换回旧实现的负控在两条调用路径重现原错误。锁输入未修改，无依赖升级，无设备操作。

报告 `/private/tmp/espocket-first-batch-review/build-fix-review-20261020.md`，SHA256 `6bdba1013d8aefe3fa7fabc4d92dfecbdf7107d5e28e9cc21c1a34e412239caa`；review operation 已确认停止并释放。最终组合的全新 `--diagrams` 检查仍在运行，尚未形成新的构建成功结论。

组合 `39d09bb` 的全新独立统一检查 `check-fa1a97a1e89246589157568a34e1c362` 实际退出 0；其中 Host 235 项通过（2 skips），另一个既有组件 skip，共 3 项跳过保持限制。统一日志 SHA256 `3ba7c4f354bee304791786d9bbc9df437ca059504cbdc1ad79b65a63b5b86523`。冻结 `batch-ebc4d4956fff4713af34f595163a9658`，明确 16MB 输入 board 配置由 production builder 转为 32MB / partitions_32m.csv；候选实际配置和预算另待构建产物核对。新构建 attempt `build-bf336b7a745d44acbfeb8a2dddbe6cff`，workspace `/private/tmp/espocket-production-first-batch-20261020-39d09bb`。

### 后续构建失败与板卡输入修正

`build-bf336b7a745d44acbfeb8a2dddbe6cff` 已通过原锁身份冲突处，但 reconfigure 失败（退出 2）：缺 `BROOKESIA_HAL_ADAPTOR_AUDIO_ENABLE_PROCESSOR_IMPL`，无候选、未进入编译。日志报告该 symbol 的条件依赖来自 av_processor/media_lib_sal。对原始输入、prepared 输入和失败后生成配置做确定性比对：11 项已生成 board defaults 要求开启的外设/设备支持，原输入全部关闭，stage 原样保留；Kconfig 声明确实存在，排除组件声明缺失。此前称输入为已配置板卡过于宽泛，本次更正。

在唯一配置写入占用内，保存输入基线后调用原锁定 BoardManager 官方生成器重生成相同 waveshare/esp32_s3_touch_amoled_1_75c。差异仅现有板卡支持开关，定向输入 probe 从退出 1 变为 0，tracked clean、源码 head 仍为 `39d09bb`。原失败 workspace/日志全部保留；不手填组件配置、改依赖或跳过验证。独立只读输入复验与新冻结/全新重建分别记录，不覆盖失败。

输入独立复验发现官方重生成会覆盖原输入两处 `bclk_div=8`；因此未直接使用整套新输出，而从原冻结恢复全部 13 个 generated 文件，仅保留官方修正后的 sdkconfig。最终 20 项冻结输入中 19 项 byte-identical，仅 sdkconfig 9 项 n→y、2 项新增 y，共 11 项现有同板支持，与原 board defaults 一致。报告 `/private/tmp/espocket-first-batch-review/board-input-review-20261020.md`，SHA256 `f6ee1f513f6485ed873a94c8072f0216cb99c37bd3640e738e2eff558729b503`。reviewer 未宣称构建通过，已退出并释放。最终新冻结 `batch-d64790f4a84642e3923badc510c0b1ef` 开始全新 workspace `/private/tmp/espocket-production-first-batch-20261020-board-fixed` 构建；中间冻结未构建，不取代失败历史。

`build-c5f29259c2804fbcbab49b567c91c633` 在 staging 前因 source inventory 校验失败，无候选。原因是本次官方生成器运行未禁用 Python bytecode，原锁定 BoardManager 目录新增 55 个 `.pyc`；确定性清单比对证明无源文件删除或修改。全部新增缓存已移至 `/private/tmp/espocket-board-generator-cache-quarantine-20261020`，路径/hash 清单 `.agent-runtime/first-batch/cache-quarantine.json` 保留；重新核对每个 production 补丁的原始 component inventory 均与锁定 manifest 精确相同。未放宽校验。使用相同最终冻结在新 workspace `/private/tmp/espocket-production-first-batch-20261020-clean-input` 重建，失败不覆盖。

### 内置资源基线缺项与最小提案（待确认）

`build-afd8a8dd9f9d4e9bbe9078df5be8130a` 已通过原 Kconfig 阶段，随后原资源完整性检查失败：Chat 缺 `res/images/icon/chat.png`；本 attempt 仍未编译，无候选、无 PR。日志 SHA256 `6cfd435c0e07654fc785a15877e0c62d0846b112459410867b555b8daa33b026`。全量枚举原 checker 消费的资源索引，共缺 Settings 9 张与 Chat 2 张，合计 11287 bytes。远端基线及集成 head 均未跟踪这些图片；主工作区中既有图片与本地历史 `350e762` 的 blob 一致，`git check-ignore -v` 指向 `.gitignore` 的 `Icon` 规则。

已准备可审阅提案 `/private/tmp/espocket-build-assets-proposal-20261020/missing-builtin-icons.patch`，仅新增上述 11 张既有图标，逐文件路径/bytes/SHA 与源 blob 在同目录 manifest.json；未应用到集成分支，未导入其他历史。隔离提案用原未修改资源 checker 实测 3 Runtime App、Settings、Store、8 Native App 全部通过；该结果不是 production 或设备通过。用户原授权仅两票及两文件构建前置，新增资源提案已交 Matt 确认，待独立复验。

提案独立复验通过：精确缺项 11 张、11287 bytes；proposal/二进制 patch 解出/历史 blob/主工作区四方一致，尺寸匹配现有资源索引（refresh 为 36，其余 42）；原 checker 实际 CLI 对全部 13 个根目录退出 0。独立报告 `/private/tmp/espocket-first-batch-review/asset-proposal-review-20261020.md`，SHA256 `30433c7604bf82774d333caf78dee34dd366f212f8cc4903f04ef7405bfea035`。reviewer 自有进程已退出并释放；构建子进程已核对停止，无设备操作。用户确认问题已发出，尚未答复，不把等待视为同意。按原授权暂停 heartbeat，待纳入此最小提案后才改变 head、重做组合检查/冻结/构建和同批 PR。当前仍无候选、无 PR，main 保持 `956f3285a005c9463141f666ac73e2ed3000441e`；另有远端强制保护需 Pro 的独立合并阻塞。

## 2026-10-20 图标授权后恢复

用户明确回复“确认纳入，继续构建和 PR”。领取后将已审阅 11 张图片及原批次记录固定为 `9736531b83a16d3ac4c3de81330b8552ae2fe4fd`，parent 为 `39d09bb`；每张图标 SHA 再核对提案一致，tracked clean。原领取确认停止并释放，heartbeat 恢复且补充此授权，不重复派工。新版本独立固定提交复验及全新组合统一 `--diagrams` 已启动；未使用旧 head 绿灯替代。

新固定资产提交独立复验通过，报告 `/private/tmp/espocket-first-batch-review/asset-fixed-review-20261020.md`，SHA256 `3540706b504f912cd7f2bc4ac51cc424de7fd73b979e18070dec5176e756016a`。真实 diff 为 11 张图片与原批次记录六行；从新 SHA 提取的原 checker 对全部 13 roots 实际退出 0，原提案/历史/固定 blob 身份一致。reviewer 进程已退出，operation 已释放，组合 check 仍运行。

新固定组合 `9736531` 的独立全新统一 `--diagrams` 检查 `check-b6d61c1d49344269a61bfe66f0903c2b` 退出 0，日志 SHA256 `787b8da3bc077ab4f411b3d02538bc380d90530e4f711384ad971dcfaf1202b6`；Host 235 项含 2 skips，另既有组件 1 skip 不提升。新冻结 `batch-110b58f75e19491ab93c653bf565ec25`，全新 production workspace `/private/tmp/espocket-production-first-batch-20261020-assets` 已启动。

### 图标补齐后的生产锁门槛（新增范围待确认）

`build-8b73a004d26d496c81bf528914d47be3` 在新 workspace 完成原资源检查和 CMake 配置，之后 registry lock 校验拒绝唯一漂移 `espressif/esp_codec_dev`，尚未完整编译、无候选或 PR。日志 SHA256 `1e9f84a1bb3d68aeeea9386af3a85db83af4bec65ab89594ad4dc5fd6ef3cadb`。原锁及 supplemental audio identities 未包含这一依赖；锁定 BoardManager 的现有 manifest 在 `ESP_BOARD_DEV_AUDIO_CODEC_SUPPORT` 开启时要求 `~1.5`，真实生成锁选择 1.5.11 / `df70f10af8d7b922add7b9d07372c9c97ab356e58d72b7a892050227c2d44348`，与本机已有历史 `54ed61c` 的补锁身份相同。

最小单文件提案 `/private/tmp/espocket-codec-lock-proposal-20261020/codec-lock.patch` 只为现有板卡依赖加入该精确版本/hash；未应用集成。真实 `verify_registry_lock` 对原输入拒绝、对提案通过，提案版本或 hash 任一改变仍拒绝，未放宽校验。用户原授权不包含新增依赖锁项，已明确提问纳入范围，待独立复验与用户答复。原软件交付、图标补齐和新组合检查均完成；完整 production、PR、设备仍分别未完成。

补锁提案独立复验通过，报告 `/private/tmp/espocket-first-batch-review/codec-lock-proposal-review-20261020.md`，SHA256 `6dcce4def5f829e38d94903d0652b9910ccbcdc65b9a0aa53c79f1e19dc22954`。精确身份与完整历史 `54ed61ca3534ee30f52920af5fb89f068e74c752`、原 primary、实际生成锁、组件 manifest/.component_hash 一致，CHECKSUMS 的 93 文件均验证。独立快照实际 validator 基线仅此 drift 红→提案绿，版本/hash单改均拒绝；真实 pin 函数精确 1.5.11、require:no、direct 更新及幂等通过。提案未应用或提交，无构建/设备结论。review operation 已释放，production 子进程也已核对停止；按原票范围待 Matt 确认时暂停 heartbeat，不能把无答复视为授权。

## 2026-10-20 codec 授权后恢复

用户明确确认纳入单文件精确 codec 锁并继续。独立集成领取后应用已复验补丁，固定 `467d06ddeee32caf2ec649fa518f1be1eeb5800b`（parent `9736531`），实际仅精确 pin 与原批次说明，tracked clean；领取已确认停止释放。heartbeat 恢复并加入此授权。固定提交独立复验、最终新组合 `--diagrams` 已启动，不借用旧head绿灯。

固定 codec commit 独立复验通过，报告 `/private/tmp/espocket-first-batch-review/codec-fixed-review-20261020.md`，SHA256 `a8cf0c47fc8dee5d13fb2c84413dad45f32cee752b7304bddfb9f66d4eb9a769`。仅 pin 四行与批次说明四行；真实 validator/pin 幂等及负控均符合预期，reviewer 无后台进程，operation 释放；新组合检查继续。

最终源码 `467d06d` 组合检查 `check-35c6f6a7494e43e09bba0aa953d3cbba` 退出 0，日志 SHA256 `ed5e035993733466d2f1ae8dab63df2aa04f184bac09025cb8b466442053bf8c`；冻结 `batch-4ee51e70a5c843a48d7fd31e6e81be3f`。构建 `build-d36a65d109e94009a00f9522051d50ae` 已通过资源/CMake/registry精确锁，随后 HID 配置校验失败：`CONFIG_BT_NIMBLE_MEM_ALLOC_MODE_EXTERNAL` 未生效。生成 sdkconfig 的 SPIRAM 关闭，故 external choice 隐藏并选internal，根因原板卡输入只修复了11支持开关，仍未应用该板PSRAM/显示/音频等完整defaults。

保存当前输入基线后，在忽略的独立集成 sdkconfig 应用原同板 board_manager.defaults 的76已有选项，源码及generated输入不变，production builder继续覆盖其既有产品策略；独立只读输入核对后重新冻结/全新构建。此前称已配置输入依然不充分，不能用检查绿灯代替生产配置门槛。失败保留，无候选或设备通过。

完整同板输入独立核验通过：76 defaults全匹配，实际52项defaults变化加4项旧choice兄弟关闭；19非sdk输入（含13generated）精确保持。报告 `/private/tmp/espocket-first-batch-review/board-full-defaults-review-20261020.md`，SHA256 `93ec96ee43b86fea01037aec9a2efbb193da1729f60d4c6a0b640a8155baaa34`。新冻结 `batch-475b378657264505b1e19ed7bf3cf3fa`，build `build-ca2a320005e643638b28e82d099ad1a1` 在全新 workspace `/private/tmp/espocket-production-first-batch-20261020-full-board` 已通过真实Kconfig/资源/registry/config验证进入编译，最终产物仍待验证。

## 2026-10-20 production 候选与 PR1

全新 build `build-ca2a320005e643638b28e82d099ad1a1` 实际退出0，候选 `/private/tmp/espocket-production-first-batch-20261020-full-board/candidate`，manifest SHA256 `452d90b7464a7e5e3e1b694ca13cb2120b5170d6a0fecb3eccbfcc227e14c092`，fingerprint `cd03af793ecb2dd3b15a5306fa86931bfa4d8379d609b4217497398e58c666d4`。head467d06d，base956f3285未变。独立核验140artifacts全部hash/size，20冻结配置/profile与输入映射、1619产品文件、stage精确变换与四类配置验证器均通过。报告 `/private/tmp/espocket-first-batch-review/candidate-review-20261020.md`，SHA256 `fc21096f5406712797c1c1ad4aa50e86e64e14cdc1bd8280c5482f53f4687d32`，reviewer进程已退出释放。

真实配置为32MB/partitions_32m，PSRAM oct80+malloc、外部Nimble与production voice。App 14576848 bytes（0xde6cd0）/14MiB，余103216bytes=0.7031%，接近满；LittleFS 17.625MiB至Flash32MiB边界。map静态DIRAM243685/341760余98075，专用IRAM16384/16384；运行时峰值仍待设备。实际flash mode dio/80MHz是QIO bool+auto detect的IDF设计，不混淆。freshFS非迁移镜像，未设备。

唯一集成写入内fetch最新origin/main仍956f3285；只推送验证head467d06d并创建 [PR1](https://github.com/JiyuShao/ESPocket-Private/pull/1)，已附加当前聊天。未写main。PR包含精确输入/候选/检查/资源/未验/回退。远端保护不可用仍是独立auto-merge阻塞。

远端Host pull_request run39363436035失败在prepare_host_dependencies.py的next()，真实lock已移除上游Settings但脚本仍无条件要求；压缩原始日志 `.agent-runtime/first-batch/host-ci-failed.zip` 保留。Firmware run39363435969仍运行。两行最小Host准备提案 `/private/tmp/espocket-host-prep-proposal-20261020/host-prep.patch` 已准备：product Settings存在时只过滤该上游项，真实原lock红→提案13原组件hash全部绿；尚未应用，新增文件范围待用户纳入及独立复验。

远端所有旧head467d06d push/PR CI最终完成且失败：Host准备StopIteration，Firmware在BoardManager后source inventory不匹配（日志未给具体文件，缓存根因仍需远端复跑裁决）。本地生产候选与远端CI事实分别记录，PR正文已更新失败链接，不合并。Host两行提案独立16场景通过，13原组件真实hash通过，非product仍要求上游Settings且其他任一缺依赖仍失败；报告 `/private/tmp/espocket-first-batch-review/host-prep-proposal-review-20261020.md`，SHA256 `8b38aaf44c746393bd2399e18645c53bf0bd62932ff2360f71a24cce2eb82d28`。固件CI增加job env PYTHONDONTWRITEBYTECODE=1的提案已另准备、不改变校验，两个CI提案合并交用户纳入（前问只Host的确认也未答）；提案未应用或提交。

固件CI环境提案独立机制验证通过：隔离原组件578-file清单运行官方generator前后精确相同，生成13文件且0pyc，原依赖未变。报告 `/private/tmp/espocket-first-batch-review/ci-bytecode-proposal-review-20261020.md`，SHA256 `f9874cff1a47148773f5bddb3d760342b8fd8b446dea87d488e4893cfe87fd90`。idf.py本身设置sys.dont_write_bytecode但该进程标志不自动继承给新Python子进程，job环境方案可覆盖子进程；仍无远端inventorydiff，不能宣称CI根因已闭环。提案未应用/提交，reviewer进程退出并释放。全部远端CI结束，无本地构建/设备/领取；等待用户纳入两CI最小提案时暂停heartbeat，保留PR1 open、本地候选、完整真机清单与保护门槛。

## 2026-10-20 CI 修复获批后恢复

用户明确确认纳入两项最小 CI 修复。唯一集成领取内固定 `b566434234ae75f524ed5d93255a319af33e0dc5`，parent `467d06d`；实际仅 Host 两行、Firmware workflow 两行及批次授权四行，tracked clean。领取已确认进程停止后释放；medium reviewer 独立复验与全新固定组合检查正在运行。heartbeat 已恢复并补充授权。旧 CI 失败保留，新的远端通过、production 候选和 main 合并均尚未宣称。

固定 CI 提交独立复验通过，报告 `/private/tmp/espocket-first-batch-review/ci-fixed-review-20261020.md`，SHA256 `1213cdfc53c500c00c957c2368bb504e56bbf614bf2a550d4c63dcb838688cd0`。真实 diff 恰3文件8行；Host16场景与固定13依赖hash、generator578清单前后不变及0pyc通过。所有 reviewer 子进程退出，operation 已释放。远端CI仍需新head执行裁决。

新固定组合 `b566434` 的统一 `--diagrams` 检查 `check-7d4b38526f7746ac999f1d167125e9f7` 退出0，日志SHA256 `b5108c4640fea8e1eba5b5c2199f80508afdffa63ef082ca6c143a6e7a06436e`；Host235项含2skips，另既有组件skip1，不提升为PASS。新冻结 `batch-9905cc55ff274794853a13ee5a0049f8`，全新production workspace `/private/tmp/espocket-production-first-batch-20261020-ci` 已启动，原成功候选保持独立。

新production `build-c0e697079aea4a998b803a78d9a0b8b6` 退出0，manifest `fba2337a9a9063e5283f1f3e359d842e671ed6b7bdd918fd5fff651b2bc15102`，fingerprint `6554775f9e39d7d516548df725b47fce9807628db213b22ed565e4de3b0ada8e`；app14574864bytes，分区余105200bytes。候选目录 `/private/tmp/espocket-production-first-batch-20261020-ci/candidate`；独立全部产物/输入/配置核验中，未发布新head，未设备。

新候选独立复验通过，报告 `/private/tmp/espocket-first-batch-review/ci-candidate-review-20261020.md`，SHA256 `527167cba953d3b9391303143f9c4b74477270281ee9023f04e6e9bc008152c4`。140产物、20冻结输入、1619产品输入及stage映射、真实配置/分区均通过；freshFS不是迁移镜像。reviewer子进程退出释放operation。唯一发布占用内fetch最新origin/main仍 `956f3285a005c9463141f666ac73e2ed3000441e`，只推送已验证head `b566434234ae75f524ed5d93255a319af33e0dc5`并更新同一[PR1](https://github.com/JiyuShao/ESPocket-Private/pull/1)，未写main；远端新CI待完成。

新head远端Host PR run39385609709的依赖准备通过并进入测试；Firmware PR run39385609737及push39385603183仍失败于严格source inventory。新原始log/zip `.agent-runtime/first-batch/firmware-ci-b566434-failed.*`已保存。禁用缓存未解决完整问题，未宣称根因闭环；medium reviewer在独立副本按真实configure/generator逐阶段核验全部patch清单，operation `operation-30599a8f77f244d1b2a534d26f5ecf78`。同因失败不盲重试，只有具体差异证据才修改方案。

完整CI日志进一步明确基线准备缺口：Host脚本只物化13组件，但全量Host及历史records还读取其余现有锁定源码；另GNU警告参数/Clang默认stdlib与测试所需C++23不匹配。按用户“确认两项，继续跑通PR”的CI修复目标，准备入口改为现有lock+既有audio/Store补锁+production patch manifest身份并集，旧Settings仅作已有回归fixture；补充Host workflow明确Clang/libc++及能力探测、Firmware workflow在gen后补回被清理的既有输入，README同步含义。没有新产品依赖/版本/功能、无测试削弱，均先独立复验后固定。真实诊断报告 `/private/tmp/espocket-first-batch-review/ci-inventory-diagnosis-report-20261020.md` SHA256 `cb89f3f0f01c6c36626a9496e339a1a4edbfdca9007300eec67b097883e70125`；两次旧清单失败的具体原因已新增证据，不盲重复。

## 2026-10-20 完整 CI 准备与配置固定

独立提案复验最终通过，报告 `/private/tmp/espocket-first-batch-review/ci-inputs-proposal-review-20261020.md` SHA256 `20a396edae32db923a46e95b3966c013eb73560e02dea5865a4606928e264f1e`。实际完整准备与12定向旧失败测试、19production源清单、元数据/源码/协调篡改负控、真实gen→显式product+board defaults reconfigure→prepare→stage，以及staged reconfigure四严格配置验证器均通过；Linux完整CI仍待。保留最初现代包legacy接口失败、裸reconfigure缺sdkconfig/缺boarddefaults和诊断fixture target丢失的全部证据。

唯一集成领取内固定 `bfdcda95f3347839ea115c80991a41c66f1eccf4`（parent `b566434`），实际5文件97新增21删除：准备入口、两workflow、Firmware README及6行批次证据；无产品源码/版本锁/测试门槛变化，tracked clean，领取已释放。固定blob复验和全新组合统一检查已启动。准备脚本原目录哈希仍保留；现代包须额外与独立空cache官方下载完整inventory一致，不接受仅本地CHECKSUMS自洽。Host工具链使用Clang18/libc++18并实际能力探测；Firmware脚本显式加载既有boarddefaults后补回被清理的输入。

固定提交独立复核通过，报告SHA256 `42fcac93102ca4676e3f937656a78a6fb5f497c05d786cce743c9fbf03029e58`。新全量组合 `check-f920c361d67a4899ad161aea173ca04f` 的 `scripts/check.py --diagrams` 实际退出0，日志SHA256 `f09f3b9d75c0f1f5970308ea61f632c7503a19a84554f275f892750272e1cd16`；原有skips不提升。已冻结 `batch-87028996aa804db191a4fccb148046ba` 并从不存在的 workspace `/private/tmp/espocket-production-first-batch-20261020-ci-inputs` 开始新production，保留原sdkconfig及generated精确输入，尚未发布新head或宣称远端通过。

新production `build-b1d53f8a995446b8bcddc0b63451925d` 实际退出0，manifest `4905473b3f291f6efb55080b987ce3ecd814e2fc4c40c2c3ed3761728a2ae584`，fingerprint `9418fa1a66d8cf2dbd83754e5b1a7ad6d6456afdd00f7fdfb831190fd305511b`。App14576624bytes，分区余103440bytes（约0.70%）；候选路径 `/private/tmp/espocket-production-first-batch-20261020-ci-inputs/candidate`。构建进程退出，独立产物/输入/配置核验中，未将旧候选当作本版证据，未设备。

新候选独立复验通过，报告SHA256 `7fb824a7021b95907fa29fa3b6fe65a994023cd51878c141e75433741e957ed7`：140产物、1619输入、20配置/profile、19patch路径及四配置验证器、合法生产锁变换均通过。实际map仍DIRAM243685/341760、IRAM16384/16384、Externalbss14448，App分区余103440bytes=0.7046%。所有review进程退出并释放。唯一发布占用内fetch最新main仍956f3285，只推送固定bfdcda95到同一feature分支，更新[PR1](https://github.com/JiyuShao/ESPocket-Private/pull/1)，正文绑定新候选与证据；未写main，远端CI运行待结果。保护/rulesets再次403且main protected=false，仍不允许绕过合并；设备未验。

新head远端Firmware PR run39393778606与push39393772929完成失败：原source inventory门槛已通过，新的错误在production staged reconfigure，IDF `Missing required kconfig option after retry`。原始ZIP/log `.agent-runtime/first-batch/firmware-ci-bfdcda95-failed.*`保存；Host仍运行。不同错误先独立复现真实clean CI输入，不把本地sdkconfig候选绿灯替代，未盲目重跑。medium reviewer操作operation-de03979879884111b612dff5692e4800已登记。

远端Host PR run39393778607也完成失败：新的Clang18/libc++18能力探测、依赖准备及大部分完整测试通过，剩solar_system姿态断言和LVGL检查子程序exit1。原始ZIP/log `.agent-runtime/first-batch/host-ci-bfdcda95-failed.*`保留。两个诊断线在独立临时快照并行：Kconfig真实clean配置复现；Host固定源复现（已用`-ffp-contract=off`重现同一姿态断言，LVGL日志报incompatible ASan runtimes）。只研究/提案，未修改本批head、产品或放宽测试；需区分fixture/环境与产品行为后再决定。

## 2026-10-20 CI runtime fixture 与远端诊断

旧bfdcda95的push/PR四作业最终全部失败，完整事实保留。Host诊断报告SHA256 `4cb57c3a5ce9ed39d72cf75fc53652025a63a97aae21d1dc354f8d3bb6d119f2`，主协调独立4矩阵复跑确认原default绿/off红、非径向提案default/off绿；不改产品/全部断言保留。LVGL远端明确ASan incompatible runtime，统一CC/CXX是待远端证实方案，不声称decoder已过。Kconfig报告SHA256 `33d5afeea7d6d1bf9c58f38d8a624e9c1912b4100850046f365021d09293c3c5`：完整clean本机staged reconfigure实际105.8s green，无法定远端缺key/root cause；本次远端为新增工具版本、只读missed_keys与白名单配置/底层日志的诊断probe，不猜测配置或版本pin。

唯一领取内将两个精确提案与6行批次记录固定 `83218b41d5aab89cad1d9137e2b8012018f9287d`，parentbfdcda95，4文件88新增1删除，tracked clean。实际只改CI workflow、已有测试fixture和记录，不改产品行为、不减断言/ASan/Kconfig门槛。第一次主协调YAML检查因默认python无yaml未运行，改用已有ESP-IDF Python同检查真实通过，无安装或源码补丁。已释放领取，独立固定复核与全新组合check-52cbb4a26e0843048fe5d7b3c001fab1进行中。诊断临时hook必须在定位后删除；旧成功candidate不作本head产物证明，main/设备保持原状态。

固定83218b4独立复验PASS，报告SHA256 `88a84db209e70de5a1a1b2fc5e4c6a912a203c258d2cc2bdc83cf31268f85218`，真实motion default/off均通过、诊断YAML/bash/Python通过，全部进程退出释放。全新组合 `check-52cbb4a26e0843048fe5d7b3c001fab1` 统一`--diagrams`退出0，logSHA256 `c4c62921dd9135e1d954fd333ffec1305f66244f2cb7be4e07df86762ddc448f`，235tests含2skip及既有override不适用另1skip不提升。冻结batch-d376d4ce3f0b4dac806738138f048d49，全新production `/private/tmp/espocket-production-first-batch-20261020-ci-runtime`启动；尚未推送本head，远端仍bfdcda95的真实失败。

新production `build-d1e36b08fb2941eda3b17eea42be5593` 实际退出0，manifest `96c2f5b53265692b60ff98299ca81c499f1151302165a16f16bc6d3cbe90f123`，fingerprint `ce77c2d66d0ed9cd2f0a68209877655822aade7404976bd41451ba6b9640b76a`。App14576848bytes，分区余103216bytes（约0.70%）；候选 `/private/tmp/espocket-production-first-batch-20261020-ci-runtime/candidate`。新候选独立核验中，构建进程退出；远端尚未更新83218b4，无设备。

新candidate独立报告SHA256 `80192d57f83c33901a758d20dcf3505bb415891410d4eebe465a92406783b41c`：140产物、1619输入、20冻结配置/profile、四验证器/19patch路径/合法锁变换/实际map全部通过，App余103216bytes=0.7031%。所有review进程退出释放。唯一发布占用内fetchmain仍956f3285，已将83218b4推送到同feature分支、更新[PR1](https://github.com/JiyuShao/ESPocket-Private/pull/1)，不写main；正文准确保留KconfigUNKNOWN、LinuxASan待验及原票设备清单。新远端CI待完成，定位后清理临时诊断hook。

新83218b4的Firmware PR39406757962/push39406751641实际失败，诊断probe有效：远端Python3.12.3、ComponentManager3.0.2、esp-idf-kconfig3.8.1；最终连续缺`CODEC_UAC_SUPPORT`（dependency espressif/usb_host_uac）。30文件artifact已下载 `.agent-runtime/first-batch/ci-runtime-kconfig-diagnostics.zip`，原ZIP/log保留；本地先前CM3.0.3绿尚不证明因果，独立按同配置与精确工具版本单变量复现中，不猜加产品开关。本次为Kconfig首次带新增证据的诊断retry，下一次远端须有明确修复证据，不能盲probe。Host尚运行。

83218b4远端Host PR39406757835与push39406751650均实际success，确认非径向fixture和统一Clang C/C++ ASan在Linux全套有效；固件仍单独失败，不能将Host绿灯算整PR通过。官方CM302/303真实solver离线同输入回放红→绿已取得，且工具依赖约束检查通过；完整产品staged图验证收尾中，尚未把最小pin提案作为已发布修复。

### 2026-10-20 CM303 固定与新组合验证

独立真实全图：CM302/Kconfig381退出2精确复现缺CODEC_UAC_SUPPORT，唯一改CM303后退出0，生成配置字节相同（SHA256 ff3855114991bfa79ed2b267f7adddee41b5a13d949aa0bbab9453c3f4a36d1d）；codec1.5.11/gmf_io0.8.1及原hash不变。报告SHA256 847ff5e6e91b527695765962451b655902b5098f6a87751baf0231bdcdcdb438。授权的CI修复固定37e8ebdc07094189b6722d762a03a91e0a943710，仅workflow与本批记录；安装CM303、pip/IDF约束检查，移除临时hook。独立固定复核及新组合检查进行中，尚未推送，不提升Linux或硬件结论。

37e8ebd统一check-402695a07a7a41b689c6b2fbd482d084通过（235 tests，2 skips，diagrams通过；主日志SHA dc3a43c498cca3688c2c3e18688b7a119319b7147c08dd6930032804a9ab7d8e），固定复验SHA2f13f86b6957cfdb49e7bb79c73ae06e0a4979c46d0a72a699534f6eba0d4d24；冻结batch-f5a78b42fa8f46e39a2540a5d7941357。首次新build-5fce56f53c104b1f81a963b0fd2464e4因恢复环境缺ESP_IDF_VERSION在idf.py初始化失败，原记录保留；官方export激活通过后固定相同输入、新目录cmfix-idfenv重试，不改源码或配置。

新全新production build-7722149f360243aeab073bcddd2ff7c3退出0，目录`/private/tmp/espocket-production-first-batch-20261020-cmfix-idfenv`；manifest80a557560b7c3d62caa069c4290c9c9aae23e359043f5bb63ac670adf0dbec82，fingerprint f4cecee2a25b81913f7c22ab5e8734ab2702d0c48bc73e5daa0e1e3168b24ed3。App14577344bytes/SHA8018380f714592a83495aeabed26cb0d2887abc7f91eff680f52705c53d84003；LittleFS18481152bytes/SHA8be8a46486428433f72b6f6b08d074867e51d18bf25aefcc860ffb9065eb97fc。候选独立核验进行中。

独立候选复核PASS：140artifacts、1619product输入、20冻结配置/profile、19patch及合法锁变换/分区/map核验；报告SHA f1e2ebd935f9808df40aeedc4f1c30fd89226537acc4cc66c0aea6d52c995266。App余102720bytes(0.699724%)，DIRAM243685/341760、专用IRAM16384/16384、PSRAM静态bss14448。核对main仍956f3285a005c9463141f666ac73e2ed3000441e后推送37e8ebd并更新同一PR1（首次PATCH连接中断，幂等重试成功），新远端Host PR39416985133/push39416978535、Firmware PR39416985091/push39416978595运行中。保护仍403/main未保护，不合并；真机待验。

37e8ebd远端Firmware PR39416985091/push39416978595失败：官方CM303安装、pip/IDF检查、原Kconfig配置均通过，已进入编译；lib_utils/boost写debug_info与/tmp汇编时报No space left on device，collector同因ENOSPC失败。不是原Kconfig重复失败，记录原始zip/log及27文件artifact12262560764，log SHA256 72fc55b4afe3265bab4d2f8da3fff0188f307c1d453a63f4059289ad512ed07f。仅CI runner容量最小修复诊断进行中，不降低debug/产品/断言或占设备。

37e8ebd Host PR39416985133及push39416978535均实际success；Firmware ENOSPC另保留。容量独立提案报告SHA fcbbe19b42df1ca419d6ccaa857c77b7e13f075d5c5aebfba9e98fb7d3d6e919、patch SHA3c0f20471067ac14263b0a12f7665777c75dc1068c158fcd880505196ddc49b9；新固定ac0fe3442b22bf4bb667544ac322d93518a67fd1仅27行step+4行记录，在真实托管Linux挂载/__t边界内清理缓存子项并df/du留证，12GiB仅工程门槛。独立固定复核和全新组合检查运行，实际空间回收未知。

ac0fe34固定复验PASS报告SHA39db2ecff6430db884f24df254b9b131a8a706fff913c2c482fbfca3706fa2ee；新组合check-5e67ca9b1bc449bfb028f0e1a2e9f68c退出0（235tests、2既有skips、diagrams通过），主日志SHA71f6a46341268677c78da218e5e6e53652ce1e5b59a7ec51000a623dc274b24b；冻结batch-7bbe2fd6f880422d90635238712bbd6a，全新production build-32f26ff2417f4564a468438f297133ef在独立diskfix目录编译中。

### 2026-10-21 容量修复候选与PR更新

ac0fe3442b22bf4bb667544ac322d93518a67fd1全新production build-32f26ff2417f4564a468438f297133ef退出0，manifest9ef10b06b587c01f000f3ca9aeb48888b07915c4df4a4888930e493c2d9b9c05，fingerprint5900a1ddd767b956e9c3c97fc4b49f60676ff0b5efc2512a4f5f9ecc73787b06。独立140产物/1619产品输入/20冻结/19patch/锁/配置/分区map核验通过，报告SHA405481cb14b1ed57d9f61ad8425f2e3289b5ff986b5ce7cf69e39d6a23fd1f24。App14576128bytes/SHAa254e4ae9615d399f48fd29ff6639c0b855ce9dab88f942c33e334f07a4dde84，余103936bytes(0.7080%)；LittleFS18481152bytes/SHA8be8a46486428433f72b6f6b08d074867e51d18bf25aefcc860ffb9065eb97fc。核对main仍956f3285a005c9463141f666ac73e2ed3000441e，推送同批feature并成功更新PR1；最新Host PR39528388027/push39528384249、Firmware PR39528388021/push39528384280运行中。实际Linux容量/构建结论尚待，物理与强制门槛不提升。

ac0fe34远端Firmware PR39528388021：真实挂载/托管guard和清理均通过，/__t5.2GiB→4KiB、空闲3.6→8.7GiB（9114028KiB），被12GiB工程门槛提前拒绝，未开始checkout/产品编译；disk-preparation artifact12315175164完整保存。实测回收有效、原门槛并非产品验收，独立评估8GiB校准，这是ENOSPC同因第二次有新增证据重试，若仍失败停止同因循环。

27483b24767828234e7ebec9768dbbcdbce63763固定复验PASS（报告SHA939e588c95fe3d0c2aab82a77ac8ed9b866af367cf31a52f65a8f6565d31d65d）；统一check-d6ff00aac1d04c0cb2c3f105ee97f097退出0，235tests/2skips/diagrams通过，主日志SHA47dd7984bd98719b38277c4b39bf9c4d97f607cd6c27269aa9e989a008ce9e31；冻结batch-79bcbe84de754070b2f862fe5feeca9b，新目录threshold生产build-e5a7b5ab0b914dbba43d40b9d4564058编译中。8GiB非产品门槛，远端第二次容量重试若失败停止同因修改。

27483b2最终production build-e5a7b5ab0b914dbba43d40b9d4564058及独立140artifacts/1619输入/20freeze/19patch/配置锁/分区map复核PASS；manifest294bffe8707ed4633e936ed082ac8b1c08bf4156e49800a9c270b4fb4a6ac9ac，fingerprinta5af33fa31653c25690bc593e5672be31259eaf0d5add7e4609af581d820838a，报告SHA0cd50a0fd9e28aeadc663c25f37cf7a0c98b427bdaeabab30f217a5b15e7a9e1。App14576624/SHA9f7c1a28ac3ad6731c4b2f9c32c856a420ef14d74cb52695b15d1f5e27def39b，余103440(0.7046%)。main仍956f3285a005c9463141f666ac73e2ed3000441e，已推送并更新PR1，远端最后一次容量重试开始；原物理和保护门槛保留。

### 2026-10-21 最终CI全部通过与外部门槛暂停

固定head `27483b24767828234e7ebec9768dbbcdbce63763`，base `956f3285a005c9463141f666ac73e2ed3000441e`；[PR1](https://github.com/JiyuShao/ESPocket-Private/pull/1)仍open、未合并，auto_merge未启用。

- [Host checks pull_request](https://github.com/JiyuShao/ESPocket-Private/actions/runs/39531715334) 实际success；完整日志SHA256 `5ec2c86d803ec2a1fcd3764f5515d56711e80df56cc9123103993077ea447504`。
- [Firmware build pull_request](https://github.com/JiyuShao/ESPocket-Private/actions/runs/39531715332) 实际success；完整日志SHA256 `24a6f32f4e2391437db982adf5316d87e796da98b1274e53e7cf01cca76f606f`。
- [Host checks push](https://github.com/JiyuShao/ESPocket-Private/actions/runs/39531707842) 实际success；完整日志SHA256 `3e7737f4541fc5418f8bbad1569a9dd5eb43f2dcce84307b8784905fb9270178`。
- [Firmware build push](https://github.com/JiyuShao/ESPocket-Private/actions/runs/39531707705) 实际success；完整日志SHA256 `25f57390d1736fd21a3e0c0246603bb07ec67ad9c76d2bef589d296269617310`。

最终Host235tests/2既有skips、统一diagrams通过；Firmware完整production构建、诊断和候选上传均success。实际缓存5.2GiB→4KiB，空间3.6→8.7GiB，8GiB预检通过；不把8GiB当一般峰值保证。远端候选artifact `12317069210`（161325128bytes），GitHub archive digest `sha256:5f30d5bcdb0db23031884ad5b25a78761a3645edb8a822e5d03369d5f584ce4e`；诊断artifact12317279056含33文件。远端archive身份与本地候选分开，不称同一二进制。原始日志及失败全部保留，本地final-ci-evidence.json绑定head/每次SHA。

本地新候选 `/private/tmp/espocket-production-first-batch-20261021-threshold/candidate`，manifest `294bffe8707ed4633e936ed082ac8b1c08bf4156e49800a9c270b4fb4a6ac9ac`，fingerprint `a5af33fa31653c25690bc593e5672be31259eaf0d5add7e4609af581d820838a`，独立报告SHA `0cd50a0fd9e28aeadc663c25f37cf7a0c98b427bdaeabab30f217a5b15e7a9e1`。App14576624bytes，余103440bytes(0.7046%)；专用IRAM静态满、DIRAM与运行时内存限制保持可见。

最终保护/rulesets仍HTTP403（私有仓库当前套餐不支持），main protected=false。遵循本聊天在途main-base PR约定，不顺带迁移develop/release、不直接push main、不绕过门槛。下一步需使远端强制PR/必需检查/最新base规则可用，随后由当前协调者安全衔接039/07新流程；任何base/head变更重新验证。统一真机还需设备预约、备份/迁移方案、Settings长文本帧及物理Back/名称编辑取消/跨页、系统Wi-Fi/时间/电量真实路径与失败恢复、callback停止及恢复清理；详见035批次统一清单。两原票保持ready-for-human、不关闭，设备NOT_RUN。

本轮授权离线工作与可提交PR已完成，剩余外部门槛需要用户安排；暂停espocket-loop，所有领取/子Agent/本地build均已结束，无设备占用。

## 2026-10-22 首批实际合并核实

只读 fetch 核实 PR #1 已实际进入 origin/main，merge SHA `6937a6a0e452ebcf8685fa837d734b305897b52a`；base/head 与上节已验版本一致。本轮没有执行合并，未从 Git message 推断保护/审批通过；设备条件仍 NOT_RUN，两原票保持未关闭。现场、完整版本及限制见[接续核实](2026-10-22-progress-repair-continuation.md#首批-pr-实际合并核实)。
