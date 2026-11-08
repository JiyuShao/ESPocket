# Waveshare ESP32-S3-Touch-AMOLED-1.75C 按键与手动烧录调研

## 结论

本项目实际支持的板卡是 **Waveshare ESP32-S3-Touch-AMOLED-1.75C**。板上两个用户可操作的按键不是“电源 + 复位”组合：

- **BOOT**：连接 ESP32-S3 的 GPIO0。按住它并在复位/上电时保持低电平，芯片进入 ROM 下载模式。
- **PWR**：连接 AXP2101 电源管理芯片的 PWRON 控制，不是 ESP32 GPIO；长按用于电源开关/关机，不能作为 BOOT 或 RESET GPIO 使用。

仓库中的板级实现明确写出 `BOOT is GPIO0`，以及 `PWR is not a GPIO at all — it is the AXP2101's PWRON pin`（`firmware/native_apps/badge/upstream/main/port_esp.c`）。因此之前把第二个键猜成 EN/RST 是不准确的。

## 手动进入 ROM 下载模式

1. 通过 PWR 长按将板子关机，或断开 USB 供电。
2. **按住 BOOT**，使 GPIO0 保持低电平。
3. 在 BOOT 保持按下时重新接入 USB/供电；如果板子已经供电，则先断电再上电。
4. 继续按住 BOOT 约 1–2 秒后松开。
5. 重新枚举的 USB 串口出现后，先执行 ROM sync/芯片探测；只有收到 ROM 响应才开始写入。

如果 PWR 长按只切断了板载电源而 USB 仍连接主机，必须确认板子确实重新上电；最可靠的做法是拔插 USB，同时保持 BOOT 按下。

## 烧录命令形态

官方 esptool 的基本流程是先指定芯片和当前串口，再执行 `flash-id` 或 `write-flash`。示例（地址和镜像文件必须替换为当前候选的真实值）：

```bash
python -m esptool --chip esp32s3 --port /dev/cu.usbmodem2101 chip-id
python -m esptool --chip esp32s3 --port /dev/cu.usbmodem2101 flash-id
python -m esptool --chip esp32s3 --port /dev/cu.usbmodem2101 write-flash \
  0x0000 bootloader.bin \
  0x8000 partition-table.bin \
  0x10000 app.bin
```

本项目的受管流程仍要求先通过 owner/generation/端口准入和 ROM sync；不要直接运行 `write-flash` 绕过账本，也不要在未确认 ROM 响应时擦除或写入。

## 来源

- Waveshare 官方产品/维基入口：<https://www.waveshare.com/wiki/ESP32-S3-Touch-AMOLED-1.75C>
- Espressif 官方 esptool：进入下载模式：<https://docs.espressif.com/projects/esptool/en/latest/esp32s3/esptool/enter-download-mode.html>
- Espressif 官方 esptool：基础命令与 `write-flash`：<https://docs.espressif.com/projects/esptool/en/latest/esp32s3/esptool/basic-commands.html>
- 本项目板级证据：`firmware/native_apps/badge/upstream/main/port_esp.c`（BOOT=GPIO0、PWR=AXP2101 PWRON）。
