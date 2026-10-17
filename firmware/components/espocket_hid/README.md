# BLE 鼠标能力

`Endpoint` 隔离 App 与实际 HAL，`MouseModel` 承载鼠标交互，见 [设备输入 API](../../../docs/development/device-input-api.md)。板级 endpoint 取得 Brookesia 的 `BleMouse` 接口，通过独立后台线程初始化和处理有界管理队列；它不初始化第二个蓝牙栈。HOGP profile 补丁由现有 `BleEspBackend` 持有。

HID Owner 使用 6 KiB 内部 RAM 栈。蓝牙初始化、校准及 bond 管理可能写 NVS，在 Flash cache 关闭期间仍须能访问调用栈，不能将该线程栈放入 PSRAM。其分配失败继续通过既有失败状态和重试路径处理。

编码工具区分四字节 Report 和三字节 Boot payload；当前 profile 只声明 Report 协议。发送需通过加密、bond、订阅、暂停及 session 校验。清理结果中的 queued 仅表示本地提交，无法证明电脑收到释放。

Host 回归执行 hash 校验后的实际 profile、endpoint 后台线程和交互模型，替换 NimBLE 传输／bond store 与 HAL 接口。实际配对、电脑输入、控制器内存与无线共存仍归 [028/09](../../../.scratch/028-badge-native-app-migration/issues/09-device-acceptance.md)。
