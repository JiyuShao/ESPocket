# 系统 Assistant 与真实能力集成

日期：2026-10-19。实施归属 [03](../issues/03-add-local-assistant-entry.md)、[04](../issues/04-enforce-user-goal-authorization.md)、[05](../issues/05-verify-cancellation-and-result-semantics.md)、[08](../issues/08-connect-a-voice-provider.md)、[09](../issues/09-connect-accepted-system-capabilities.md)。

## 源码结果

从独立工作区 `e297c5a` 及其 foundation 提交 `350e762`、`a1fa4e1` 精确移入 Assistant 会话、亮度确认和最近 10 个会话的有界持久归档；在当前 checkout 合并 System 生命周期、QS、Chat bridge 与底部状态。没有整体覆盖其他会话的 Launcher、Settings、Mario 或表盘实现。

28 个固定操作沿真实 Owner 接通。请求为单次严格 SAX 参数解析后的 enum/variant；业务结果为 typed facts，协议边缘才生成 JSON。App 受理、页面到达、偏好已保存/当前生效、重启请求/新启动证据分别表达。没有 GUI 控件探查或任意 Service 分发工具。当前远端没有可信 User Intent/网络去重身份，写入全部本机确认，不宣传网络 exactly-once。

Provider registration lease 与真实 Owner claim 共用撤销边界。旧 SDK 工具 handler 的 `this+name` 重新查找可能借新 Context，维护 MCP Utils 0.8.0 补丁改为捕获不可变 Custom Tool；旧 registration 的回调与旧文本订阅不能附到新会话。End 不等 Service、取消 queued；真实已提交工作继续发布 Owner 状态，结果不送入新 Session。Accepted 由 tick 主动观察且未终态不被 8 槽结果缓存淘汰。

Display 补丁 004 将取消检查移入现有输出 draw mutex 与状态 mutex，紧邻实际 HAL 写；PWR 的新 revision 在普通状态 fast path 前退休旧请求，AI 在途时不跳过必要物理恢复。Watch Face 使用同一异步存储序列，跨 Shell 在途回调继续有效，旧保存不晚覆盖新选择；不确定保存不声称已回滚。Card 复用真实异步 configuration store，完成/修复由常规 tick 发布，不依赖 Assistant Session 是否仍在。

Audio 语音启动依赖真实 Output reservation/Decoder `only_if_idle`，不停止或抢占已有 URL/Decoder，也不拿 PlayState 快照代替预约。`audio.stop` 仅为 URL/file AudioPlayback Stop 的真实请求确认；结果明确不影响 App/Agent Decoder。静音/音量经真实共享控制 Owner。Assistant 只增加一个 8 KiB PSRAM 栈 worker，命令队列 4；没有新增线程池。设备资源门槛尚未因此通过。

## 离线证据

以下命令执行真实生产方法/Adapter，并在明确边界使用 Service、FreeRTOS 或硬件替身；通过不表示云端或设备效果通过。

```bash
python3 -m unittest discover -s firmware/components/espocket_system/test -p 'test_assistant*.py'
python3 -m unittest discover -s firmware/components/espocket_system/test -p 'test_brightness_invocation.py'
python3 -m unittest discover -s firmware/components/shell_circular/test -p 'test_watch_face_preference.py'
python3 -m unittest discover -s firmware/runtime_apps/ai_chatbot/test -p 'test_system_assistant.py'
python3 -m unittest discover -s firmware/test/host -p 'test_mcp_custom_context.py'
python3 -m unittest discover -s firmware/test/host -p 'test_display_io_serialization.py'
python3 -m unittest discover -s firmware/test/host -p 'test_audio_output_reservation.py'
python3 -m unittest discover -s firmware/test/host -p 'test_patched_firmware_stage.py'
```

