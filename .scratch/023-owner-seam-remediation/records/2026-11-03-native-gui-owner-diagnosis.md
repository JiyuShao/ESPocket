# Native 与 GUI 启动响应：真实入口诊断

固定输入为 PR12 的 `2f0baf8c8d944ece399a42415b895a7bbf50fd1c`／tree `4f7bc869f6d79961b5b69de07081057c8825a27b`。本轮只在独立临时目录诊断，未修改产品、公开 API、补丁、设备或验收条件。

## 实际结果与限制

真实 Product／Settings／Core／Circular Shell／GUI、生产 PowerKeyMonitor 与受控 Host GPIO、KV 和文件系统共同执行。复用的 25 个组件、891 个生产 TU 的输入身份与固定基线逐字核对；仅新编译诊断和硬件边界小 TU。每类实际秒级红灯先运行，再展示排序假设，随后只改变注入延迟并记录 Owner／GUI 定点时序。

- Native：Settings Lifecycle 阶段同步 KV 等待占用 App Owner。顶部 Release 到 Quick Settings 软件状态在 KV20ms 时为 31.785–35.243ms，KV600ms 时为 603.615–613.169ms。GUI 锁与输入任务仍可快速执行。
- GUI：强制停止 Settings 并以真实 unload_gui 冷卸载后，真实 Storage／parser 读取与生产完全相同的 3085 字节 root.json。Host FIFO20ms 时顶部响应 86.016–93.432ms，FIFO600ms 时 658.917–667.459ms；GUI guard／strand 等待，App Owner 可响应。这是明确冷启动／慢文件读取注入，不证明默认预热 Settings 每次自然如此，也不证明解析 CPU 自身耗时 600ms。
- PWR 终点收紧为真实 `System::gui_get_screen_flow_state` 通过 SystemGui task 返回的 Watch Face flow 回执。Native KV600ms 三次为 410.043／467.259／448.846ms；GUI FIFO600ms 三次为 522.151／512.649／560.010ms，均未满足 250ms。识别耗时另外记录。
- 旧 Shell Watch Face 枚举可先于实际 GUI flow；同次 GUI 故障可出现 17.728–22.148ms 的浅状态计时，不能替代 GUI 完成。所有旧读数和失败保留。GPIO 识别、Shell 状态、GUI flow 回执与物理 LCD 是四种证据；本轮没有物理显示／触摸通过。

## 收件与资源

53 条受管命令均实际 wait，峰值采样 RSS539760KiB、磁盘401178658 bytes，低于本次768MiB／1GiB边界。父重新核验37729项引用、报告与索引，真实原生 turn `01a19ec2-0c94-7f31-a7a1-261e398eb63a` completed／idle，新 OS 核对66个PID/start与53个进程组无存活，FIFO已清理且原 root.json 恢复。operation4bf2仅资源释放，不改记产品响应通过。

报告 `/private/tmp/espocket-02304-native-gui-seam-20261103/report.json` SHA256 `47a2634b56ddeadfeb7ce51b58866d51124040bac5b43536a9c351956d74ce44`；artifact-index SHA256 `909a53574f9d73324580fb08f9aeee280206810db43c6c26014dd7dd8b3e2ee5`；final-verification SHA256 `b44c066951267dd62aaaf12085caa24859d71f3d17aded5eeaa14962ed9d3379`。父证明 `/private/tmp/espocket-02304-nativegui-parent-verified-20261103.json`。

## 具体后继

Native 使用现有 Storage 泛型异步调用即可提交 KV，但结果回调在 Service worker，必须经私有 shared result／存活屏障和当前 instance／epoch 回到原 Owner 提交。不能捕获裸 this 直接操作 GUI。是否允许偏好未齐先进入 Running 并显示准备态，是[独立产品决定](2026-11-03-settings-startup-preparing-proposal.md)，不扩大已批准的 Chat 范围。

GUI 的私有读／纯 Document 解析与原 GUI Owner 提交拆分已有数据 seam，仍须精确界定 scheduler／guard／parent strand、环境快照、文件身份、metadata／live-preview、取消和内存／队列边界。新 operation87e5以512MiB／512MiB继续只读设计收敛；不引入公开 prepare API、额外线程或跨 Owner 可变对象，不先实施待决定变化。Runtime 共享启动总时限仍等待原方案答复，设备／物理与原票条件保持未验。

### GUI 私有实现准入

87e5设计已收件：父复核40项引用与真实原生completed／idle，未创建编译或持久子进程，合法释放该预约。设计 `/private/tmp/espocket-02304-gui-preparation-contract-20261103/design.md` SHA256 `ea06d3c0664dddf5467938d5bd778522915a00832db6f12a0b921d5c2cdf5551`，父证明 `/private/tmp/espocket-02304-guiprep-design-parent-verified-20261103.json`。实际 Storage scheduler 与 Core 分离，但 private／secondary／main 分支须按真实宏区分；System stop 的 drain 在 App worker 内持guard，不能声称总在外部线程。

原需求针对当前产品组合。本次采用既有3-worker产品配置、原可变文件读取契约和单槽move-only结果，保留1-worker功能兼容；不新增全配置性能、原子文件快照或硬字节拒绝配额。这三项是设计列出的可选扩展，没有已证实的原需求冲突，因此不额外要求用户批准。公共Runtime同步接口、metadata／base_dir／live-preview、包准入、原Owner取消和清理语义必须保持；必要friend/detail组合接口只供内部使用，不新增受支持的公开API或线程。若实现发现确需扩大边界，再提交具体决定。

已创建独立 worktree `/private/tmp/espocket-02304-gui-preparation-20261103`、分支 `feature/023-04-gui-preparation-20261103`，明确以固定594测试交付为尚未集成依赖，正式SOURCE b04仍在途，不能借开发准入追认接受。v1任务包的外部context路径被准入校验拒绝raw2；v2仅将该指针保留在environment并使用仓库内context，原始claim成功。claim `claim-3eea74a776db4b6fad4149d30a5af419`，CPU1／768MiB／1024MiB，原生 `01a198bd-d17c-7dc3-8576-56f51d08db95` 新turn `01a19eee-72e5-7772-bdf1-4718db87fd83` 的实际目录／594／tree360／分支／clean回执与主账本核对，control bind原始0后GO。

实现先版本化真实红灯，再做私有capture／纯prepare／原GUI提交及取消／晚到／stop／deinit回归。并行期间不允许完整SDK复制／fullcheck／production超出预算；完整源码、独立审查、当前组合、production和PR仍为固定交付后继，250ms和物理条件不提前关闭。Settings准备态与Runtime总时限各自仍待已提交问题的答复。
