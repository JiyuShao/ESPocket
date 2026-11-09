# 2026-11-02 — 补充范围收拢与设备释放接续

用户通过 Tech Lead 聊天 `01a19c04-7bf5-70e2-ad57-89bbde772fbd` 两次明确交接：004、020、024、028、034 的功能已完成，后续不再继续。执行侧已回读五个 Spec 为 `resolved`，原已完成票及合并实现保留，剩余八张票为 `wontfix`：020/02–05、024/01、028/09、028/11–12。旧未勾选验收及失败证据原样保留；用户收拢范围不等于补造测试通过。

本决定补充[此前范围收拢](2026-11-02-scope-retirement-and-cards-decision.md)，不继续旧语音／音频、Overlay 或 Badge 长期条件。当前最终构建、Cards fixture／mapping 回归、真机自动／人工验收和 039/05、039/07 的有效发布条件继续。执行前沿按原票终态重新计算，不建立另一账本或调度器。

用户同时明确：旧设备 UNKNOWN 不再等待，完成现有受管 release 前置后释放 held lease，并回填真实 operation／attempt／release 回执。此前暂停实际释放的指令已被此决定取代；[原受控释放批准](2026-11-02-device-release-user-decision.md)的不可变字节保留，供已审查入口核验。仍须刷新身份、独占锁、串口和已知执行者状态，核对现有成功恢复、备份及完整 82 项历史；不得手改 SQLite、bypass、重复刷写或擦除。UNKNOWN 历史不改成成功，释放本身不证明旧执行闭包或物理验收。

本轮实际接续：固定 dd7 的独立 Standards／Spec 审查 PASS，正式 `check-87e138e5a973498a90cf2122e39b0825` 定向 32 项和完整后端 361 项均通过、0 skip，diff 通过。父核验不可变记录 SHA `58d99526faa8c7ee7ba78dee57b254d2083f2a5618a3e94b1b8cdffa049cd637`、全部原始日志及实际进程退出后接受 delivery0534。唯一 writer 经真实目录绑定后串行集成 `integration-38cba65f776e44c492c61f4ada9a859e`，固定 `a97dff0119fe93f3a0d5a8da9d5e1923c9f6462c`，真实双亲为 0f0f／dd7，tree `aa244ba606cf844b9da6b03a21a9a0e445820c73`。父核验 native completed／idle、进程退出与不可变日志后 delivered 释放 writer。原3804失败保留。

当前 a97d 自身组合检查已沿原 `integration check` 运行：同一独立快照官方 SDK6.0.1 准备、完整 `scripts/check.py`、后端及 diff。结果路径 `/private/tmp/espocket-final-a97d-current-combination-check-20261102.json`；原生会话31694，operation58c8。在实际结果出现前不标记组合、production 或候选通过。唯一按需 Device Operator 复用 operation1320 做释放前置核对；其合同 `/private/tmp/espocket-lawful-device-release-operator-contract-20261102.json`，最终 fresh 报告、completed native marker 与唯一受管 release 回执尚待接续。

收费云 CI 保持 `user_disabled`、`ci_passed=false`。PR 交付、用户 merge、全新 production／manifest 及适用设备／物理门槛分别记录。

执行侧重算后，新收拢五个范围的 actionable planner 条目为 0，原始计划保存在 `/private/tmp/espocket-additional-retirement-plan-20261102.json`；回填后 Markdown 检查原始退出码 0，636 文件通过。

实际释放预检尚未通过：Device Operator 用固定 dd7 入口运行 `accepted-release-input` 得到 raw2，错误为 `Possible current device executor remains`。只读诊断确认旧失败 attempt e0ae851f 的 command 首项是 `-B`；当前实现将它当作可执行文件名，再以子串匹配系统 CUALockScreenGuardian 的 UUID 和合法 Host unittest 的 `-B` 参数。两者都不是 83 个已知执行者；这 83 个身份在该次观察均不存在，USB 目标唯一、lsof 为空。82 历史、备份／独立读回及最终9bf恢复均通过原输入校验。诊断并不证明未知历史后代闭包。

原 raw2、空报告和诊断均保留在 `/private/tmp/espocket-lawful-device-release-current-20261102/prepare-20261102T143427Z`。父复核 diagnostic SHA `3a798c47f66990dc7d9cf801bb8d17a907c0e4e0d5c43e1671c454aa24d26c18`、signature 来源 SHA `ed94332275d3d7bbe84afd42cd3620edf4e4626105105c0e069e64a10ea1dd4b` 以及 9 项输入文件身份。窄修复按仍有效023/04准入 claimd2af，仅允许释放检查器和其回归文件；真实 PID／start／group／串口／锁／历史检查不得关闭，原32方法覆盖保留，须红绿复现、独立审查、正式复验和组合后继。原预约仍 held、operation active；本次未执行 release、刷写、擦除或历史改写。