针对性回归覆盖：原始参数重复/未知/非法 UTF-8；真实 MCP callback Context 生命周期；确认后 lease 退休；worker 排队后退休；Brightness 实际读阻塞中撤权；已 claim 后继续发布；8 个 Accepted 不淘汰；不查询也由 tick 推进；旧文字 listener 拒收；Watch Face 跨 Shell 顺序、失败及提交失败；Display 原预检 RED 与输出锁内检查 GREEN；音频首次无 Idle 事件、URL 延迟/排队/暂停和 Decoder 占用。固定验收计划另有生产源码编译/流程 host 测试，仍不是设备证据。

原始临时日志位于 `/tmp/assistant-*-check.log` 与 `/tmp/mcp-context-{red,green}.log`，不提交。完整仓库检查、最终构建及设备日志由主协调在冻结后统一记录；本记录不预先认定这些门槛通过。

冻结前最后一次 `test_assistant*.py` 执行 6 项，64.775 秒通过；Brightness Invocation、Watch Face、固定 TestProtocol、MCP Context、Chat、Display RED/GREEN 与构建 profile 针对性检查分别通过。Chat 0.1.7 离线包为 89,118 bytes、32 成员，逐成员匹配维护源码，SHA256 为 `d26d490feaed7da2efe493aef6254893dce7fbfbd20b80ce2b8739d7ea6ddb6e`；这些是离线证据，不代表设备已经接收。

本轮文档状态复核保留 09 的 `ready-for-agent`：离线实现已完成，独占设备协调者有明确步骤继续完整构建与静音验收，不存在需要用户补充的需求信息。旧交接摘要中的 `needs-info` 不再描述当前状态。真实云端 MCP 在安静环境下后置，09 整票及其云验收项继续保持未完成。源码冻结和设备串口所有权不因本次文档核对改变。

## 单轮静音设备验收

只有设备协调者执行烧录和 USB；本 Agent 不持有串口、JTAG、reset 或 IDF 构建。Mario 主任务完成后才移交设备，禁止两个测试执行器同时控制输入。

1. 在独立构建输入配置开启 `CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST=y`，生成 test candidate。关闭普通回收实验；保持受维护产品依赖/资源。保留 LittleFS ROM、存档与用户数据，不能刷全新空文件系统。
2. 更新本地 Chat 内置包，使用完整备份与 `stage_local_runtime_apps.py --filesystem-only --update-builtins` 生成保留数据的迁移镜像；固件的精确内置成员摘要必须与已安装代码一致。只刷 App 而保留旧 Chat 代码不能验收这条桥。
3. Developer Mode 下通过现有 TestProtocol 发送 `acceptance.assistant`；hello 只有在该编译选项与 hook 存在时列出能力。命令没有任意 operation/args 参数，不启动 Agent、麦克风或播音。
4. 日志 `ESPocket.AssistantTest BEGIN` 后逐项 `PASS step=... operation=...`。固定用例读取原状态，经真实 Core Dialog/触摸输入确认写入：静音、亮度/音量、URL stop、超时、名称、时区、主题/语言、App/Settings/Home/Back、表盘、Card、息屏/唤醒，再恢复原亮度/音量/表盘/静音并回 Home。超时或未核实 Owner 仍可能完成时停止，不并发补写伪回滚；明确终态失败时取消旧呈现后尝试恢复。失败日志必须保留，不能算通过。
5. 检查最终 `PASS finite silent Owner suite`、实际截图/快照、持久值和启动资源日志。该计划恢复有效值，但写回可能创建原先不存在的默认偏好 key；不声称保留缺省 NVS key 元数据。
6. 最终独立构建关闭 fixture，刷回该普通候选；hello 不得出现 `acceptance.assistant`，复验 QS、Assistant 会话 attach/detach、导航、Mario 静音和重复打开等普通路径；Chat App 在静音窗口跳过。两个候选分别保留 input identity/manifest，不混用结论。

## 仍待验收

