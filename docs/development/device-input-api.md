# Native App 的 IMU 与鼠标输入能力

本契约描述 `espocket_imu` 和 `espocket_hid` 的 Native App 接口。App 消费采样、连接快照和有界请求；总线、蓝牙 host、GATT、安全与 bond 由实际硬件 Owner 管理。App 不读取 BSP、原始触摸或 I²C，不创建第二个 NimBLE host，不关闭系统 Wi-Fi。

## IMU

`create_board_source(Channels)` 创建独立使用权。默认仅加速度；空中鼠标请求 `acceleration_and_gyro`。当前板适配复用 Board Manager 的 `i2c_master`，锁定 QMI8658 驱动，仅在存在使用者时启用所需通道。最后一份使用权暂停、停止或销毁时关闭传感器并释放总线引用。没有板适配时返回 `unavailable`，不生成模拟值。

`Source` 的 `start/stop/pause/resume/read` 返回明确错误。`not_ready` 表示尚无新样本，不是总线故障；`io`／`invalid_sample` 表示本次读取不可用，仍可在同一使用权内重试；持续无进展才释放并重新申请。`not_started`、`paused` 等生命周期错误需先停止该使用权再限频恢复。清理失败必须上报，不能把无法确认的硬件断电描述为成功。失败的总线解除操作保留引用，后续初始化先重试清理，不重复创建总线。

`Sample` 的加速度为 mg，角速度为 dps，轴固定在 PCB 上。`timestamp_us` 为设备单调时间，`generation` 区分该 Source 的启用周期；每个通道有独立有效位。启用后等待传感器计数变化，避免复用上次启用遗留的数据。当前 Waveshare 1.75C 的默认屏幕安装方向由 IMU 组件的纯转换 `board_screen_acceleration(sample)` 统一给出：右为 `ay`、下为 `ax`、朝外为 `az`，单位仍为 mg，不改变原始 Sample。它只描述这块受支持板的安装关系；新增板或显示旋转时须在相应 Owner 明确适配，不能将当前映射当作通用传感器约定。App 持有启动参考、死区、滤波、控制增益和玩法，mg 不等于角度；实际板卡轴向仍需物理验证。

`SamplingSession` 为 App 提供新鲜、有限值且不倒退的样本；暂停用 `stop()`，恢复用 `start()`，保留同一个 App 状态。单次 `io`／`invalid_sample` 清除可用状态，保留 Source 使用权供后续正常采样周期重试，不引入同步循环；连续 1 秒无有效样本才重新初始化。其他生命周期错误停止 Source，最多每秒重新初始化一次。重复或过期样本不进入玩法；超过 100 ms 没有新样本时撤销可用状态；连续 1 秒没有有效进展（包括启用后始终 not_ready）时释放该使用权，下次读取重新申请。正常的新鲜静止样本不触发恢复，暂停后不自动重启；恢复不绕过仍存活的其他使用权。时间参数采自本次读取之前，允许有界同步读取造成的时间差。I²C 事务上限为 20 ms；该接口不是实时或无阻塞保证，实际共用总线延迟需测量。

## BLE 鼠标

`create_board_endpoint()` 经 HAL 取得 `BleMouse` 接口。HID profile 复用 `BleEspBackend` 的控制器、host task、GAP 回调与生命周期，与通用 GATT profile 互斥。产品配置启用 NimBLE Peripheral、安全配对及 NVS bond；开机只注册能力，打开遥控 App 才初始化蓝牙。

`start(preferred_peer)` 和设备管理操作异步受理；`snapshot()` 给出启动、广播、配对、连接、可输入、暂停或失败状态。连接不等于可输入：只有加密、bond、输入特征订阅且主机未要求 suspend 时才 ready。首轮配对由用户显式打开 30 秒窗口；恢复已有主机只进行 30 秒广播，由电脑发起连接。已选主机用持久 identity 限定，不能以临时 connection handle 或 RPA 保存设置。

标准 HOGP service 包含 HID Information、Report Map、HID Control Point、Input Report、Report Reference 与 CCCD。首版只声明 Report 协议，Report ID 为 1，payload 是按键、X、Y、滚轮四字节；ID 不包含在 GATT payload 中。没有声明 Boot Mouse 或 Protocol Mode。独立编码工具保留三字节 Boot payload，供将来具有相应描述符的实现使用。

`send(report, session)` 必须携带快照的会话身份；连接、安全、订阅与 suspend 的变化使旧报告失效。相对位移限制为 ±127，三枚按键限制为低三位。恢复 ready 后先发送中性报告，再发送新输入；失败不积累位移或待重播按键。

`clear_buttons()` 返回 `queued/disconnected/not_ready/failed`，只说明本地提交结果。蓝牙 notification 没有主机应用层确认，不能宣称释放已到达电脑。失联时清除本地持键，下一次有效会话先中性化。

`pause(keep_connection)` 释放输入并保留连接；`pause(disconnect)` 立即撤销输入准入并异步断连。App 根据当前与后续的暂停原因选择策略：Quick Settings 保留连接，息屏、手动暂停或 Home 断连。暂停原因升级使用 `on_pause_reasons_changed`。恢复清除触摸、拖动、校准和运动残留，重新取得有效输入后才发送。

`stop()` 撤销管理队列和发送准入，等待后台清理；超时或关闭失败返回错误并保留 Owner 供后续重试。调用者不能将失败当作设备已断开。管理队列最多四项，不无限积累请求。

System 与 Settings 的内部组合另持有临时配对请求 token；它不属于普通 App SDK。进入 Home、息屏、暂停、停止、卸载或离开 Bluetooth 页面时，仅撤销该 token 的排队／广播意图。取消使用 HAL 的 stop-only 操作，不调用 disconnect、close 或 forget；已连接和取消期间完成的合法连接继续保留。较新的 Remote 或配对／选择请求使旧 token 失效，旧取消不能停止新请求。请求受理不等于广播已停止或远端已确认；不支持 stop-only 或后端失败会保留 Owner 错误快照供显示、重试，禁止降级为断连清理。

## App 策略与证据

组件入口与测试说明见 [IMU README](../../firmware/components/espocket_imu/README.md) 和 [HID README](../../firmware/components/espocket_hid/README.md)。

蓝牙遥控的模式、长按拖动、滚轮、空中鼠标校准、所选电脑和灵敏度属于 App。灵敏度以 bond identity 为键保存到 Core 提供的 AppData；密钥始终在 BLE bond store。忘记配对必须在 App 的明确确认页面执行，没有 AI 鼠标或配对接口。

Host 测试执行实际板级适配、锁定传感器驱动、HID profile、后台 endpoint 和 App 方法，只替换 I²C、NimBLE、Core 与 GUI 等外部边界。它们不证明真实轴向、macOS/Windows 接受协议、物理按键释放、延迟或 Wi-Fi/聊天共存；这些证据归 [028/09](../../.scratch/028-badge-native-app-migration/issues/09-device-acceptance.md)。