随后收到同一Tech Lead的用户批量决定：009 Assistant与040测试平台暂缓，未来范围保留；017主题迁移作废；019只保留01／02／04／08／13。执行侧回读原票已更新，通过现有`pause`对009六张、040五张未完成票逐一登记，11次原始退出码均0，回执 `/private/tmp/espocket-user-deferred-scopes-pause-receipts-20261102.json`。不暂停039当前发布、本机门槛或Device Operator。023 Chat与035 Settings人工项共用一次真机验收、分别回填原条件；035/02与03的文字回链不再形成互等的前置边，已有布局源码及真实待验条件保留。规定自动与人工验收完成后再关闭本批039/05、039/07，不提前勾选。

恢复接续：窄签名修复固定 `cc7ca43ef59537471b96e64c739c90a6cfa028a8`，仅检查器与其回归两文件；只排除 argv0 裸选项作为可执行签名，真实脚本、可执行名及 PID／start／group／USB／锁等条件保留。原32个测试方法 AST 不变，新增5项红绿与真实进程否定控制。首轮提交交付 raw1 原因是作者证据 argv 使用绝对 Python 路径，与合同 literal `python3` 不相等；没有修改旧 argv 追认通过。作者在相同固定源码与 pinned PATH 下真实补跑原三条命令，37 定向及366后端全部 raw0、0 skip，diff 通过。原报告 SHA `545a3cd8a1f11e022da3e6f67319c2d2cacc10209f870511bf584200be1b52e3` 和原 metadata SHA `488ea63f70afc1c47b8e23359dc028113cf6b82d7bb01e2ff73632182bcd4d99` 不变；补充 metadata SHA `1da62023851a72631a6362374a0250af1ebff9046d1bc4a32f252055a3d2bd01`，补充报告 SHA `d833fd6cd98bb53f92120277bb0b2eb5ddb6c5984e52f604c59b1f0593f34888`。

父逐 hash 复核139旧引用及26新引用、真实 completed／idle 和1333记录 PID 无残留后，登记 `delivery-955e849cc8a14f4d84c7915edc55b4a0` 并合法释放作者。新独立审查 claim1f74 已以真实 assigned workdir 绑定 native `01a19931-0fad-7720-b9c0-839b2760b340`，执行两轴审查、37项及自己的因果／否定重放。正式源37＋366、串行后继、该后继自身完整组合及 fresh 设备 release 尚待，不用捕获重放替代现场成功。

019/04 已依用户退役03的决定移除该依赖，01失败清理依赖及其余实现／物理250ms条件保留。文档检查 raw0，641 Markdown；远端只读回读仍无 open PR、develop=f39f907，未推送、未创建新PR。a97d组合31694继续在原独立快照运行，未重启健康检查。

后续实际收件：session31694 已结束 raw0，a97d 四条完整组合命令全通过，Host306和完整后端361通过，cleanup_unknown=false；父重算日志哈希并核验不可变记录。cc7 独立审查报告 SHA `a4a2108420bce12ce9938275b1237d4a56e83bd36423911bd816ac475f3e7879`、259引用及480个实际已结束 PID 由父复验。正式首 attempt e175 在创建 `.git/worktrees` 快照时因沙箱权限失败，0条测试执行、cleanup_unknown=false，保留原失败；受支持权限重试 `check-cd4fd1b297ec49f8971039a16320d6a0` 三命令全部raw0，37＋366／0skip及diff通过，不可变记录 SHA `576157914f768a499e7dd078d7c951775c50757b61e6468420e51e8ee8d55057`，父核验后接受 delivery955e。

唯一串行 `integration-8fe78c60847240e28dc27061f39443b9` 固定 `db7a79592a1b29a9573ae5e8051fa490a44eeabf`，真实双亲 a97d／cc7、tree `e4c024745a23c8249cf42b0c1b063aee263b05fb`及两文件blob均与cc7相同。新本地worktree最初codex分支被项目后端的feature前缀准入拒绝，未产生有效claim；在无活动领取状态改为 `feature/chat-preparing-recovery-20261102` 后正常准入，不改提交／远端。报告 SHA `0d5931c28dca9d537de059dd6c1d847633db8f74d623e773e0ecfa6a46544349`、12引用、native completed／idle和6个PID实际不存在后，合法释放writer。db7a自身全新SDKprepare／统一检查／后端／diff已在session37450运行，结果未出前不标通过。

保留Core前沿已实际推进：只读审计报告 SHA `63f6cb5a5acb6d36775a3d0a089eb385b5a6435d8f72f352b1924d3ed26f46a3`及42引用父复核，确认实际 `CircularShell::on_stop` 在已安装指针filter且GUI拒锁时提前返回，跳过后续非GUI资源撤销。现有fixture未装filter，不能覆盖该分支。实际filter持有手势对象裸指针，修复必须同时保持残留filter与其backing寿命、撤销其他资源，不能把返回点简单移到对象销毁后。原019/01验收未改变，审计claim完成并正常释放；新claim992b独立db7a工作树只处理该真实红回归／窄修复，不启动已退役范围。尚未出现动态红绿，不将静态审计当修复通过；完整Product装配和019/04 Startup对齐仍须分别推进。


2026-11-03 接续：Shell 实际拒锁缺陷已固定 eb5136c、作者 6／46 项 raw0 并登记交付；独立复验进行中。db7a 原组合仍在途、设备尚未释放，详见[次日受控释放与清理接续](2026-11-03-controlled-release-and-shell-cleanup.md)。
