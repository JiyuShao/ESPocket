# 蓝牙遥控

从 Launcher 打开“蓝牙遥控”。触控板内圈移动、外圈滚轮、轻点左键、双指轻点右键；静止长按 350 ms 后拖动持有左键。顶部切换空中鼠标，底部打开电脑与设置。空中鼠标使用真实 gyro 样本，保持静止完成 12 个新样本的偏置校准后才移动；暂停、取消、换模式或换会话会重新校准，不重播运动残留。

电脑与设置提供已配对电脑切换、按电脑保存五档灵敏度、手动配对／重试和明确确认的忘记配对。配对窗口与已配对主机的重连广播均为 30 秒；实际连接由电脑发起。设置保存在 Core 提供的 AppData，bond 密钥只归 BLE Owner。没有隐藏长按清空，也没有新增 AI 鼠标或配对接口。

App 使用 [设备输入 API](../../../docs/development/device-input-api.md) 和既有自绘／受控多点输入。平台的标准 HOGP profile 在现有 BLE Owner 内实现，App 不调用 NimBLE/BSP、不关闭 Wi-Fi。Quick Settings 释放输入并保留连接，息屏或 Home 释放输入并断开；暂停期间原因升级也处理。连接、加密、bond、订阅齐备后才发送带 session 的四字节 Report payload，未声明 Boot 协议。

IMU 不可用时显示原因并可切回触控板；蓝牙启动／发送失败提供可操作的设置与重试。停止、主机切换、失去触点、取消与迟到 timer 均清理本地持键。通知入队只能证明本地受理，不能证明电脑收到释放。

Host 测试覆盖实际模型、App 生命周期、按键释放、取消、长按、双指分批抬起、旧 session、校准、主机管理和确认。标准 GATT profile 与异步 endpoint 另有实际生产代码回归。macOS/Windows 配对、真实鼠标输入、轴向、延迟、显示与无线共存仍归 [028/09](../../../.scratch/028-badge-native-app-migration/issues/09-device-acceptance.md)。
