# Q6d 实体键职责候选与硬件事实

日期：2026-10-18。用户问“如果更改实体按键呢？”。本轮只读核查并更新方案；未选择按键映射，未实施 firmware。

## 已知事实及证据等级

| 来源 | 可支持的结论 | 不可扩大解释 |
|---|---|---|
| [PowerKeyMonitor](../../../firmware/components/espocket_system/src/power_key_monitor.cpp) | 本产品读取 PWR SYS_OUT 的 GPIO3；40ms 轮询、两样本去抖；能观察按下和松开，现公开消费接口只返回短按 bool | 不等于已有双击、长按语义或 BOOT 输入 Owner；1000ms 是软件短按截断 |
| 锁定组件 `firmware/managed_components/espressif__brookesia_hal_boards/boards/waveshare/esp32_s3_touch_amoled_1_75c/power_manager.c:343`、`:351` | AXP2101 写 `0x22=0b110` 开启 PWRON 关机源，写 `0x27=0x10`，注释明确 `hold 4s to power off` | 配置意图约 4 秒，不是本机精确测量；不能仅据此宣称已验证安全的中按区间 |
| [2026-10-01 真机记录](../../006-m6-home-display/records/2026-10-01-one-pass-checks.md) | 两颗实体键已对照确认；PWR 有 Home 行为，另一颗 BOOT 当时无前台动作；约 6 秒按住 PWR 后设备关机，短按重新开机 | 不证明 BOOT 接 GPIO0，也不确定实际关机阈值为 6 秒 |
| 正式 1.75C `board_devices.yaml`、`board_peripherals.yaml` | 当前没有可直接复用的 BOOT button 声明 | 不把“尚未声明”写成“硬件不能复用” |
| [The-Badge 上游参考](../../../firmware/native_apps/badge/upstream/main/port_esp.c) | 参考使用 GPIO0 作为 BOOT，说明复位时保持低进入下载模式 | 未编译参考不是本板正式电路或真机证明；其 PWR 路径也不能覆盖本产品已验证的 GPIO3 实现 |

这补充了[较早快捷入口核查](2026-10-18-assistant-shortcut-options.md)中的硬件长按信息：软件 1000ms 本身不足以推导硬件阈值，但正式 PMIC 源码现已找到约 4 秒配置意图。原记录保留其当时证据边界，不改写为已精确实测。

## 推荐候选与限制

优先比较“PWR 保留导航/显示/硬件关机，正常运行时 BOOT 短按唤起 Assistant，已有会话打开控制”。它避免单/双击等待，并避免为 AI 再永久占用触摸区域。若选择，建议显式重新打开 [ADR-0022](../../../docs/adr/0022-assistant-activation-reserves-top-center-touch.md)，以实体键替代顶端按住主入口，QS 保留备用；底部胶囊只作状态反馈。该组合尚未接受。

实施前需要核实本板 BOOT 接线、按下电平、GPIO 使用冲突与运行时读取。若确为 GPIO0 启动绑带，正常运行时采样不应主动驱动该引脚；启动/复位时按住仍可能进入下载模式，应用固件不能取消这个芯片行为。新硬件若可改版，可增加独立功能键，避免 BOOT 兼任，但这不属于现有板已具备的能力。

PWR 短按改 AI 会使 Home/主动息屏重新分配；单击 AI、双击 Home 仍有等待或先误开 AI 的代价。中按给 AI 需要与硬件长按严格互斥，不能在持续准备关机时先开麦；若采用，需显式修订 INT-004/030/034 等相关行为并独立验收。

入口硬件选择先收敛；重复按键是否开麦、模态覆盖和会话控制面板的细节随后收敛，不把旧授权或待决确认绑定到按键自动批准。已接受的 Q7/Q8/Q9 保持有效。

## 后续接受记录

用户随后回复“可以，很好”，接受双键分工及取消 Assistant 触摸保留区的推荐组合。现行选择见 [ADR-0023](../../../docs/adr/0023-assistant-uses-dedicated-runtime-key.md)，本轮范围与后续问题见[接受记录](2026-10-18-physical-key-decision.md)。上文保留选择前状态，硬件接线仍未因用户接受而变为已验证。
