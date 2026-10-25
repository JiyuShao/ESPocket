# 2026-10-24 实际刷写通过校验，系统启动失败

Device Lab 执行 `team-device-flash-validation-20261024-01`，沿用既有唯一预约和 lease generation 1、coordinator generation 2。直接用户授权为「允许刷写并继续验证」；回传授权为「允许回传并继续协调」。未重新 promote、未刷 fresh LittleFS、未释放预约、未修改产品代码或调度账本。

## 固定输入与实际部署

- 源码 `27483b24767828234e7ebec9768dbbcdbce63763`；production `build-e5a7b5ab0b914dbba43d40b9d4564058`，batch `batch-79bcbe84de754070b2f862fe5feeca9b`。
- App 在 `0x60000` 写入 14,576,624 字节，SHA256 `9f7c1a28ac3ad6731c4b2f9c32c856a420ef14d74cb52695b15d1f5e27def39b`。
- 保留用户文件的迁移镜像在 `0xe60000` 写入 18,481,152 字节，SHA256 `51be754834979ba8e35ebc5dbb2dcf8f73e4e0e5d710379dde03931416dcae6b`。
- esptool 写内哈希与随后独立 `verify-flash` 两段均通过。写前和写后 `[0, 0x60000)` 与原完整备份逐字节一致；覆盖 bootloader、分区表、NVS、phy、model 及间隙。未全片擦除。
- 普通 hard reset 命令退出 0，但随后 30 秒 boot 采集为空、hello 5 秒超时、protocol 仅 TX；不能认定启动、snapshot 或业务验收通过。

部署 attempt `device-attempt-eb8087b822e14bf391976b6b3734d7e2` 实际为 FAIL，returncode 1，cleanup_ok=true。不可变记录位于 `.agent-runtime/records/device_attempt/`，SHA256 `dcdeaca9ac3f92d1eba2da6c582bd01df44f4b71305cd1256248eb4e3795d6af`。报告 `.agent-runtime/device-lab/recovery-readonly-039-11-20261024-05/deploy-report.json` SHA256 `a4fa560d7fcadf8da821583888e66d1c88a4c7bc682145af7a3b51b9cd7a7b20`；原始日志和保护区读取文件在同目录 `deploy/`。失败不改写为通过。

## 有界恢复诊断

保持串口控制线不变的 monitor 仍无 RX、hello 超时：attempt `device-attempt-0ca45600f4754a9a969482e420d8f2d9`，FAIL，cleanup_ok=true。记录 SHA256 `5321194db4769d9ae4a96c95e0f7838286cafd1630ce784ad90b7b59026edb54`，运行目录 `.agent-runtime/device-lab/post-deploy-monitor-039-11-20261024-01/`。

首次普通复位探针因运行脚本包装器缺少 `dtr` 属性而中途退出，保留为 attempt `device-attempt-e0da1ab368cc47bf9a52802ab419027e`，FAIL，cleanup_ok=true；记录 SHA256 `3af4470dd6b2d0eaedf33d198fd5e1572b4e29421ef77ca8c84a9e883608b88c`。未将脚本错误当成固件结论。下一探针补齐属性并在 finally 释放 RTS。

修正后的受管普通复位只操作控制线，不写 Flash、不改设置。30 秒日志明确显示：

1. ROM `SPI_FAST_FLASH_BOOT`，原 ESP-IDF v6.0.1 bootloader 加载 `0x60000` App。
2. App 输出 ELF SHA256 `150d9b5fa...`，Display 为 466×466；该启动日志身份不是协议 hello。
3. 约 6616ms：`pthread: Failed to create task!`。
4. 约 6668ms：`boost::thread_resource_error: No more processes [generic:11]`，随后 `Failed to create worker thread (System0)`。
5. 约 6717ms：`Fatal initialization failure: Failed to start system task scheduler`。
6. 失败诊断显示恢复又遇到 `Adapter already initialized`，约 6790ms `Returned from app_main()`；未见 USB Test Adapter ready。后续 hello 再次超时。

最终 monitor attempt `device-attempt-14dc6462b05a468eb45d519b5e7e3bed`，FAIL、returncode 1、cleanup_ok=true，记录 SHA256 `84d6f3fe8e45ec02f401e59ded0ebbacc11058b5b7537cf1d70953e345dcf066`。证据目录 `.agent-runtime/device-lab/post-deploy-reset-039-11-20261024-02/`：

| 文件 | SHA256 |
| --- | --- |
| monitor-report.json | `a5e9087dcdf9fb32d077433f168dbbf3b7d458b1176a571d9f8fad746dc661e6` |
| boot.log（23,900 字节） | `6b86b3e4e62cc93bdc1a16f9af18835ab47510f80dfa444394230ae214350543` |
| protocol.log | `91e066b621915c4c1a3167dfdf0470f27883a3af3461ab957d75e08a886eca50` |
| candidate-transport-audit.json | `d2e727cb0f8d928f3956195efe07937c5486e13d2d90428e81228835e3397e39` |

冻结 manifest 的最终控制台配置为 USB_SERIAL_JTAG、SECONDARY_NONE、ROM_SERIAL_PORT_NUM=4；候选 ELF 含 hello/Test Adapter 协议字符串。编译存在不证明 Adapter 初始化。实际错误发生在系统调度器创建阶段，具体资源不足来源尚未证明，不能仅凭 generic:11 认定某一 heap 或线程参数为根因。

## 最终状态和后继条件

2026-10-24 22:40:19（Asia/Shanghai）只读 ps 未见本次各进程组或遗留设备命令；lsof 两个串口为空，最终报告 serial_closed=true。`cleanup-observation.json` 保存原始检查。预约保留 recovery 状态，未发 release；candidate_verified 未获得。主工作区暂存 diff SHA256 仍为 `e8e8f8ed1e861889e3d2470b9cf8a073171e06e7a5d6f421b615495d05c3655d`。

已向 Orchestrator 回传启动失败。由其安排精确候选的 System0 线程创建及失败清理修复、独立检查和新候选；Device Lab 不自行改变产品或接受失败候选。后续沿合法受管接口恢复 acceptance 准入，必须获得真实匹配 hello、snapshot 和候选绑定后才能进行 test/screenshot/manual，不能手改 candidate_verified 或复用写入校验替代 hello。

原业务条件仍见 [首批统一真机清单](../../035-035-product-settings-app/records/2026-10-19-first-batch-offline.md)：Settings 长文本与返回区域、编辑取消和导航，Wi-Fi/时间/电量有效与未知恢复、表盘/Card/Quick Settings 稳定性；物理触摸、圆屏观感、电池/充电单独待验。当前均不能宣称本候选业务通过。
