# ESPocket 设置应用

* [English Version](./README.md)

## 概述

此目录是 ESPocket 维护的 ESP-Brookesia Settings 0.8.3 产品副本。
它保留上游设置页，并通过产品桥接增加屏幕息屏时间、设备名称、电池与充电详情、
重启/恢复出厂、BLE 配对管理，以及明确的“开发者选项”页面。固件直接编译此目录，
不会使用 registry 中的 `brookesia_app_settings` 副本。

上游实现和许可证见 `license.txt` 与组件元数据；ESPocket 产品行为见 System 适配器和
`ProductSettingsBridge`。

## 如何使用

### 开发环境要求

请参考以下文档：

- [ESP-Brookesia 编程指南 - 版本说明](https://docs.espressif.com/projects/esp-brookesia/zh_CN/latest/getting_started.html#getting-started-versioning)
- [ESP-Brookesia 编程指南 - 开发环境搭建](https://docs.espressif.com/projects/esp-brookesia/zh_CN/latest/getting_started.html#getting-started-dev-environment)

### 产品集成

`espocket_system` 提供桥接回调，并通过 `SettingsNavigationAdapter` 安装 `SettingsApp`。
新增设置页时要同步维护资源包和适配器路由表。
