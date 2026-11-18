# 2026-11-17 仓库修复与历史索引恢复

用户授权修复当前仓库并将全部有效代码合入 develop。以已合并 PR22/23/24 的 develop 为基线，保留主工作区输入，逐段纳入增量，避免旧副本覆盖新版的准入和回滚约束。

## 历史来源与缺口

缺失的被引用文档从主工作区固定提交 `3a6a8b48245b4fa5390f76bf44d1081464d44adf` 恢复，保留原结果与限制。当前任务状态由原票持有；历史回执不重新授权执行。

原 execution-status 分支曾复用 Sequence 042，与当前轻量刷机 Effort 冲突。其十份历史资料保存在[执行状态归档](execution-status-history/spec.md)，保留原编号、结果与历史语义，不登记第二个活动 Effort、不提供现行规则或任务准入；现行字段定义见 [ADR-0029](../../../docs/adr/0029-delivery-stage-and-execution-observation.md)。历史文件仅调整相对链接。040/11 引用的 reduced-assurance 收件文件在来源提交也不存在，明确保留缺失，不补写成功回执。

## 恢复可访问的既有证据

- [019 Host successor 核对](../../019-system-shell-remediation/records/2026-11-08-host-successor-reconcile.md)
- [028 frame pacing Host harness](../../028-badge-native-app-migration/records/2026-11-08-host-frame-pacing-harness.md)
- [039 Goal 执行与低频监督](../../039-parallel-delivery/records/2026-11-08-goal-execution-and-low-frequency-supervision.md)
- [PR20 历史快照合并决定](../../039-parallel-delivery/records/2026-11-09-pr20-historical-merge.md)
- [040 离线备份固定输入](2026-11-10-offline-backup-repair-fixed-inputs.md)
- [041 hourly boost 历史闭包](../../041-native-weather/records/2026-11-08-hourly-boost-closure.md)

## 本轮边界

只修复源码、离线测试和文档闭包。不使用运行数据作为源码输入，不刷机、不连接串口、不释放 UNKNOWN，不恢复云 CI。Stop hook 的路径修复不等于宿主已加载或未来唤醒已验证。

## 修复与独立复验

固定源码 `8720a8bb44c112719d2ba75352593e30b65d749f` 包含：

- CLI 仅按真实命令路由扩展，支持 root 参数两种位置，避免选项值被当成命令；执行状态 create 保留显式 evidence。
- Engine 在同一 fenced transaction 内先验证聊天、owner、停止和退避条件；复用原 pipeline 的收取、检查、集成、设备与 PR 义务，新派工只有一个来源；运行中、失败、stale 与外部等待保留具体后继。
- Security monitor 离线 double 通过真实 query/report 路径，报告明确标为 test-only 并被设备证据 gate 拒绝；真实入口要求受管恢复预约，manager 注入预约端口与 JSON identity，既有 UNKNOWN/恢复目标和 operation 保留。
- 固定 transport/host 和 esptool stub 改为可验证的环境输入，移除已删除临时 checkout 的绝对路径依赖；原哈希 pin 继续执行。
- 测试的临时 state 模块不再污染整个测试进程；废弃 append-only API 测试按 ADR-0029 当前接口迁移，保留 owner fence、只读查询、资源占用、失败及恢复负控。

独立 reviewer 从上述固定提交导出快照，运行 51 项聚焦回归，全部通过；原发现的重复派工、退避前准入、设备身份缺失和 finish 漏掉未收取工作的缺口均已修复。AST 比较确认原 control planner 的逻辑在提取后保留，仅增加关闭新 dispatch 的开关。

主工作区未跟踪的有效源码与记录均已纳入当前 develop；三处不同副本分别由本轮历史链接修复、测试 fixture 和引擎修复替代。tracked 增量的差异也已逐项核对。原工作区文件保留，运行数据与生成物不提交。嵌套 cwd 下的 hook 命令 smoke check 退出 0；这不证明宿主实际加载或未来定时唤醒。

首次统一检查因缺失 LVGL/Boost 等输入失败；默认准备器进一步拒绝已打补丁的旧目录。原目录完整保留在本地临时区，经官方准备入口在新目录获取并验证锁定输入，再准备 Host crypto 与真实 Owner lifecycle 输入。未改版本锁、产品源码或设备状态。

首轮统一 Host 检查还暴露宿主缺少 `ninja`：Product assembly 的两个测试把 Ninja 当作隐含前置条件，分别在配置阶段失败。修复 Host 夹具为优先使用 Ninja、缺失时使用系统 Unix Makefiles；Ninja 仍保留 console-pool 图审计，Makefiles 路径保留真实编译器、CMake scratch、进程组归属与清理验证。修复后两个原失败用例分别通过（进程组 1/1；完整 Product assembly 1/1，Unix Makefiles 474.254 秒）。

最终统一检查使用同一固定输入完成：Agent workflow `617` 项通过（560.026 秒）；固件组件、Native app、Runtime app 检查全部通过；通用 Host `373` 项通过，跳过 `6` 项（3031.854 秒），总结果 `All host checks passed.`。日志 SHA256 为 `10bcf84f6b7cc5b9b9eb18da0f6ffe383c6faa0068e482c002c3bbc0958fa520`。文档检查 `769` 个 Markdown 通过，`git diff --check` 通过。该检查仍是 Host/离线证据，不代表 target build、真机刷写、串口验收或云 CI。
