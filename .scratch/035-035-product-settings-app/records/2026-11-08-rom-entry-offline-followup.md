# 2026-11-08 — ROM-entry 离线后继与一次性人工准备边界

## 范围与状态

本记录只继续设备 `espocket-s3-a0f262e30b68`、generation `12`、operation
`operation-2b02d9a639d747568943dd1ca4b20b57` 的离线诊断。它不创建 attempt、不打开
串口、不发 reset、不改 lease／SQLite／设备数据，也不改变原有
`recovery/UNKNOWN`、`restore_ok=false`、`preflight_ok=false`。query-only attempt
`device-attempt-95bdc963d2cc45c598c702bfe2f6a9ab` 的失败与 immutable record 保留不变。

## 事实核对

- `PortIO.enter_rom()` 与冻结 esptool `USBJTAGSerialReset.reset()` 逐步一致：idle
  RTS/DTR、DTR 置 BOOT、RTS reset、释放 reset，三段各 100 ms。没有证据表明本次失败
  是遗漏该标准 USB-JTAG 序列。
- 95bd 的 `events.jsonl` 只显示一次 open、完整 DTR/RTS 请求、一次 46-byte sync
  write、一次 close；`tx.raw` SHA256 为
  `4b96d4421c692e777d8f013c2c5a8782b3608871790a20a71f34e1fa955a27d2`，只有这一帧。
- `rx.raw` 为 1020 bytes，SHA256 为
  `ae3b5844fbd20c3437b6db77e7e9be69fedc72d50ea98a8d1c66a25dd4c3d5ba`，`0xc0` 次数为
  0，全部是可打印 ASCII/CRLF，含 `HalIface`、`Network:SntpClient`、`pool.ntp.org`。
  因此已证“收到应用日志、没有收到 ROM SLIP 首帧”；未发送 20-byte security query。
- 这些事实不能区分三个候选：未触发有效 reset／boot strap、该板的 USB/控制线入口不适用、
  控制动作返回成功但实际未生效。也不能推出 secure boot、flash encryption 或身份状态。

## 板级契约

锁定的 Waveshare 官方页面（HTML SHA256
`8d63508678f29d27ec8f006daaa2813b5940ee6df34c38d06f1ec8cb0018d2af`）只说明有侧边
`PWR` 与 `BOOT` 两键、Type-C 用于 ESP32-S3 刷写／串口日志。锁定原理图 PDF SHA256
`7bcc0a3a9dc02893741e1e555b203a17055b5cc9cce3b5c548e160e21683900d`（文本转换
SHA256 `04f2ca9225ce1d5914d5caf5c119135015106a3f6ac2277eb9c6be9188a5754b`）把 `Key1`
接到 `GPIO0`，把 `Key2` 接到 `PWRON`；图中没有确认独立的 `EN/RESET/CHIP_PU` 按键。
因此不能把通用“按 BOOT、点 EN、松 BOOT”步骤直接宣布适用于这块具体板卡。`PWR`
是否能提供等价的完整断电／上电边沿，以及 USB-JTAG 的 `CHIP_PU` 控制是否实际连出，
仍是缺失的板级事实。

## 最小具体后继（仅供一次用户决定）

若用户确认存在可操作的 `EN/RESET/CHIP_PU`（独立按钮、测试点或明确的受控电源边沿），
也不能据此自动切代、释放旧预约或创建新 operation。只有在获得具体授权后，才由既有唯一
调度先核对当前 `operation-2b02d9a639d747568943dd1ca4b20b57`、旧 UNKNOWN、受支持入口及
资源占用；不得越过或并行绕开旧 UNKNOWN，是否需要新 generation／operation／token 只能由
该核对后的明确准入结果决定。若准入成立，再严格执行：

1. 人工准备一次：断开现有串口占用，确认 USB 身份仍为 VID `0x303a`／PID `0x1001`
   与 `/dev/cu.usbmodem101`；按住 `BOOT`（GPIO0 低），只触发一次已确认的
   `EN/RESET/CHIP_PU` 复位，确认端口消失后重新枚举；松开 `BOOT`。
2. 端口重新出现后只打开一个串口 FD，核对 fresh identity、`ps`／`lsof` 和端口 holder；
   只发送一次固定 ROM sync，收到 8 个相关 ROM 响应后再发送一次 20-byte security
   query。首个非 `0xc0` 字节、身份漂移、枚举／进程／FD 不明都立即停止并保留
   `recovery/UNKNOWN`。
3. 只做一次 close；不 backup、verify、flash、erase、eFuse、network、自动重连或
   其他命令。成功也只能记录 query 结果和清理事实，不能宣称恢复、设置相等或释放旧
   UNKNOWN；失败退出同样保持占用，除非该新任务的结束语义另获明确批准。

如果不存在上述可确认的实体 reset／电源边沿，当前资料不足以给出安全的人工 ROM-entry
步骤；不能用 PWR 的产品语义臆测它等价于 EN，也不能重复原自动 DTR/RTS 入口。

## 离线实现与复验

`scripts/agents/security_monitor_runner.py` 只增加失败分类字段：`rx_prefix`、
`ascii_boot_log`、`boot_log_classification`、`rom_sync_observed`、`query_sent`。它不
改变首字节严格检查、不丢弃／重同步、不增加重试，仍保持一次 open／close 和 UNKNOWN
边界。新增 `scripts/agents/tests/test_security_monitor_runner.py` 覆盖 sync 前收到
ASCII 日志与 query 阶段失败两条路径；两项测试通过，Markdown 检查 722 文件通过。
独立作者复核确认 USB-JTAG reset 序列一致、当前 USB 入口适用但不足以证明物理复位生效，
并明确上述三个候选假设不能收敛为唯一根因。

## 当前最小必要用户问题

请只确认一项板级事实：**这块设备是否有可实际操作的独立 `EN/RESET/CHIP_PU` 控制，
或可证明等价的完整断电／上电边沿？** 若有，请指出入口类型；若没有，保持当前
`recovery/UNKNOWN`，不进行新的物理 attempt。此回答不等于批准 query；query 仍需基于
上述一次性范围另行明确批准。
