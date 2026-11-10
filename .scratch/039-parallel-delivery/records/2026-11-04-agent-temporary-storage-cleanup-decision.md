# 2026-11-04 Agent 临时存储清理决定

用户针对独立46项固定清单明确答复：“不用征求我同意，你直接自行清空，因为基本上都是你自己占满空间的”。本次46项归档校验后删除已授权，不再等待或重复询问。用户同时授权自主处理 Agent 自己产生的可清理临时占用；仍须核对实际占用、范围及恢复能力，保留源码、日志、报告、最终程序、设备备份与不可变验收证据。不能推导为删除用户其他文件或释放未知执行。

本轮先执行 `/private/tmp/espocket-old-stopped-gates-duplicate-inputs-scope-v2-20261104.json` 中的46项；原18项已完成，不重复。每项先独立归档、逐文件字节/模式验证、重新确认无占用，再删除原副本。清理后的实际物理空间用于重新准入当前96组合完整检查，不能以清理成功代替测试、production或物理验收。


## 当前自主清理与恢复位置

按同一自主清理授权，本轮先归档并逐文件核验139个已结束V6测试重复输入／对象目录，父独立复核214325成员；Product／Settings保留输入在原五／十一场景复验前未动。另核验并回收五个已结束production工作区的1205对象目录，父重新校验835项最终Candidate产物，全部保留。APFS共享空间与延迟回收使即时free值不同于逻辑大小，空间准入继续读取实际free，不用删除字节相加代替。

为减少清理过程自身产生的临时占用，已验证后丢弃2054＋377份可重建CMake对象的临时压缩校验缓存，合计2451559696字节。原始对象清单、hash、日志、报告、源码、固定SDK及全部最终程序保留；其中两处实际仍存的对象缓存未触碰。旧归档报告不改写，新丢弃回执明确这些对象归档路径已不再保留，恢复方式是由固定source／SDK／toolchain重建对象；不得将其再次当作无解释的证据遗失。原18／46项归档保留。

另发现四份自有SDK校验归档的29583个成员字节／模式完全一致：流式校验并保留 `/private/tmp/espocket-four-stopped-sdk-duplicates-archives-20261104/00.tar.gz`（SHA25623ee37e6a33067c4051881bcd711c27d6ad0fb984e76eb6fb15dc3018df1812f），删除01／02／03三个重复压缩副本。四份原清单／报告及canonical SDK全部保留；新恢复映射绑定00归档，旧压缩副本的bitidentity不再存在，不声称能恢复旧gzip hash。原immutable报告未回填。

逐项父回执与SHA256：
- /private/tmp/espocket-expendable-object-archive-discard-parent-verification-20261104.json；ad0af71a32e20b2c9fb02280a591dd6894bbbc4cbc335bb0b5a5425777a2f8b8
- /private/tmp/espocket-expendable-object-cache377-discard-parent-verification-20261104.json；f6ff6a3ac21199aa85e6bb96d46e22db45f1ded3408af5b874a49998d49dc623
- /private/tmp/espocket-four-sdk-archives-dedup-parent-verification-20261104.json；199f71c13ab9da4b8310747756fb807afb8d6c0266a9631e0ff8c45d3712a1ad


## 生命周期修复的小批次交接

`workspace-lifecycle-cleanup-20261104-01` 已沿现有 owner `codex-01a153ef`／generation 2 恢复；四个机制文件由独立修复线持有，Orchestrator 暂停新增历史清理，继续原生等待健康 V7（check59987／session90239）。收件和就绪授权已重新同步，未建立新协调者或账本。

只读审计发现四个干净、detached 的旧测试源码快照，共158269440分配字节。各自对应已释放 operation、终态检查且 `cleanup_unknown=false`；账本路径引用只来自各自旧检查，当前 V7 固定输入不引用它们。真实进程枚举及四次 lsof 均未发现占用，旧报告与原始日志摘要核对一致并在快照外保留。它们未登记 `rebuildable_snapshot`，当前限定重试入口不能直接回收，交接不等于已删除或已释放空间。

七项已登记快照中，四项已移除或不存在；两项终态旧快照452／976仍有未登记 `firmware/build` 和 SDK，保持 retained；第七项 V7 在途。新的固定提交锁核验收编方案由独立修复线开发，未知 build、最终输出和旧失败记录仍保留。V7 当前仍运行，不以已写交接或检查片段通过结束本回合。

