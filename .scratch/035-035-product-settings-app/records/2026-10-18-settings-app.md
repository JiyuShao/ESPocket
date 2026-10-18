# 2026-10-18 产品 Settings 实现与验证记录

## 已实现

- 从 ESP-Brookesia Settings 0.8.3 复制出 `firmware/components/espocket_settings`，固件不再直接依赖 registry Settings。
- `ProductSettingsBridge` 连接 Display timeout、设备名称、Developer mode、Power/About、恢复出厂和 BLE HID endpoint。
- 新增 Power、About、Bluetooth、Developer options 页面；Display 增加息屏时间，My Device 显示真实板卡名称并支持编辑。
- Power 提供电池百分比、充电状态、电源来源、电池电压、VBUS 和充电器配置；重启/恢复出厂使用确认对话框。
- 恢复出厂清理 `espocket.product`、`app.settings`、Wi-Fi 数据、Developer mode 和 BLE 配对；Debug 页面从 Developer options 进入，隐藏三击入口已删除。
- `main`、`espocket_system` 和 patched firmware staging 已改为选择产品自有 Settings；官方锁文件条目保留用于兼容校验和 staging 过滤。

## 验证

- Settings 相关 host/resource checks 通过；此前一次全仓运行有 203 项通过、2 项跳过。最新全仓运行因共享工作区既有 Watch Face 资源校验、LVGL indexed decoder 压力断言和 patched-stage patch 列表断言失败，不能宣称全仓通过。
- `python3 scripts/docs/check.py --markdown`：439 个 Markdown 文件通过。
- `python3 firmware/test/host/test_resource_checks.py`：6 项通过。
- `python3 firmware/components/espocket_system/test/test_settings_adapter.py`：3 项通过，1 项按产品自有组件条件跳过。
- Settings 资源 JSON 全部解析通过，产品 Settings 8 个 C++ translation units 使用 ESP32-S3 Xtensa 编译器语法检查通过。
- `git diff --check`、patched build script `py_compile` 通过。

## 未验证边界

完整 ESP-IDF `reconfigure/build` 没有形成 Build Candidate：当前 checkout 的 registry 访问、旧 build 目录和环境权限导致 patched build 在配置阶段失败。全仓 host 的失败均位于 Settings 之外的既有变更；未进行真机刷写、BLE 主机互操作或恢复出厂现场验收。
