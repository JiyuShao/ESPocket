# 01 — 产品 Settings App 与 P0/P1 功能

**Status:** resolved

**Blocked by:** None.

## Scope

从锁定的 ESP-Brookesia Settings 0.8.3 创建产品自有组件，并接入 P0/P1 设置能力：息屏时间、电池与充电详情、真实设备名称、关于本机、重启、恢复出厂、BLE 配对管理和明确的 Developer mode 入口。

## Acceptance Criteria

- [x] `firmware/components/espocket_settings` 可独立编译并包含产品 bridge、页面、资源和中英文文本。
- [x] Display 页面持久化 0/15/30/60/120/300 秒息屏选项；启动时恢复并供 Circular Shell 使用。
- [x] Power、About、My Device、Bluetooth、Developer options 页面接入真实 System/Service Owner。
- [x] 重启和恢复出厂有确认流程；恢复出厂清理产品设置、应用设置、Wi-Fi、开发者模式和 BLE 配对。
- [x] BLE Remote 与 Settings 共用 HID endpoint；旧的三击隐藏 Debug 入口已移除，Debug 从 Developer options 进入。
- [x] Settings 相关 resource、adapter、JSON、Markdown 和语法检查通过；全仓 `scripts/check.py` 的共享工作区失败见实现记录。
- [ ] 完整 ESP-IDF 固件构建和真机 BLE/电源验收：当前环境未通过/未执行，见实现记录。

## Resolution

历史实现已留在工作区，但目录目标后来由用户明确修正为 `firmware/native_apps/settings`；当前目录迁移和蓝牙配对完整交付由 [04](04-settings-native-app-and-bluetooth-pairing.md) 持有。完整固件构建限制与历史复验入口见 [实现与验证记录](../records/2026-10-18-settings-app.md)。

## Comments

2026-11-03：此前将 `firmware/components/espocket_settings` 视为最终产品目录是范围偏差。保留本票历史实现记录，不把它解释为 Native App 目录迁移完成。
