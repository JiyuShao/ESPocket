# 028 — 硬件后端与离线收尾

日期：2026-10-15。用户要求设备不在身边时完成可离线工作，沿用已有本地提交授权；不部署、不配对、不发送实际 HID 输入。

## 实现

- `espocket_imu` 使用已审计的 Waveshare QMI8658 2.0.0 原字节，来源 commit 为 `9daffb7168b3c093a330da700988a22092294eef`，保留 Apache-2.0 许可和来源 hash。板适配只在选定 1.75C 板启用，引用 Board Manager 的共享 I²C；没有重新创建总线或修改 managed_components。
- 加速度／gyro 使用权独立计数，暂停／停止／销毁释放通道，最后一份使用权关闭传感器并解除引用。部分初始化失败执行清理；解除失败保留真实引用，下一次启动先重试。启用后等待原始计数变化；每个 Source 独立拒绝重复样本。锁定驱动的原始一秒事务超时在唯一编译适配中限制为 20 ms。
- `SamplingSession` 在 App 使用范围内过滤有效位、有限值、时间和 generation，区分无新样本与错误，读失败停止并每秒最多重试一次。同步读取前后的有界时间差纳入有效性判断；没有伪造样本或后台残留采样任务。
- 迷宫接入实际 Source；打砖块增加倾斜挡板并保留触摸优先；弹球增加倾斜重力；水池的粒子和船共享加速度投影的重力方向。水池保持原重力大小，接近平放时使用向下默认方向，避免归一化传感器噪声。所有依赖 IMU 的页面显示可用／失败降级状态。
- HAL Adaptor 0.8.4 新增第 009 份精确补丁：在现有 `BleEspBackend` 内提供互斥的 `BleMouse` profile，复用控制器、host task、GAP 回调、GATT 生命周期和 bond store，没有并列初始化 esp_hidd 或另一 NimBLE host。
- 标准 HOGP service 包含 HID Information、Report Map、HID Control Point、Input Report、Report Reference 和 CCCD。只声明 Report 协议，ID1，四字节 payload；三字节 Boot 编码工具保持独立，不声称支持 Boot profile。
- 输入须经过连接、加密、bond、订阅、suspend 和 session 校验。连接、安全、订阅和控制点变化使旧报告失效；恢复先中性化，失败不累积运动。通知提交不证明主机收到释放。配对与已配对广播都限为 30 秒，前者只由用户显式开启；重复配对不静默删除旧 bond，存储满也不自动淘汰其他主机。
- Endpoint 异步启动，管理队列最多四项；停止撤销准入并等待后台资源收尾。失败清理保留 Owner 供重试。启动期间取消、失败启动后重试、关闭失败重试均有生产代码回归。
- 遥控补齐静止长按拖动、双指分批抬起、独立于触摸 sequence 的 gyro 输入、12 个新样本校准、饱和后不重播残余位移、模式切换及旧触点取消。电脑管理有主机切换、按 bond identity 保存灵敏度、配对／重试和确认忘记；设置通过 Core AppData 临时文件和重命名写入。
- Quick Settings 释放输入并保留连接；息屏／手动暂停／Home 断开。暂停原因升级通过既有 `on_pause_reasons_changed` 处理，恢复清除触摸、拖动和校准残留。没有新增 AI 鼠标、配对接口、后台遥控或关闭 Wi-Fi 策略。

长期接口见 [设备输入 API](../../../docs/development/device-input-api.md)。

## 已有验证与发现