固定交接：`/private/tmp/espocket-workspace-lifecycle-terminal-small-batch-handoff-20261104.json`；源码快照逐项审计：`/private/tmp/espocket-workspace-lifecycle-clean-legacy-candidates-20261104.json`；登记快照审计：`/private/tmp/espocket-workspace-lifecycle-registered-snapshot-audit-20261104.json`。后继是在 V7 真实终态、结果及子进程收齐后，按实际加载且独立复验的 CLI 帮助进行有界显式终态回收，保存新的不可变回执；retained／absent 回执不能冒称实际释放字节。

后续机制实现、固定版本和实际回收回执由[工作区生命周期修复记录](2026-11-04-workspace-lifecycle-cleanup.md)接续；本段不把在途实现或只读库存升级为回收通过。


## 固定入口实际启用与首批恢复验收

独立于作者的 Owner 已复核 `1c7d5a3..040affd8f832b7533684b5f59d5ded39ae9edb15` 四文件 diff、干净源码与交付 hash，真实运行新14项和原storage15项，共29项通过、0跳过；没有修改原测试。实际加载入口为 `/private/tmp/espocket-workspace-lifecycle-repair-20261104/scripts/agents/workspace_lifecycle.py`，SHA256 `57860f7a2296e2e37b1ff48e02cb3462143d7c7fd9bd41e63c318d9ee2f3007d`。新增显式 `--legacy-check` 从原不可变 check/hash、唯一已释放 operation 及固定 commit 恢复本次归属视图，不补写旧登记，解决前述四项不能由 registered-only 入口处理的缺口。

Owner 为四项分别重新保存十分钟内保护文件和真实 ps，通过同一入口、原 storage HEAD/status/ps/lsof 保护及非 force Git 移除执行。四次 CLI 原始退出码均0，四个目录确已不存在；登记600→596。估算移除158269440分配字节；本批实际free11803430912→11841712128，差38281216字节。并发V7及APFS共享extent使实际差值不等于估算，不宣称释放全部逻辑空间。原check／operation逐字保持，外部原日志／报告hash仍一致；四条新的不可变回执为：

- `workspace-cleanup-834730cadac54a64a86a9ee321d0090b`，SHA256 `0a5b24fdec70dd47b28b7ec8b891b4315ef1760ee8dfad375947874e2201e28e`。
- `workspace-cleanup-5c57d807af7f492a805e3c95c2932bda`，SHA256 `fbe937cd100c08c7e5ceccd06d9a4b4c3d87415e6492a7969c568f6f32d609bf`。
- `workspace-cleanup-1cb9bd5113994f0a8beded5af6cf329c`，SHA256 `cd8f9fc603641d65f6fcb205c11cdcce918f490d1e899c75b25d509c9d81ede7`。
- `workspace-cleanup-84047c63653947e3ae11e325cde3b183`，SHA256 `397b0db176a1ea06dbf867b454fc06f859124b8cd8eea23746df3cfa7dba0660`。

真实回收摘要 `/private/tmp/espocket-workspace-lifecycle-owner-real-batch-20261104/summary.json`，独立审查 `/private/tmp/espocket-workspace-lifecycle-owner-review-20261104.json`。本批没有采用锁定SDK收编、metadata prune、force删除或新调度器；两个未知SDK/build快照仍保留。证明范围是固定入口的真实历史恢复回收，不代表机制PR发布或产品完整验收；后续终态／收取／恢复继续复用同一入口。新固定源码尚未串行进入产品组合，不混入仍运行的V7快照。

设备前沿已按实际剩余容量接出：gen4明确released且restore_ok，fresh USB匹配且lsof无占用；既有device acquire实际raw0创建gen5／operation2c81a52be4b9476a8df719400ac6760b。唯一原生Operator开始cycle3准备，仅用device operation的一个名额（CPU1／memory256／disk256），不重复claim。无冻结候选，仅当前dfe镜像的Mario／Loading／页面／Water可恢复诊断；BLE真实peer缺口另记。固定plan和恢复脚本须父独立核对后才开串口。V7及原额外RSS预约继续保留，云CI仍user_disabled／ci_passed=false。


### 旧V5依赖恢复的拒绝与诊断

固定040入口新增一次已登记V5 operation-b2c239终态的locked-dependency adoption尝试，真实raw2，原因`Legacy dependency differs from fixed lock; preserve contents`。未删除或回写旧check，完整输出在 `/private/tmp/espocket-workspace-lifecycle-locked-recovery-20261104/`。只读逐文件诊断证实managed_components实际26104文件，固定lock21433，4671项额外SDK依赖（dl_fft等）；不能把版本化旧lock当全SDK删除依据。旧源码/build和该副本继续保留，不无变化重试或扩大已审查入口。V7仍在途，本次没有宣称新空间释放；此前四个成功legacy回收不重跑。
