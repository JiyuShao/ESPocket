# 2026-11-08 — retained command closure 契约缺口与最小恢复路径

## 范围

本记录只绑定设备 `espocket-s3-a0f262e30b68`、generation `12`、operation
`operation-2b02d9a639d747568943dd1ca4b20b57` 及历史 attempt
`device-attempt-980cf7b0fd6f45b7b012e2f262e28222`。不创建新 attempt，不打开串口，
不改写 SQLite、lease、release 或设备数据。

## 已确认事实

- 不可变 attempt 记录
  `.agent-runtime/records/device_attempt/device-attempt-980cf7b0fd6f45b7b012e2f262e28222.json`
  的 SHA256 为 `2ff2330f3dfcf4f99a558aea6d94a1b117e9d7c89367808929c656845bf48011`。
  其中 `status=FAIL`、`cleanup_ok=true`、`process_group=54546`、
  `ended_at=2026-11-07T19:57:03+00:00`、`returncode=1`；失败发生在固定 host
  drift，记录没有 query/report 成功证据。
- 用户授权的 elevated 只读核验：`ps -p 54540,54546` 无输出且 exit 1；完整
  `ps` 精确 PGID 54546 无成员；`lsof -- /dev/cu.usbmodem101` 无输出且 exit 1；
  `lsof -p 54540,54546` 无输出且 exit 1。该事实只证明当前可见 host 状态，不能
  追溯证明历史 detached descendant 已闭合。
- `device.py reconcile --mode external` 真实返回：
  `Retained command has no trusted descendant closure; strict absence wait denied`。
- `reconcile --mode historical-unknown` 的现有入口要求四项不可变输入：
  `native`、`operator_report`、`operator_thread_id`、`reason`。其中 report 还必须
  绑定 `historical_observation_input`，并具备 `schema_version=1`、
  `role=device_operator`、`thread_id`、owner/generation、
  `execution_closure=unknown`、`observed_at`、`known_descendants[]`、至少一个
  `passive_outputs` 文件引用；native 必须是同一 Device Operator 的 completed idle
  turn，并在 command output 中携带 report SHA。当前工作区和原生聊天没有受支持的
  文件收件桥来产生这两个文件，因此不能合法提交历史等待回执。

## 最小受限修复方案（只修入口契约）

新增一个受管、只读的 `device.py operator-observation` 入口，职责仅为把真实的
Device Operator completed-idle native turn 和同轮 elevated `ps/lsof` 原始输出封装
为现有 historical-unknown schema；它不调用串口、不创建 attempt、不写 lease。

入口必须：

1. 以两阶段入口接收 provisional report，再校验现有 native evidence envelope 的
   完整路径、operator thread ID、command-turn ID 和 output 中的 report SHA；拒绝
   `active`、`inProgress`、跨线程或过期 envelope。`notLoaded` 仅在快照已物化、
   最新 turn completed 且无 in-progress item 时保留原始状态并窄兼容。
2. 在同一个受管调用中采集目标 device/gen/op 的 `/bin/ps` 全表和
   `lsof -- /dev/cu.usbmodem101`，保存为不可变 raw files；报告只允许声明
   `execution_closure=unknown`，绝不把 `cleanup_ok` 或当前空 FD 升级为历史 PASS。
3. 由固定函数生成 report：保留 `historical_observation_input` 的 binding，填入
   `known_descendants`（只能来自真实 native/operator 输出）、`passive_outputs`
   引用及 fresh `observed_at`；report/native/raw 的 SHA 全部写入一次性 envelope。
4. 仅把生成的 envelope 交给现有
   `reconcile --mode historical-unknown`；现有 `_historical_operator`、
   `_absence_probe`、freshness、generation、operation、UNKNOWN 保留和 release 禁止
   规则继续作为最终门禁。任何字段缺失、历史 attempt 晚于 observation、endpoint
   可见、进程表异常或 native 变化均返回 BLOCKED，保留 recovery/UNKNOWN。

这条修复不应放宽 `run --recovery` 的 stage allowlist，也不应让 `security-monitor`
绕过 `confirmed-stopped`、新 attempt 或 physical serial gate。它只补齐真实 native
终态到现有 historical-unknown schema 的收件路径。

## 独立离线复验要求

本轮已加入 `scripts/agents/operator_observation.py` 两阶段窄桥及其离线单测：
`prepare` 只写 provisional report，真实 Device Operator 在同一线程执行无串口的
marker 命令后，`finalize` 才接收 fresh read_thread。桥只接受
真实 native turn 已经输出的精确 report-SHA marker；缺 marker 会返回 BLOCKED，绝不
追加伪造 commandExecution。`completed_device_observer` 仅增加了
对原始 `thread.status.type=notLoaded` + completed/no-inProgress 快照的窄兼容，仍保留
freshness、thread、turn、marker 和 UNKNOWN 全部门禁。当前真实 read_thread 末条没有
该 marker，因此本轮仍只能 BLOCKED，不能生成可消费的 historical receipt。

在任何真机动作前，独立 reviewer 应在隔离临时目录运行：

- native envelope：completed idle、同 thread、output SHA 与 report SHA 一致；
- report schema：上述全部字段、binding、generation/op/device 精确匹配；
- raw ps/lsof：文件 hash 与 envelope 一致，模拟 live PG、detached child、端口占用、
  stale/future native、跨 thread、report symlink/tamper 均必须 BLOCKED；