最终链接体积/Flash 余量、真实启动 internal/DMA/PSRAM 和 worker 高水位；实际触摸/PWR/未核实 AI 键接线；云端 MCP 自然语言调用、断线/重连、语音历史继续上下文；录音暂停/释放、打断、防回音和声学质量。固定 suite 不实际执行 restart；重启提交需独立确认并以新 boot 证明完成。安静环境不运行语音用例，不以编译、替身或本地 tool 调用替代这些证据。

只读核查真实锁定源码：`Base::do_activate()` 仅调用 `on_activate()`，XiaoZhi 的激活只进行 HTTP 账号检查；MCP engine 创建、工具生成与云端 chat 启动位于 `XiaoZhi::on_startup()`，其调用前 `Base::do_start()` 会启动 Decoder 与 Encoder。因此 Activate-only 可以不收音，但不足以验证云端 MCP。现有固定静音命令没有 Activate 或任意 Service 调用入口，本轮不通过 Chat Start 开麦来替代静音门槛，真实远端调用继续留待后续允许语音的验收窗口。


## 静音验收期间的 GUI 阻塞

v51 的确认后 Card 写入最终完成，但此前原始 synthetic input 已超时，本轮保持失败，未知终态时未并发 Home／恢复设置。真实 Shell LVGL 锁等待为 1,590,338／1,767,963 微秒，持锁工作仅 117／128 微秒，说明等待的是其他 GUI 绘制工作。输入 worker 单一 Owner 修复后仍复现，不能用放宽输入 deadline 掩盖。详细归因、真实 host 回归边界及后续 A/B 门槛见 [图像缓存记录](2026-10-19-image-cache-gui-latency.md)。

## 本地 Session 的 Voice 按需绑定与 fixture 资源观测

2026-10-19 后续离线修复：真实 `AssistantRuntime` host 复现发现，仅启动、attach、本地 End 和退出也会提前 bind AgentManager、轮询四个状态 getter，并发送 Stop。压缩 queue tick 的最小 RED 得到 `binds=1 queries=110 controls=1`；它证明调用模式，不代表设备每秒调用频率。GREEN 的相同本地路径为 `0/0/0`。这一修复减少无 Voice 需求时的服务负担，不证明真实 Voice 使用后的 AgentManager 调度超时已解决。

Voice lease 改为首次明确 start/resume 时取得。本地 Session、历史和 capability 不依赖该 lease；attach 就绪只依赖真实历史加载。首次 Voice 必须通过真实 `GetGeneralState` 的 Stopped／Initialized／Activated 或明确 No active agent 边界，才建立 Session 文本订阅，随后 Activate、注册 Provider、Start。外部 Started、状态查询 timeout、bind 失败均不当作已暂停，也不抢占已有 Agent。真实非运行边界会清除过时 started 投影；发布新订阅前在 shared mutex 下复核 Session。已经请求 Voice 后保留观察与失败恢复，不因 End 而释放 lease 来掩盖不确定 Stop。本地控制文案只说明本 Session 未启动 Voice，不推断其他 Audio Owner 没有播放。

资源 probe 只编译于 `CONFIG_ESPOCKET_ASSISTANT_ACCEPTANCE_TEST`。Assistant worker 和 Card storage worker 使用 `uxTaskGetStackHighWaterMark(nullptr)` 自采样；锁定 ESP-IDF API 返回 bytes，预算分别为 8192 与 6144 bytes。每个 worker 最多 32 条，预留的 terminal 类槽可以被 session_end 消耗，不保证最终 worker_exit。Card 样本附独立 worker instance，保存后和退出样本在其状态锁外采集。普通 host、ESP 平台下选项未定义与显式 Off 均保留回归。

固定 suite 在 begin／terminal 读取 INTERNAL|8BIT、INTERNAL|8BIT|DMA、SPIRAM|8BIT 的 free、largest block 和 minimum free。能力池互相重叠，不能相加；历史 minimum 不是三个池同一瞬间的峰值，也不重置已有 heap 统计。suite terminal 在异步 End 处理之前，不是历史保存完成证明。

