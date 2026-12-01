# 交互自动化测试协议（目标 v1）

本文定义主机 Test Driver 与 ESPocket Test Adapter 的开发协议语义。实施见[交互自动化工作项](https://github.com/JiyuShao/ESPocket/issues?q=is%3Aissue%20%22.scratch%2F012-test-automation-contract%2F%22)，Owner 见[交互自动化架构](../design/architecture/08-interaction-test-seam.md)。当前源码已接入 USB 准入、`hello`、只读 `snapshot`、`stimulus.powerShort`、`stimulus.touch` 、`release`、`screenshot` 与 `screenshot.read`；设备支持能力仍以其 `hello` 为准，源码构建不等于已刷写或真机通过。

## 当前 USB 帧格式

USB Serial/JTAG 上的测试帧是以 `@ESPTEST ` 开头的一行 JSON，普通串口日志没有这个前缀。

Adapter 在每个响应前写入换行，隔开尚未结束的普通日志行；Driver 忽略空行，但只接收行首带前缀且 request_id 匹配的响应。

Adapter 安装 USB 驱动后，将控制台 VFS 切换到同一驱动发送队列；停止并卸载驱动前恢复直接控制台输出。普通日志不能通过硬件 FIFO 绕过响应帧队列，否则 ISR 输出与直接写入会交叉破坏 JSON。

请求示例：

```text
@ESPTEST {"version":1,"request_id":42,"op":"hello"}
```

响应带相同前缀，包含 `version`、`request_id`、`ok`。成功的 `hello` 还返回 `image_identity`（当前为 ESP-IDF 保存的 ELF SHA 前 9 个字符）与 `capabilities`；错误响应带 `error_code`。当前版本号为 `1`，接入当前 System 后能力列表含 `hello`、`snapshot`、`stimulus.powerShort`、`stimulus.touch`、`release`；未绑定的能力不公布。未实现的操作返回 `unsupported`；开发者模式关闭时，版本正确的命令返回 `developer_mode_off`。重叠的协议调用或未完成触摸/PWR 占用期间的新刺激返回 `busy`；两类输入使用同一槽位。帧长上限为 1024 字节，超长帧被丢弃并返回 `bad_request`。开发者模式开关位于设备 Quick Settings，默认关闭并保存到 NVS。

## 准入与传输

- 正式固件可以包含 Test Adapter。设备上的开发者模式默认关闭并持久保存；关闭时测试命令不执行。
- 首版使用 USB。开启开发者模式后无需每次连接再确认。Wi-Fi 通道以后另行设计，不改变 Owner 语义。
- Test Driver 与设备协商协议版本和能力。未知版本或命令明确失败，不尝试猜测参数。
- 同一设备一次只接受一条刺激序列；快照读取不修改产品状态。
- 主机记录镜像 identity、设备 ID、协议版本、attempt、输入类型与完整日志。原始日志不进入源码树。

## 最小命令语义

| 操作 | 参数类别 | 成功含义 | Owner |
|---|---|---|---|
| `hello` | 协议版本 | 返回固件 identity 与支持的命令能力 | Test Adapter |
| `stimulus.touch` | tap / swipe 的坐标、轨迹与时长 | 输入已送入正式输入处理入口；不表示导航已经成功 | Display / Shell |
| `stimulus.powerShort` | 无 | PWR 短按语义已送入 System；不证明 GPIO 链路 | System |
| `snapshot` | 无 | 返回同一时点的只读 Owner 状态和单调序号 | Shell / Navigator / System |
| `release` | 无 | 清除注入触摸与待消费输入；重复调用安全 | Test Adapter |

触摸序列结束、超时、失败或 USB 连接断开时都必须释放注入状态。Test Driver 发送刺激后等待快照序号前进和目标状态出现，不凭一条“输入成功”响应、固定 sleep 或日志文案判定用例 PASS。

## 当前 PWR 排队与释放

```text
@ESPTEST {"version":1,"request_id":44,"op":"stimulus.powerShort"}
@ESPTEST {"version":1,"request_id":45,"op":"release"}
```

PWR 成功响应仅表示已排队。USB worker 不直接执行导航；System 在既有 App 输入任务中调用与物理 PWR 相同的 `handle_power_short_press`。同一次 tick 同时收到物理和合成短按时合并成一次语义处理。合成输入不能证明 GPIO 链路。

PWR 槽位从排队到 Owner 调用结束保持占用。`release` 可重复取消尚未执行的输入，但不会撤销已经开始的 Owner 调用，也不会提前释放正在执行的槽位。System 消费时检查 1000 ms 排队期限，过期输入取消并记录警告，不补发迟到短按。Driver 应通过最终快照判断状态，不把 ACK 或 `inputBusy=false` 单独作为 PASS。

物理 USB 断开、响应写入失败、Adapter 停止和开发者模式关闭都会清理待执行 PWR。USB Serial/JTAG 的连接检测依据物理连接；SOF 连续缺失 200 ms 才确认断连，避免忙碌渲染中的短暂 SOF gap 清除正在下载的截图。连接检测不能检测线缆仍连接时主机关闭串口；Driver 应显式 `release`，未消费输入还受排队期限保护。关闭开发者模式后协议命令被拒绝，内部清理仍执行。PWR 排队同时保存导航任务 token，消费时 token 已变化则丢弃，不对新的 App 任务执行旧输入。

## 当前触摸轨迹与清理

坐标是 Display 输出的整数像素。tap 与 swipe 都使用 `points` 数组，不发送 Surface 或 Page 目标。tap 示例：

```text
@ESPTEST {"version":1,"request_id":46,"op":"stimulus.touch","points":[{"x":233,"y":233,"elapsedMs":0,"pressed":true},{"x":233,"y":233,"elapsedMs":80,"pressed":false}]}
```

swipe 至少增加一个移动中的按下点：例如从 `(233,350)` 按下，在 160 ms 移至 `(233,150)` 并保持按下，在 240 ms 于同坐标松开。轨迹有 2–16 个点，首点时间为 0 且按下，仅末点松开；末点坐标必须与前一点相同。时间是相对首点的非负整数毫秒，相邻点间隔至少 40 ms，总时长最多 2000 ms。坐标必须位于实际输出范围内。超长 JSON 仍受 1024 字节帧上限约束；点数上限不保证任意序列能装入单帧。

ACK 只表示校验后预留了共同输入槽位；worker 按时逐点调用 Display 注入，并把同一轨迹转换为 Shell 正式仲裁事件。转换读取当前 Display 的方向与边缘配置，不复制导航规则。注入期间忽略硬件 Shell 手势事件，Display override 同时覆盖 LVGL 的触摸快照；不要混用人工触摸与合成序列。物理 PWR 仍有优先权，会取消未完成触摸。

末点 release 后保留至少 40 ms，再清除 override。调度延迟不把多个点挤在一次 tick；仍有未发送点且超过声明总时长加 500 ms 则取消，不补发迟到点。末点已发送后，延迟的清理保持正常 release，不再报告未完成轨迹超时；清理成功前仍占用输入槽位。App 任务 token 变化、息屏、关闭开发者模式、物理 USB 断连或响应写失败同样取消。`release` 在输入 worker 上重复安全；取消先清除 Shell 未消费 intent 和 pull 状态，并重置 LVGL 按压，再清除 Display override，避免用正常 release 提交 Launcher 返回或按钮点击。已经执行的导航和业务动作不能撤销。

清理失败返回错误并保留 inputBusy，后续 tick 或内部清理重试；Adapter 停止时最多重试五次并记录失败。Driver 不能把清理错误当成空闲，也不能忽略日志中的 tick/停止清理失败。USB API 无法检测仅关闭主机串口，仍应显式 release；轨迹绝对期限限制遗留注入。重启后旧内存序列及 override 不恢复。上述处理已接入源码，LVGL 实际点击、屏幕反馈与设备上的断连行为还需 Driver/真机证据。

## 快照契约

最小快照包含单调 `seq`、Home Space `surface`、`display` 开关状态、`foregroundAppId`，以及前台 App 的 `pageId`、`canBack`、`backPending`。无前台 App 时页面字段为空。新增 `navigationAvailable` 布尔字段：有真实导航接入时为 true；仅已被 Core 准入的开发者兼容旧包可以为 false，此时返回真实 `foregroundAppId`，`pageId` 为空且 Back 字段为 false，不伪造 Root。其他导航读取失败仍返回错误。Page ID 来自 App 安装声明和 ESPocket 唯一导航栈；测试协议不暴露页面参数、表单内容、私有控件树或整条栈。

当前请求为 `{"version":1,"request_id":43,"op":"snapshot"}`，仍使用 `@ESPTEST ` 行前缀。成功响应的 `snapshot` 对象包含上述七个字段及 `inputBusy`；后者表示 触摸序列占用、PWR 已排队或 System 正在消费，不表示页面转移已完成。布尔字段是 JSON boolean，身份是 string。`surface` 使用 `watch_face`、`launcher`、`quick_settings`、`shell.battery`、`shell.brightness`，表示 Shell 持有的 Home Space Surface；前台完整 App 存在时，它是保留的底层 Shell Surface，App 是否前台以 `foregroundAppId` 判断。无 App 时两个 ID 是空字符串，两个 Back 字段为 false。

System 的 USB reader 使用单容量 Owner 快照队列：传输线程提交，既有 App Owner tick 在处理 PWR、Runtime 导航和 Card 动作后执行真实采样。请求最多等待 2 秒；Owner 不可用、队列关闭或读取失败仍返回错误，不使用旧快照或自动重试。

`seq` 从 Adapter 本次启动后的 1 开始，仅成功采样递增；重启或 Adapter 重启后建立新的采样序列。Owner 读取失败、普通 App 未绑定 Runtime Page 或读取期间前台/Surface/显示状态改变时返回 `invalid_state`，不伪造 Root、不带成功快照。Settings 实时通过官方 GUI 任务读取 Flow；USB worker 不从 raw GUI 回调访问它。设备能力以它的 `hello` 为准，各 App 模型的设备证据由对应 ticket 记录。

Home Space 的 `surface` 至少能区分 Watch Face、Launcher、Quick Settings 和具体 Card 身份。需要验证 Launcher 顶部拉伸时，Shell 可提供只读滚动到顶和拉动阶段；这些是 Owner 的交互反馈事实，不由 Test Driver 复制。Launcher 滚动与拉动阶段的扩展字段仍待输入路径实现时定版。

## 最终渲染画面截图

设备 `hello` 同时公布 `screenshot` 与 `screenshot.read` 后，主机才能请求截图。`screenshot` 无参数，在 LVGL 锁内触发整屏同步刷新，捕获 RGB565 部分刷新块，并检查逐像素完整覆盖；包含 App、底层与系统提示层。只支持 RGB565、partial 模式、零旋转和零偏移，其他配置返回 `unsupported`。息屏返回 `invalid_state`，输入占用返回 `busy`；截图不会自动唤醒或执行导航。

成功响应的 `screenshot` 对象包含 `capture_id`、`width`、`height`、`size`、`format: "rgb565le"` 与原始像素的 `sha256`。主机随后发送 `screenshot.read`，参数为相同 `capture_id`、从零开始的字节 `offset` 和 1–512 字节的 `length`；响应顶层返回相同 ID、offset 与 `pixel_hex`。请求越界返回 `bad_request`；失效 ID 返回 `invalid_state`。RGB565 数据在面板传输字节交换之前捕获，按小端解码。

每次新截图替换旧缓存，单帧约 424 KiB（466×466），保留最多 60 秒；USB worker 定期清理过期帧。`release`、物理断连、开发者模式关闭和 Adapter 停止都清理缓存。主机关闭串口仍须显式 `release`。缓存固定不变，后续画面变化不会修改已捕获的帧。

Driver 下载并校验截图后，应立即 `release`，再进行性能或内存测量；不能等到整段测试结束才释放。保留的整帧会占用设备 PSRAM、改变最大连续块，可能引入 App 解码失败或改变 FPS。截图的同步整屏刷新也应放在测量窗口之外。

[capture_device_screen.py](../../scripts/firmware/capture_device_screen.py) 要求 `--port`、`--expected-image` 和 `--candidate-manifest`，可选 `--output`。传入受管验收部署所绑定的完整构建归档 `manifest.json`，不可传入拷贝或手写元数据。连接串口前，脚本校验归档的逐文件大小与 SHA-256、输入指纹、构建 profile、App/ELF 绑定，以及清单与该租约不可变构建记录的一致性。私有候选不准入。新的固件通过 `hello` 的可选 `image_proof: true` 请求返回完整 `elf_sha256` 和 `image_sha256`（ESP-IDF App 镜像末尾校验摘要）；短 identity、两项完整摘要均匹配才请求截图，旧固件缺少证明时拒绝截图。通过校验后，脚本创建独立 attempt，检查逐块 ID、offset、长度和整帧 SHA-256，导出 `screen.png`、原始 RGB565、报告和本地串口日志，最后释放缓存。其证据标为 `rendered-frame`：可评估渲染提示、布局和文字，不能单独证明实体面板、亮度或物理输入。失败保留原 attempt，不能拿假 transport 结果当设备截图。

## 错误与清理

协议至少区分：`developer_mode_off`、`bad_request`、`unsupported`、`busy`、`invalid_state`、`timeout` 和 `internal`。前五项不可被自动重试成成功。每次失败先 `release`，再采集最终 `snapshot` 和串口日志；再次运行作为新 attempt，保留原失败证据。设备重启、App 停止或导航任务替换后，旧刺激和旧 Back token 不得继续作用于新任务。

## NAV-MIN-01 最小导航场景协议

本节只定义本基线对现有协议的调用顺序，不新增操作、字段或 runner schema。场景链路是产品 Owner 的顺序：

```text
hello → snapshot(Watch Face) → touch(Launcher) → touch(Native Root)
      → touch(Detail) → touch(Back) → snapshot(Root)
      → powerShort → snapshot(Home) → release → snapshot(final)
```

Driver 的 PASS 条件是目标状态由后续 `snapshot` 观察到，并且 `seq` 单调前进、`inputBusy=false`；`hello`/stimulus ACK 只证明请求被接受或排队。`release` 必须在成功和失败路径都执行，最终 snapshot 或清理失败使该 attempt 失败。场景不调用 Brightness、Quick Settings、Back 超时、灭屏唤醒、全 App、性能、在线 Store 或物理输入路径。

现有 `--suite navigation` 仍包含更宽的导航套件（包括 Brightness、Quick Settings、Back 确认/超时和灭屏/唤醒）；因此它不是 NAV-MIN-01 的精确执行器，不能把其整套报告直接声称为本基线结果。若没有现有 runner 字段或专用场景入口来区分上述步骤，记录为 `NOT_RUN` 或 `BLOCKED`，不要通过文档臆造 `scenario`/`layer` 字段。

## 设备测试执行入口

[run_device_tests.py](../../scripts/firmware/run_device_tests.py) 是可执行设备测试 CLI；需要 `pyserial`（可使用 ESP-IDF 的 Python 环境）。必须先刷入支持上述能力的准确镜像并在设备开启开发者模式，不能把源码能力当作旧镜像能力。Driver 不自动刷写、重启设备或开启模式。

该命令及截图、启动诊断、在线生命周期观察、键盘探针均经受管 Device Operator 执行。调用前完成设备授权与 preflight；下面的包装器持有同一设备授权并串行运行命令，报告路径每次新建。缺少授权、profile 或镜像不匹配时拒绝继续。

设备测试入口直接调用 `scripts/firmware/run_device_tests.py`；设备授权入口和参数见 `python3 scripts/agents/device.py --help`。


用例位于 `firmware/test/device/e2e/`，USB 客户端与执行器位于 `firmware/test/device/support/`；`--suite cards` 选择 Native/Runtime Card 路径，需要默认关闭的 Card fixture 测试镜像。`--suite surfaces` 在普通配置补查系统 Surface 边界、各页面 PWR Home、Settings 入口和 Native 普通横滑，不改变服务设置。`--suite apps` 在普通配置集中验证真实 Native/Runtime App 的 Root/Detail、普通横滑、待决 Back、PWR Home 与未回收息屏恢复；不用于回收测试镜像。目录职责与主机检查入口见 [Firmware README](../../firmware/README.md)。旧 `interaction_driver.py` 转发到同一 CLI，参数与报告语义不变。

设备 ID 来自操作者的设备清单，报告明确标注该来源，不把串口路径冒充唯一设备 identity。`--expected-image` 必填且严格比对设备 hello；不匹配或缺少能力时，在任何刺激前失败，仍尝试 release 和最终 snapshot。

默认 [466px profile](../../firmware/test/device/profiles/circular-466.json) 的坐标依据当前 GUI 资源推导，其已验证镜像与资源 identity 写在 profile 的 calibration 字段；布局变更后需要重新校准。它只包含输入轨迹与控件点击位置，不重实现导航状态。其他布局可通过 `--profile` 指定同形 JSON。Driver 通过真实 Owner 快照验证 Launcher、Card、Quick Settings、Native Root/Detail、Back 与 PWR，点击坐标不构成视觉验收。

最小导航套件（`--suite navigation`，默认）只验证冻结的离线/真机合成输入垂直切片：`Watch Face → Launcher → Native Root → Detail → Back 返回 Root → PWR Home`，随后由 runner 统一执行 `release` 和 final snapshot。每个动作都等待新的 Owner 快照序号、目标状态和 `inputBusy=false`；ACK 或固定 sleep 不能单独形成 PASS。Back 确认、超时、Brightness、Quick Settings、灭屏/唤醒和全 App 矩阵由其他套件或组件测试覆盖，不属于该最小首跑。该套件仍只产生 `synthetic-input` 证据，不能证明触摸硬件、PWR GPIO 或视觉结果。

每次 CLI 调用创建新的 UUID attempt 目录，包含 `report.json` 和 `serial.log`；不覆盖既往失败。报告保存期望/实际镜像、协议版本、设备 ID、profile、步骤、递增快照、清理结果和 `synthetic-input` 证据类型。串口日志保存 TX、RX 与普通设备日志。无自动重试；再次执行是新的 attempt。

刺激响应不判 PASS：Driver 等待至少两个新序号、匹配预期且 inputBusy=false 的快照；Root 无 Back 还逐样本检查一个有限观察窗口。错误响应、序号倒退/停滞、panic、输入 tick/清理错误都使 attempt 失败。成功或失败均先 release，再取最终快照，并收集短窗口尾部日志；不能把 final snapshot 忙碌或清理失败记成 PASS。观察窗口与轮询间隔用于采样，不以固定 sleep 代替 Owner 断言。

主机测试使用可控协议响应验证 Driver 行为，不把假 transport 的输出保存为设备 PASS。源码、主机和设备条件见 [012/03](https://github.com/JiyuShao/ESPocket/issues/93)。

离线导航证据入口 `python3 scripts/firmware/run_navigation_evidence.py --output <report.json>` 会在输出文件已存在时拒绝覆盖，并在执行前要求产品源工作树干净；报告保存唯一 `attempt`、源码 commit/tree 与 status hash。它为 `NAV-MIN-01` 独立运行现有受控 transport/runner 的 L4 protocol-simulation，并逐项运行、记录 ACK 不产生 Owner 转移、协议错误不重试、序号不递增、初始 busy 拒绝和 cleanup 失败等负面路径；报告分别记录 L3/L4/L5/L6 的 `PASS`、`FAIL`、`NOT_RUN` 或 `BLOCKED`。L3 若缺少锁定 Host 依赖会是 `BLOCKED`，即使可用 fixture 通过也不升级为 NAV-MIN-01 PASS。离线入口只有在所有报告层均为完整 `PASS` 时返回 0；`NOT_RUN`、`BLOCKED` 或 `FAIL` 均返回非零，避免调用方仅凭退出码误判未完成的硬件/物理验收。它不会连接设备，也不会把现有 Core/Runtime 生命周期 fixture 或 L4 回放冒充完整的 Shell → System → PageNavigator → HelloApp 导航链路。

## 验收边界

| 证据类型 | 可证明 | 不能单独证明 |
|---|---|---|
| `synthetic-input` | LVGL、Shell、Navigator 和 System 共用的输入与导航路径 | 触摸芯片、坐标校准、PWR GPIO、实际画面 |
| `physical-input` | 真机触摸与 PWR 硬件链路 | 视觉提示是否足够清晰 |
| `visual` | 屏幕上的箭头、拉伸、Back 控件与状态信息 | 输入电气链路和内部状态转移 |

任务验收按 [.scratch](https://github.com/JiyuShao/ESPocket/issues) 中对应 ticket 的证据条件判定；三类证据不能互相冒充。测试协议不注册为 Assistant 可调用能力，Assistant 的 Home、Back 和 App Action 仍使用正式语义接口。

### App Card 样例套件

`--suite navigation` 是默认套件。`--suite cards` 要求明确的 Card 样例镜像（CONFIG_ESPOCKET_M8_CARD_SAMPLE_TEST 开启）、设备 Developer Mode On 与空持久 Card 配置；不自动修改 NVS 或开启模式。该镜像在 RAM 中配置左 Native、右 Runtime 的 summary/detail。Driver 使用同一套 USB 原始轨迹和 Owner 快照验证两种真实 App 的 Root/目标 Detail、Root 无 Back、子页返回、PWR Home，以及 Card 自动息屏/唤醒恢复。

Card ID 不新增到协议快照；第二张 Card 通过打开目标 Detail 的实际 Page 结果证明，而非仅凭相同 Surface。报告增加 testSuite 字段，全部结果仍为 synthetic-input，不满足视觉/触摸/GPIO 门槛。Card 按钮坐标来自样例 GUI，须保留首次实际 attempt 的校准结果。

`--suite runtime-confirm` 保留 Runtime 异步确认的最小设备回归。故障及实际触发步骤见[上游跟踪](https://github.com/JiyuShao/ESPocket/issues?q=is%3Aissue%20%22.scratch%2F008-m8-app-contract%2F%22)；它不替代 apps 完整套件。
