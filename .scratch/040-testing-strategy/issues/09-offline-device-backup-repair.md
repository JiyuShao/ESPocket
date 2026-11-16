# 09 — 设备备份受管入口与证据链离线修复

**Status:** ready-for-agent

**Blocked by:** None.

## Goal

修复当前双遍备份方案独立预审发现的实现与测试缺陷，交付可独立审查的固定源码、全新 Host 包和离线证据。此票只授权离线候选准备、测试与独立审查，不授予真实设备 GO。

## Authorization and ownership

- 来源：用户已确认“好的，全部同意，你按计划推进吧”；原交接 `TL-DEVICE-RECOVERY-20261110-01`、phase 2 及离线后继 `REPAIR-01`。
- 当前阶段为预审失败后的离线修复，不重试失败设备操作。原设备 generation 12、recovery / UNKNOWN 与单串口边界保持。
- 唯一 Orchestrator `01a153ef-5bce-7053-bb82-44315bc10c87`、owner `codex-01a153ef` / generation 2 负责准入、原生执行绑定、收取、独立审查与串行集成；Tech Lead 创建本票后不写活动执行状态。
- 本票承接测试基础设施与证据修复，不借用 040/08，不恢复退休 039 的准入。真实 Settings／设备业务验收仍由 [035/02](../../035-035-product-settings-app/issues/02-unified-build-device-acceptance.md)持有。

## Fixed baseline and inputs

- 使用符合当前准入协议的现代规则基线，当前已核实参考为 `00106fb88a5f772d226368d697430c82694f5089`；派工时固定实际 HEAD、canonical develop、规则 manifest、票据和上下文。该参考不代表已通过当前组合检查，也不作为生产代码基线。
- 不要求旧 provenance commit `f0fcfc26a4c94b49f647953d646cd0e26a391c8e` 成为 Git 祖先。它及独立审查 snapshot 只作为逐文件来源证据；引入必要 adapter、runner、受管入口和 Host 实现时记录原 blob/hash 与候选 diff，不整体合并 PR21 或旧分支，不修改现行 policy 来迁就旧 checkout。
- 预审报告：`/private/tmp/espocket-backup-go-review-20261110/report.md`，SHA256 `3672170e0ac5b09c8d056e74b6e8264fc77a91ee5e818b1203b2397de0881536`；manifest SHA256 `7ab5d418f157150b02795abf17c61535b53a5dc37256ff227995c75e5fe06e8e`。开始前确认原始文件实存与哈希，缺失不得冒作已固定输入。
- 旧 `implementation-v2` 包及所有失败、查询回执保持不可变；新包使用新目录、新 manifest 和新尝试身份。

## Scope

1. 在独立工作区准备修复候选，覆盖报告 1–11：固定导入与成员漂移、实际 CLI、模块接线、单次串口打开与异常清理、ROM／stub 协议解析、文件权限、流式资源计账、时限、RSS、区域校验和原后端报告契约。
2. 受管 fresh-port 与 backup/verify stage 接入只形成候选补丁及前后权限差异；保留 identity、token、generation、operation、进程与新鲜观察校验、严格 stage 白名单。不得放宽原后端以接收不完整证据，不修改租约端口或数据库实现放行。
3. 固定 SDK／stub／ROM 来源与 API 0 的支持证据；输出精确命令、RAM／SPI／stub 副作用、DTR／RTS／RTC 与退出策略。能解析 API 0 不等于物理兼容，不默认为任意 API 通配。
4. 新候选经正负 Host 测试、真实子进程 CLI、原后端消费路径与独立 review 后，交给 Tech Lead 评估与既有授权的差异。该交付不是实际设备执行或新 GO。

## Acceptance Criteria

- [ ] 固定实际 assigned HEAD／规则／票据／输入 manifest，真实原生 Worker 与 claim 绑定；新 Host 包所有成员长度和哈希一致，冷进程导入来自预期快照，拒绝缓存模块或路径替换。
- [ ] 原生可调用 CLI 拒绝缺失／畸形 GO；注入 transport 的子进程正负测试贯穿实际 runner 与原后端报告消费，测试不打开真实串口、不写共享执行数据库。
- [ ] 严格 pyserial 等价 fake 证明所有属性在唯一一次 open 前设置；每个部分初始化和读写失败均关闭已拥有资源。候选 fresh-port／stage 的正负测试覆盖陈旧观察、错误身份／代次／token／operation、未绑定端口及禁止 stage。
- [ ] 依据固定 SDK 验证 ROM 四字节和 stub 两字节状态、寄存器返回值及响应关联；有效报文通过，错误长度／方向／操作码／状态、转义错误与超时拒绝。
- [ ] 实际私有文件为 0600、目录为 0700；碰撞、symlink、部分创建、短写和清理失败保留真实失败及原始证据，文件描述符无泄漏。
- [ ] 每 pass 覆盖恰好 32 MiB；若 window 为 1 MiB，则为 32 个窗口，不是 64 个。使用有界流式 sink，不物化完整镜像；raw、image、events、coverage、报告和清理空间全部计账并验证分类阈值和总阈值。
- [ ] per-RPC、pass、overall 和 cleanup 使用同一会话起点，虚拟时钟证明读阶段可超过 60 秒且仍受各时限约束；实际 RSS 测量与阈值故障测试、预期流式路径实测峰值留证，不将磁盘预算冒称 RSS 限额。
- [ ] 两份测试镜像逐字节与摘要比较，截断、不等、地址别名和覆盖缺口被拒绝；解析固定分区布局并输出 partition／NVS／LittleFS 区域身份及摘要。未能支持的格式或语义报告 UNKNOWN，不伪称数据保留通过。
- [ ] 报告精确符合原后端 stage schema，并携带不可变 coverage／资源／清理证据；最终 settings、runtime、数据及恢复结果不由 Host 推定通过，保持真实 UNKNOWN／restore_ok=false 语义。
- [ ] 精确命令与退出副作用、API `{0}` 证据、候选权限变化和旧租约接入方案形成可审查材料；不同作者独立审查固定提交、新包及 CLI 测试，未解决发现保持未通过。
- [ ] 受影响 Host／后端检查与 `python3 scripts/docs/check.py --markdown` 通过，固定交付、限制、失败和回退方案可追溯；PR 与 PR24 分开，云 CI 关闭，用户负责 merge。

## Exclusions and stopping conditions

- 本票不允许打开真实串口、读取 flash、SPI attach／geometry／RDID、RAM／stub load、RTC／RTS／application hello、restore、erase、flash、设备 lease 释放或修改；不签发、加载或运行真实设备 GO。
- 候选源码中可实现并离线测试上述入口，但不得将候选权限变化当作已生效的运行规则。实际设备后继由精确范围、独立审查和适用授权重新判断。
- 不改旧 immutable 记录，不恢复历史缺失证据，不夹带 firmware 产品变更，不新增调度器或聊天，不重启或等待无关的健康 P0 检查。
- 无法满足某项验收时保留失败与明确后继；需要改变数据、安全、公开契约或验收范围时，先提供具体可审查方案交 Tech Lead，其他独立离线工作继续。

## Comments

2026-11-10：Tech Lead 根据原 Orchestrator 的真实预审交付建立本离线修复票。预审 14 项观测捕获 12 类阻断，测试进程 exit 0 只代表复现采集完成，不是 backup PASS。Orchestrator 收件后补齐活动 Spec 的 ticket 索引并在版本化上下文中固定本票，再沿原入口准入；不将“已建票／已收到”当作实际 running。