增加 fixture-only、最多 8 次的 `LOCAL_END_DRAINED`：真实 worker 处理 End 并尝试保存后，在 shared/jobs mutex 下确认 session=0、从未请求 Voice、history_saved 且无 dirty、没有 queued/running Owner jobs，也没有正在 Core 执行的结果发布，无 pause/end 标志且实际 queue 为空才记录。Core 从 jobs map 取出完成项并不等于结果已发布，因此额外 fixture 计数覆盖完整 Owner.complete 及结果处理窗口；回调期间不持 jobs mutex。RAII 在收集前安装，每次 push 成功后锁内计数再 erase，覆盖收集中途分配异常和回调异常／提前退出；释放计数同时保留失败事实，不能转成已排空。fixture 在释放计数前还清理已收集的工作引用。

这个 marker 只证明该观测瞬间的 Assistant 本地处理已排空。它不替代每个外部 Owner 的异步 terminal、Recorder／Encoder 释放、系统全局音频静止或未来不会收到新请求。必须核对该轮固定 suite 正常终态和对应本地 marker 两个事实，才可将同 boot 的 App 回归接在这次本地 End 之后；不能只等待 finite PASS、Home 或固定时长。Core 在 dispatch End 后才打印 finite 终态，另一核的 worker marker 可能先于这行文本；执行器应从该轮 BEGIN 起收集并关联当前唯一正常 End，不能硬编码两条日志的文本先后，也不能沿用上一轮 marker。该关联依赖当前独占、串行、单轮固定计划，不是通用跨轮 End ack。历史保存失败、Owner.submit 阻塞、Owner 完成但未发布以及实际 Owner.complete 阻塞时，host 均验证不能提前记录；真实 Voice 使用的旧 lifecycle 用例明确验证排除 local marker。

离线完整组合在 `/private/tmp/assistant-resource-candidate-v53/ready.json` 固定 12 个来源及逐文件 hash，full patch SHA256 `d427fe9786bcb2bbf138fb00cb71de15e5ccd7b5fb4ff39974a1e81cf82f086d`。资源补丁以新的 lazy Voice runtime 为基线，旧 v52 三文件 baseline 不再适用。移除 `[DEBUG-gui-v50]` 的 LVGL 等锁、触摸阶段及表盘临时 trace，保留原本的锁、触摸注入和取消操作。

本批 host 证据：runtime 原有生命周期与新增 lease 检查通过；fixture On/Off、实际查询失败计数、32 栈样本／8 drain 上限、迟到 Owner 与保存失败通过。最终 publication 增量在 tmp 的现有 resource targeted 测试执行三个真实 C++ binary，25.879 秒通过。navigation 5 项 44.642 秒、acceptance 2 项 7.689 秒通过；acceptance On 精确核对 4 个 suite 各 begin/terminal 的 24 次 heap 读取，Off 禁止包含 heap probe header。DEBUG 清理后的实际 System touch ASan/UBSan 1 项 1.649 秒、Native pointer 4 项 3.702 秒通过。正式主树初批 runtime 3 项 41.793 秒通过；含最终 publication RAII 与 ready.clear 的主树 resource targeted 执行同样三个真实 C++ binary，25.298 秒通过。12 文件最终 hash 已逐一复核并保存在 `build/assistant-lazy-resource-20261019/source-freeze.json`，review 元数据在同目录 `reviewed-inputs.json`。统一 fullcheck、完整构建及设备证据仍由主协调记录。

v52 保留失败：Tiger 后确认锁等待较 v51 减少、Card 步骤可完成，但 110253ms synthetic input timeout 发生在稍后的表盘恢复确认期间，之后的迟到步骤／finite PASS 不覆盖该次失败；本批不提前勾选真机、资源或普通 fixture-Off 候选验收。无 Recorder／Encoder 操作、PCM 读取、云端语音或 Chat 真机测试；板级 HAL 初始化本身可能启用 RX，不能据此宣称底层从未启用 RX。