- 板级回归编译实际板适配、事务适配和锁定 QMI 驱动，仅替换 Board Manager/I²C/时钟；覆盖 mg/dps、共享通道、原始计数变化、多消费者、重复样本、部分初始化、解除失败和限频重试。
- HID profile 回归先 hash 校验并准确应用真实补丁，再编译其生产源码，仅替换 NimBLE GATT／传输／bond store。覆盖 service/特征/descriptor/map 字节、安全前置、订阅、session、分配／通知失败、中性化、Control Point、迟到事件及 bond 删除。
- Endpoint 回归执行实际后台线程，只替换 HAL；覆盖异步打开、暂停保留连接、升级断连、旧 session、发送失败、启动期间停止、失败启动恢复和失败关闭重试。遥控 App 回归执行实际方法、模型、Controls 和 Settings，仅替换 Core/GUI/硬件边界。
- 收尾审查补齐两处失败路径：线程配置失败必须公开 failed/io 供 App 重试，不能永久停在 starting；已有加速度使用方时，新增 gyro 使用权若在读取初始计数失败，应恢复原通道配置。两项均执行生产代码回归，最终候选包含修正。
- 三个倾斜玩法另有生产物理回归，水池旧固定重力 fingerprint 回归保留。离线输入／线程替身不算设备证据。
- 首次配置在 `verify_hid_config` 停止：Kconfig 在 Central 关闭时不输出隐藏的 GATT Client 禁用项。校验改为允许该禁用项缺省，仍拒绝显式打开；补充独立配置漂移回归。
- Xtensa 预检发现主机平台与目标平台的 `uint32_t` 基础类型差异，修正 `std::min` 的显式类型。22 个相关生产编译单元预检通过；后续完整构建单独记录。
- 第一轮统一检查通过，跨模块 187 tests 中两项因默认 Python 没有 littlefs-python 跳过；本轮最终统一检查、跳过项补跑和完整候选仍在执行，结果以以下最终证据为准。

## 候选与最终检查

- 最终生产隔离构建：`/private/tmp/espocket-028-hardware-build-v4/candidate`，使用 IDF 6.0.1、esp32s3、`esp32_s3_touch_amoled_1_75c`，真实启用 BLE Peripheral、NimBLE 安全／SC、NVS bond、单连接和外部 host 动态内存。18 个锁定组件在隔离副本应用，原始 `managed_components` inventory 未变。
- 候选 manifest SHA-256：`1f911c7dd43663b8fde0ec70a89d06599fe44efd8d68837cb355d6c62e63db3d`；输入指纹：`5c076fa3a6acc387e889f54b5470173948c34feddc1a6d8703bfd716030896ea`；共 116 个归档 artifact，均独立复核大小与 SHA-256。
- `espocket.bin`：12,745,248 bytes，SHA-256 `59e8d4f77393208408b395419f75a522c3ff4b5ef87d955cb801d26893850def`；`littlefs_data.bin`：18,481,152 bytes，SHA-256 `17208092f947e4b0b938c80920267ce709cd4414516a147dfd17705fed617a5f`；`srmodels.bin`：125,951 bytes，SHA-256 `72447db11fd5bc683507ddd6727bea458473873019bf919858ed520a87429894`。App 分区余 1,934,816 bytes（13%）。
- `python3 scripts/check.py`：188 tests，`OK (skipped=2)`；两个 LittleFS skipped 项用带 littlefs-python 的 IDF 环境独立补跑，均 `OK`。Markdown 检查通过 373 文件；`git diff --check` 通过；22 个 Xtensa 生产编译单元预检通过。候选 manifest 明确 `deployed=false`、`physical_validation=false`。

## 真机门槛

[09](../issues/09-device-acceptance.md) 保持待设备：QMI8658 的物理地址／初始化、PCB 到屏幕轴向、噪声、漂移、gyro 校准与空中鼠标手感；macOS/Windows 首轮及重连配对、电脑实际收到按键释放、HID 延迟、设备内存和 Wi-Fi／聊天共存；七个 App 的持续帧率、触摸、音效、显示和反复开关。防回音、音频断续、打断效果及最终配色仍保留各自真机票，不以本次编译认定解决。

## 临时产物整理

磁盘余量不足时，删除了没有成功 candidate 的 `espocket-028-bricks-build-v1/firmware/build`、`espocket-028-native-build-v3/firmware/build`，以及已有归档的 `espocket-028-bricks-build-v2/firmware/build`、`espocket-028-native-build-v4/firmware/build`、`espocket-028-water-build-v4/firmware/build` 派生缓存。其输入、配置、补丁和外部日志保留，所有成功 candidate 目录完整保留。未清理用户项目、原始上游依赖或有效候选。