- CLI：合法输入只产生 `device-historical-unknown-wait`，lease 仍 active、
  `state=recovery`、`restore_ok=false`、`preflight_ok=false`；绝不生成 attempt、
  不调用 serial、不能 release；
- 运行 `python3 -B -m unittest scripts.agents.tests.test_device scripts.agents.tests.test_control`
  （在允许 `/bin/ps`、`lsof` 的受管 host 环境中）并保存原始 exit/output。

在该入口和独立复验交付前，当前 operation 必须保持 active、`recovery/UNKNOWN`，
不得再次尝试 query-only reopen；已批准的 query 授权仍未消耗。

## 本轮实现与收件状态

- `scripts/agents/operator_observation.py` 已实现两阶段 `prepare`/`finalize`：只读
  Store，精确绑定 device/generation/operation/retained attempt，固定
  `known_descendants=[]`，finalize 只接受真实 completed commandExecution 中的
  exact `ESPOCKET_DEVICE_UNKNOWN_OBSERVATION_SHA256=<report_sha>`，不注入 marker。
- `scripts/agents/control.py` 仅窄兼容 `thread.status.type=notLoaded` 且 completed
  turn、无 inProgress turn/item 的 native envelope；原始状态保留，其他 freshness、
  marker、UNKNOWN 规则不变。
- 独立 reviewer 复审 bridge 3/3 tests 通过；全套 139 tests 仅一个既有离线环境相关
  失败，未访问真实串口，未修改设备账本。
- 已生成 provisional report：
  `/private/tmp/espocket-single-stub-backup-20261107-f31185aa/device-attempt-1107/security-monitor-1108/provisional-operator-report.json`
  SHA256 `5e4e56aa8dcde358a707ec38badc529c81c6ddf0b83626e3c2de4d160c364f14`。
  当前原生读取 turn 没有该 marker，finalize 仍应 BLOCKED；不得把 provisional 或
  historical wait 当作 query admission。
- 向原 Device Operator 线程发送纯本地 marker 命令的受管消息被自动审批拒绝，当前
  未产生新 native turn。最小后继是获得对该精确线程的直接消息授权后，由其运行一次
  无串口 `printf` marker，再 read_thread、finalize、独立复核，最后才可进入唯一
  security-monitor query；在此之前 operation active、`recovery/UNKNOWN` 不变。
- 用户授权转交后再次尝试向精确线程 `01a1b6b3-b493-78e3-9299-828424ec072b`
  发送 marker 请求，受管消息入口返回 `thread not found`；活动和归档线程索引中也
  不再存在该目标。没有发送到替代线程，没有伪造 native 回执，没有执行 query。

## 唯一 query-only 后继结果

- 原 Device Operator 通过 collaboration 原生 followup 恢复，执行了唯一批准的本地
  marker；read_thread 收到 completed/idle turn
  `01a1b823-532b-7d33-a0bb-79e109e662f9`，native envelope SHA256
  `d138ae9cc0d73c1e08979d44ce29e2e7079082a6d19b126b01777b0ea48cd929`。
- fresh `/bin/ps` 与 `lsof -- /dev/cu.usbmodem101` 均无旧 manager/PGID/FD；随后唯一
  security-monitor attempt
  `device-attempt-95bdc963d2cc45c598c702bfe2f6a9ab` 真实打开串口并在首帧失败：
  `Refused: unexpected non-SLIP byte; no discard/resync`。
- 不可变 attempt SHA256：`ed4945a246575ab4217fd4cb932ef5af2e499d9227e60f7df707bad6246dce8d`。
  Report `security_bytes=0`、所有 forbidden-stage counters 为 0、
  `cleanup_status=CLOSED`、`occupancy_unknown=true`、`restore_ok=false`、
  `final_settings=UNKNOWN`；rx/tx raw 分别为 1020/46 bytes。未执行 backup、verify、
  flash、erase、eFuse、network、release 或自动重连。设备继续 `recovery/UNKNOWN`，
  `preflight_ok=false`、`restore_ok=false`。

## 离线字节分析与后继决定

- `rx.raw` 共 1020 bytes，`0xc0` 出现次数为 0，全部为可打印 ASCII/CRLF。前缀和
  尾部是运行中固件的 `HalIface`、SNTP/NTP 日志（例如 `Network:SntpClient`、
  `pool.ntp.org`），不是 ROM SLIP 响应；`tx.raw` 仅 46 bytes，为一次带 `0xc0` 包围的
  ROM sync request。已证事实是“打开的是应用日志流，未收到 ROM SLIP sync”；不能由此
  推断 secure boot、flash encryption 或设备身份状态。
- 固定 adapter 的 `read_frame` 在首字节不是 `0xc0` 时按设计立即报
  `unexpected non-SLIP byte; no discard/resync`；它没有丢弃、重同步或第二次读取。该
  no-discard 契约本轮无需改变，且不应以自动重连掩盖错误。
- 最小离线修复是增强失败分类/报告（记录 `rx_prefix`、ASCII boot-log 判定、
  `rom_sync_observed=false`、`query_sent=false`），并保持一次 open、一次 close、
  UNKNOWN 结束；不修改接收契约、不增加重试。若要再次物理连接，必须由用户另行决定
  一个硬件/ROM-entry 修复假设（例如先验证实际 reset/bootloader 控制线能进入 ROM，
  再执行同一一次 query），并重新批准新的物理 attempt；当前数据不足以选择具体脉冲或
  宣称设备已进入 ROM。
