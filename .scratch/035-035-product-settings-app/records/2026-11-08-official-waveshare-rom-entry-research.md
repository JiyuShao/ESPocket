# Waveshare ESP32-S3-Touch-AMOLED-1.75C 官方 ROM 入口资料核验

日期：2026-11-08  
范围：只读核验精确型号 `ESP32-S3-Touch-AMOLED-1.75C` 的官方产品页、官方文档资源页和 FAQ。未执行设备操作、reset、串口连接或 query。

## 官方来源

- 产品页：<https://www.waveshare.com/esp32-s3-touch-amoled-1.75c.htm>
  - 页面明确列出型号 `ESP32-S3-Touch-AMOLED-1.75C`，并说明有两个侧键：`PWR` 与 `BOOT`。
  - 页面原文：`PWR Power Button Controls power on/off and supports custom functions`；`BOOT Button Used for device startup and functional debugging`。
  - 页面原文：`MX1.25 Lithium Battery Interface ... for connecting a 3.7V lithium battery, supports charging and discharging`。
- 精确型号文档首页：<https://docs.waveshare.com/ESP32-S3-Touch-AMOLED-1.75C>
  - 页面原文：`Two side buttons, PWR and BOOT, with programmable functions`。
  - 页面原文：`MX1.25 connector for a 3.7 V lithium battery, supporting charging and discharging`。
- 官方资源页：<https://docs.waveshare.com/ESP32-S3-Touch-AMOLED-1.75C/Resources-And-Documents>
  - `1. Examples` 提供精确型号的 GitHub examples、source archive ZIP 和 firmware releases 链接。
  - `2. Hardware Resources` 提供精确型号 schematic diagram PDF 链接。
  - `3. Technical Manuals` 仅列 ESP32-S3 芯片官方 datasheet/TRM，以及 QMI8658、AXP2101、ES8311 的 datasheet/user manual；页面未列出单独的 1.75C 板级用户手册或“manual download”文档。
- 官方固件页：<https://docs.waveshare.com/ESP32-S3-Touch-AMOLED-1.75C/Firmware-Flashing>
  - 页面提供 `ESP32-S3-Touch-AMOLED-1.75C Factory Recovery Firmware (260114)`，并链接精确型号 GitHub releases。
  - 页面原文：`Flash address: 0x00`。
  - 页面给出 `*-combined.zip` 的脚本入口（Windows `flash_combined.bat COMx`、Linux `./flash_combined.sh /dev/ttyACM0`），但没有在该页描述 BOOT/PWR 的按键时序。
- 官方 FAQ：<https://docs.waveshare.com/ESP32-S3-Touch-AMOLED-1.75C/FAQ>
  - 对“Why does the flashing fail?” 的第 2 条原文：`When the ESP32 program crashes, the flashing will fail. In this case, you need to completely power off the development module, hold down BOOT button and power it on again to enter the forced download mode and then flash it. It will not automatically exit the download mode after flashing, so you need to power off and restart again`。

## 对问题的直接结论

| 问题 | 官方精确型号资料结论 |
|---|---|
| 是否有 manual download / 板级用户手册 | 资源页有 examples、source ZIP、firmware releases、schematic 和芯片/器件技术资料；未发现单独的 1.75C 板级用户手册下载项。 |
| 是否明确写了 BOOT + 上电进入 download mode | **有。** FAQ 明确要求“completely power off”，按住 `BOOT`，再重新上电；这是精确 1.75C FAQ 的板级说明。 |
| 是否明确写了 PWR 断电再上电 | **没有把断电动作绑定到 PWR 键。** FAQ 只写“completely power off ... power it on again”，产品/文档页只说明 PWR 是 power on/off 按键；未给出 PWR 长按时长、USB 拔插规则或电池隔离规则。不能把它扩写成“按 PWR 即可完成该流程”。 |
| 电池供电 | 官方说明 3.7 V MX1.25 电池接口支持充电与放电；产品页说明带电池版本可独立运行。资料未给出本次 ROM 入口所需的 USB/电池组合、充电状态或电池断开要求。 |
| 是否存在独立 RESET/EN 步骤 | 本次精确型号资料只确认两个侧键 `PWR`、`BOOT`；未发现独立 RESET/EN 按键或相应板级步骤。不能套用通用 ESP32 的 `BOOT + EN` 说法。 |

## 适用边界与证据

- 产品页离线缓存：`/private/tmp/espocket-baseline-official-source-research-1107/sources/waveshare-1.75c.html`，SHA256 `8d63508678f29d27ec8f006daaa2813b5940ee6df34c38d06f1ec8cb0018d2af`。
- 原理图离线缓存：`waveshare-1.75c-schematic.pdf`，SHA256 `7bcc0a3a9dc02893741e1e555b203a17055b5cc9cce3b5c548e160e21683900d`；其 KEYS 区域显示 `Key1`→`GPIO0 (BOOT)`、`Key2`→`PWRON (PWR)`。
- GitHub 精确型号仓库/发布页链接来自官方文档页；本记录不把通用 ESP32 手册或其他 Waveshare 型号的按键步骤泛化到 1.75C。
- 页面没有显示独立版本号或发布日期；本记录以访问日期和上述 URL 作为网页证据锚点。

本记录只补充官方资料边界，不改变当前设备状态、代次、operation、UNKNOWN 或任何既有 immutable record。
