# 2026-11-04 工作区生命周期与历史回收

交接编号：`workspace-lifecycle-cleanup-20261104-01`。

用户在侧聊明确授权：“这明显不合理，是不是工作流程有问题，可以让 main 去帮忙设计与定义流程，顺便清一波无效数据”。主会话承接设计、机制修复与一批经核实的历史清理；协调者仍为 `codex-01a153ef`／generation 2／原 Orchestrator。Tech Lead 不写活动原票、Spec、执行账本或设备状态，不中断健康任务。

初始只读快照：599 项 worktree 登记，185 项 prunable，`git worktree prune --dry-run --verbose --expire '7 days ago'` 输出 126 项。prunable 仅表示反向 gitdir 指向失效，目录内容仍须分别核查，不能直接删除；本轮 V7 fullgate 的 active operation 与当前组合 `1c7d5a3` 全部保护。

目标：把领取/交付收取、检查或构建终态、失败恢复、发布收尾的临时目录变为有所有者、用途、重建方法、后继引用和回收回执的生命周期；已停止但仍被后继使用的输入、不可变证据、设备备份、独有提交及未保存修改继续保留。Codex 受管工作树沿官方归档入口；可重建缓存不无限归档。执行结果追加在本记录与 ignored supervision evidence；原票链接和验收由 Orchestrator 回填。


## 断点、固定修复与验证

目录占用实测：`.agent-runtime/snapshots` 为 49,835,344 KiB（约 47.5 GiB），artifacts 为 40,076 KiB，Codex worktrees 为 2,120,324 KiB；这些是分配量观测，非可回收承诺。599 项登记中 185 项反向链接失效，但目录全部仍存在，不按失效直接删除。创建本次独立修复 worktree 后登记为 600 项。

唯一后端仅 7 项 operation 登记 `rebuildable_snapshot`：3 removed、1 absent、2 retained、1 active V7。旧检查目录多未登记；`finish_operation` 只尝试一次清理，已 released 项不能重走终态。这构成历史目录未纳管和收取后无 retry 的断点。

固定修复 `040affd8f832b7533684b5f59d5ded39ae9edb15`，base `1c7d5a38aeab0310d4f44b81c95d8eb3c8a2dd1a`，源码在 `/private/tmp/espocket-workspace-lifecycle-repair-20261104`。限定四文件：生命周期 SOP、回合流程、新 `workspace_lifecycle.py` 与其 14 项真实 Git/Store 回归。只读 inventory、同 Owner/generation 事务内有界终态 retry、显式 immutable-check 历史恢复、固定 Git 锁依赖的显式收编、intent／不可变回执复用现有后端；不新建调度器、不改 storage/state/control，不写活动票或设备状态。未识别内容、真实后继、活动／未知执行继续保护。

回归发现并修复了将历史主仓库路径视为所有快照的活动引用的误判；真实生产账本只读核对 6 项已登记终态已无此误挡，真实活动／未知父子路径、候选与日志／产物引用仍有独立保护。14 项新增回归、原 storage 15 项回归均 raw0；文档检查在按原始 source hash 准备 51 个真实链接所需 SDK 文件后通过 612 文件，未修改 checker，未伪造完整 SDK。

交付元数据、原始日志、输入准备与生产只读 probe 在 ignored supervision 目录保存。新脚本 fixture 通过不计作实际加载或回收；原 Orchestrator 已收到固定交付，待独立复核、实际加载及首批恢复调用回执。首批已审计 4 个干净终态 legacy 源码副本，分配量合计 158,269,440 字节（约151 MiB），尚未把此估算记为已释放空间。大批未知内容、185 个失效登记、受管 worktree 和独有分支继续分别核对。


## 实际恢复与首批回收

原 Owner 已以非作者身份复核固定四文件，重新运行新14项与原15项回归，29执行／0跳过／raw0。从实际 `040affd` 工作区读取 help、核对脚本 SHA256 `57860f7a2296e2e37b1ff48e02cb3462143d7c7fd9bd41e63c318d9ee2f3007d` 后，使用新鲜保护文件逐项调用四个明确的 `--legacy-check`；四次原始退出码均为0，四项 source 目录实际不存在，登记600→596。回收分配量估算158,269,440字节；期间实际空闲11,803,430,912→11,841,712,128，增加38,281,216字节（36.5 MiB），两者因APFS共享extent与并行V7写入分别报告。

Tech Lead 已独立重算四个新 immutable receipt hash，以及8个旧check／日志文件hash，均匹配；旧操作没有重写。实际调用／原始退出码／保护清单／独立review／新receipt和核验结果已保存至 `.agent-runtime/supervision/workspace-lifecycle-cleanup-20261104/`。本次没有采用未登记SDK，没有全局prune，没有删除分支。7个已合并分支含main和仍登记／有任务引用项，保留；185个失效反向链接目录继续分别审计，不能推导可删除其内容。

这证明当前宿主上的固定工具实际加载与一次真实历史恢复回收，不等于产品完整组合通过、PR更新、production、设备验收或回合结束后的自动唤醒验收。未中断V7。后续常态终态／收取／失败恢复／发布收尾采用由原Owner继续落实；机制进入实际产品组合／PR的交付仍待回执。设备gen4已释放，但四个体验问题还没有新的完整设备验收；已要求原Owner以实际剩余容量准入可恢复诊断，受阻则保存具体准入结果，不笼统等待完整构建。
