# Execution Status：执行事实记录

记录、查询具体 Host、集成、设备或人工工作的执行状态时使用本协议。固定版本入口为 `scripts/agents/run.py execution-status`，独立模块入口为 `scripts/agents/execution_status.py`；准入与协调权沿[项目团队入口](team.md)读取现有后端与职责。状态记录复用同一 Store/journal，只追加 `execution` 不可变记录。

## 操作顺序

1. 先查询 `history`，核对原票、当前 coordinator owner/generation 与最后一条记录 ID。历史查询返回已记录的观察，不推断当前进程、设备或人工活动。
2. 新工作以唯一 execution ID 创建 `planned`，绑定 `.scratch/<effort>/issues/<ticket>.md` 的路径、SHA256 和活动类型。每次转换写明观察限制。
3. 既有准入权威完成 claim 后，引用该 claim 转为 `ready`。核对 active、原票路径与哈希、claim owner/generation 和 coordinator generation；引用不授予新的执行权或资源。
4. 原生绑定权威取得 fresh native snapshot 后，使用同一 claim 转为 `running`。只有绑定的 Agent thread/turn、工作目录与快照相符才可记录。
5. 有受支持的不可变结果时记录 `succeeded` 或 `failed`；缺证据、换代或外部变化时记录 `blocked`／`stale`，填写原因、责任方、下一步、恢复条件。完成标准是新记录已返回，history 中前态链连续且原有资源占用保留。

```sh
python3 scripts/agents/execution_status.py --root "$REPO" history --execution work-example
python3 scripts/agents/execution_status.py --root "$REPO" transition \
  --owner "$OWNER" --generation "$GENERATION" --execution work-example \
  --to planned --expected NONE --ticket .scratch/042-execution-status/issues/01-execution-status.md \
  --activity host --limitation '仅记录授权范围内的执行观察'
```

后继转换的 `--expected` 必须是最后一条不可变记录 ID；`--claim` 用于 ready/running，终态使用 `--evidence-kind check|integration` 与 `--evidence-id`。阻塞分支使用 `--reason`、`--responsible`、`--next-action`、`--recovery-conditions`。其余参数由 CLI `--help` 查询。

## Develop 后端与只读概览

`run.py` 保留 develop 的协调、任务、集成、设备、control 和原有概览入口；execution-status 加载本仓固定模块，复用现有 Store。观察路由在 Store 初始化前分派，既有资源、任务与发布权威仍由原后端持有。此接入不增加发布阶段、execution-lock 或第二套调度器。

```sh
python3 scripts/agents/run.py --root "$REPO" execution-status history --execution work-example
python3 scripts/agents/run.py execution-status --root "$REPO" history --execution work-example
python3 scripts/agents/run.py --root "$REPO" overview --executions
python3 scripts/agents/run.py overview --root "$REPO" --executions --execution work-example
python3 scripts/agents/overview.py --root "$REPO" --execution work-example
```

观察入口的 `--root` 可在 route 前或后提供一次；重复或冲突 root 显式报错。省略 root 时沿 develop 习惯使用工具所在 checkout 的 ROOT，不使用调用者当前工作目录；经 Git common directory 解析到同一 primary journal。原独立 execution_status CLI 仍要求显式 root，其 history 保留 Store 既有初始化行为。需要保证只读时使用 `overview --executions` 或独立 overview CLI。

`run.py overview [--output PATH]` 继续生成原有 Matt／资源／设备概览的 HTML 或 Markdown 文件；`--executions` 显式选择只读 execution JSON，不能与 `--output` 同用。`--execution ID` 仅在 execution 模式有效；独立 `overview.py` CLI 只提供该 execution 只读模式，原 `generate`、`project`、`markdown` 和 `html_view` API 保留。

execution 概览先确认 primary 已有 `state.sqlite3`，再以 SQLite `mode=ro`、`query_only` 和同一读事务读取索引。公用校验绑定每条实际 SQLite kind/id、payload 身份与 canonical 不可变记录完整内容，再由 history 核验链。两个入口均拒绝借用其他 ID/hash 的索引别名，损坏保持原样并交协调权威核查。无 journal 时返回错误且不创建运行目录或数据库；已有空 journal 返回空列表；指定不存在的 execution、损坏索引／记录／链或未知状态均返回错误。数据库索引在一次查询中保持一致快照；外部不可变文件的校验仍可能因同时篡改而失败。

输出每个 execution 的最新 `record_id`、`revision`、`recorded_status`、原票、活动、`recorded_at`、`observed_at`、coordinator owner/generation、准入引用和原有限制。running 的 observed_at 是原生快照时间，其余状态使用该记录时间；查询时间单列 `queried_at`。`recorded_status` 表示保留的历史观察，即使是 running 也不宣称当前实时活动；execution 概览不推断 Matt Status、候选发布状态或设备 PASS，也不改任何旧行、事件、资源和原票。

## 状态与转换

| 状态 | 事实边界 | 允许后继 |
| --- | --- | --- |
| planned | 原票与工作类型已绑定；尚未声称准入或执行 | ready、blocked、stale |
| ready | 当前代 active claim 准入已核对 | running、blocked、stale |
| running | 在观察时间，绑定的原生 Agent turn 正在活动 | succeeded、failed、blocked、stale |
| blocked | 有明确障碍、责任与恢复条件 | ready、stale |
| stale | 旧观察或输入需重新核对 | ready、blocked |
| succeeded | 受支持 receipt 记载的动作成功 | 无 |
| failed | 受支持 receipt 记载的动作失败 | 无 |

每次写入在同一 SQLite 事务内校验当前 coordinator fence、前态 CAS、转换与证据，再追加唯一 ID 的记录。旧 coordinator 无法写入；新 coordinator 接管旧代 execution 时，先显式 stale/blocked，再用当前代 active claim ready，重新观察 running。旧 running 不能被新代次直接认领为终态。claim owner/generation/coordinator_generation 在准入后变化时也拒绝终态。

原票路径与原始哈希、活动类型在同一 execution 内固定。原票被外部修改后可记录 stale 并保留新旧哈希；恢复范围变化时创建新的 execution。查询不改原票；这些状态不映射 Matt triage Status。

## 证据边界

running 读取既有 claim 的 native evidence 引用，验证原始文件哈希及其 snapshot schema、UUID、turn、active/inProgress、未完成且无错误、实际 worktree。观察时间允许最多 300 秒历史和 30 秒时钟超前。证据生产者及 claim 的绑定仍信任既有原生绑定权威；SHA256 证明被引用字节，不能证明生产者身份或持续活动。running 表示当时 Agent turn 活动，不能推断 subprocess、串口或人工动作正在发生。

终态仅解析 journal 索引的 canonical `check`／`integration` 记录，校验不可变文件哈希、索引与文件内容一致，以及非空实际 argv、整数退出码、带时区的起止时间和每个日志的 SHA256。

- check 可由 checker provenance 的 claim ID 直接关联，commit 须等于该 claim baseline；也可经不可变 delivery 的 claim ID 关联，check commit 须与 delivery commit 一致，delivery claim generation 须与准入一致。
- integration 须关联 admitted claim，initial_commit、worktree 和 coordinator generation 与 claim 相符。
- succeeded 要求 check=`passed` 或 integration=`integrated`、所有命令退出 0，记录及结果均无 error、timed_out、interrupted、cleanup_error、cleanup_unknown。
- failed 要求 check=`failed` 或 integration=`needs-owner-resolution`，至少一个实际非零退出码；cleanup_unknown 保持阻塞，交由既有责任方恢复。

receipt 证明其历史动作。direct checker receipt 的既有 schema 没有 claim generation，适配器只核对 claim ID 和 baseline；它不证明重新准入后重跑。需要证明新一轮动作时，由既有执行权威提供新 claim／新 receipt，再创建相应 execution。

host/integration 的终态只表示所引用动作的结果，不自动表示产品验收、部署、发布或 Matt ticket 关闭。device/human 同样可记录准入、Agent 观察和阻塞；现有 device_attempt 缺少安全的 claim 关联，人工标签也不是受支持终态证据。设备 PASS、恢复状态、人工完成仍由其原有权威判断；缺少适配器时保持 blocked/stale。

## 持久性与恢复

本模块只追加自己的记录与事件，保留原有 claim、operation、device、锁、原票及其他不可变记录。任何状态都不释放资源、不启动工作或新调度器，也不回填或迁移旧记录。首次打开尚无 journal 的仓库会沿 Store 的既有行为初始化 journal；日常使用应指向已有后端所在仓库。

Store 的文件写入与数据库提交不是跨介质原子操作：事务失败可能留下未索引的 orphan 文件。保留该文件并交协调权威核查；history 只读取索引记录，不自动导入、删除或修复 orphan。所有通常校验均在唯一 save_record 前完成；使用唯一记录 ID 避免覆盖已有字节。校验失败保留当前执行前态，由调用方查询 history 后决定恢复动作。
