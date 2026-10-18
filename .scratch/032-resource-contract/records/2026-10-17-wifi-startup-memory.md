# Wi-Fi 启动内部 RAM 缺口修复

日期：2026-10-17。设备 ID `c60a29d3b`；端口 `/dev/cu.usbmodem2101`。对应 [02 修复票](../issues/02-wifi-startup-memory.md)，与 [031 表盘验收](../../031-chronos-dials-research/issues/04-watchface-acceptance.md)共用候选。全程不执行聊天或音频播放；静音开关的实际验证限制见下文。

## 基线与修改

旧镜像 `5b8076f76` 的完整启动日志出现 `Expected to init 10 rx buffer, actual is 8`、`ESP_ERR_NO_MEM`、`Initialize WiFi failed`。Wi-Fi 扫描无法启动；PSRAM 空闲不能补足 Wi-Fi 所需内部 RAM。

System 的真实 GUI DisplaySource 使用两块内部 RGB565 绘制缓冲。单块预算回归在原 24 行实现上失败，改为 16 行后通过：466 × 16 × 2 = 14,912 bytes/块，低于 16 KiB；两块相比原配置共释放 14,912 bytes。Wi-Fi RX=10、TX=8 与现有任务栈配置保持不变。启动入口增加 before_init、after_init、started 三次 capability heap 采样；内部 RAM 与 DMA 池重叠，不求和。

## 首次候选结果及失败边界

候选 `3ffe2471c` 已仅刷 App，Wi-Fi 完整初始化 10 个 RX 缓冲并观察到关联。捕获窗口没有 `got ip`；Shell 随后因表盘 JSON 图片引用格式错误启动失败，缺少 `ESPocket started`，本次结果为 FAIL/INCONCLUSIVE。这个结果只支持“Wi-Fi 初始化缺口已消失”，不支持整机或网络验收通过。

| 阶段 | internal free/min/largest（bytes） | DMA free/largest（bytes） | PSRAM free/min/largest（bytes） |
|---|---|---|---|
| before_init | 151775 / 151775 / 57344 | 143987 / 57344 | 8347744 / 8347744 / 8257536 |
| after_init | 23443 / 14027 / 10752 | 15655 / 10752 | 6556348 / 6396308 / 6291456 |

首次监测没有显式清 DTR，未捕获启动字节，保留为独立无结论 attempt。修正监测器为打开串口后先清 DTR 再 USB HardReset，第二次才捕获上述完整窗口。原始候选与日志位于本机 `build/watchface-wifi-20261017/`，不回显 Wi-Fi 凭据或原始日志正文。

新候选修正表盘 JSON 后独立构建；三轮完整启动、热点扫描、Native/Runtime 与自绘回归结果待补。尚未测定整机所有并发场景的安全余量。

## 最终候选与独立音频发现

新候选 `c98a86687`，输入 fingerprint `685cf0006f778e3e2f81d6153f94e8892cd3b8bf311392e1a26ca54b6a0575d0`；App 14,016,048 bytes，SHA-256 `f5f20460ee3c3facb10a6660a153b9503a64645abb4b992adfef94dbb280082a`。App 分区 14,680,064 bytes，剩余 664,016 bytes。静态 DIRAM used/free 为 246,057/95,703 bytes，IRAM 16,384 bytes，外部 BSS 14,448 bytes；与上一候选相同，不能据此推断运行期余量。

完整隔离构建、116 项产物摘要、52 项已跟踪 firmware 修改与全部 Shell 文件匹配检查通过。原始候选、ELF/map、配置、patch 输入和转换器快照位于本机 `build/watchface-wifi-v2-20261017/`。仅刷写 `0x60000` 的 App，Flash hash 通过；NVS、LittleFS、models、bootloader 和 partition table 未写入。

上述匹配发生在归档时。收尾时并行会话已追加两张表盘及其转换器/资源，未完整编译；此后工作区五张资源与当前部署的三张候选不同。最终重新核对已跟踪 firmware 修改、已归档三张 adapter 与冻结 manifest、App SHA-256 均一致；保留并行改动，不把它们计入本轮设备验收。

声音设置截图显示控件禁用，不是 Mute ON。日志为 ES8311 在地址 `dev 30` 上 I²C 读写失败，随后 `Open fail`，AudioPlayback 无法绑定；未观察到该路径的内存分配失败。不能据此断定为硬件损坏、Wi-Fi 内存回归或已保持静音开关状态。未播放音频，也未改静音或音量配置。该问题独立保留，不能把本轮网络通过扩展为音频通过；后续需比较已知良好镜像、供电/冷启动与 I²C 状态。

## 三轮启动与扫描

每轮均在复位前打开串口，从 ROM 启动捕获到 `ESPocket started` 后至少 4 秒。`boot-1`、`boot-2`、`boot-3` 均 PASS，RX 均为 10，均观察到原已保存网络关联和取得 IP，无已知资源失败。三轮首次 `before_init` 值一致：internal free/min/largest 151,775/151,775/57,344 bytes，DMA free/largest 143,987/57,344 bytes，PSRAM free/min/largest 8,347,744/8,347,744/8,257,536 bytes。

下表为各轮 `started` 采样，所有值均为 bytes；minimum 是该 capability 池截至采样时的低水位，不是静态剩余，也不覆盖后面的 App 场景峰值。

| 轮次 | internal free/min/largest | DMA free/largest | PSRAM free/min/largest | 后续扫描 AP 数 |
|---|---|---|---|---:|
| 1 | 19227 / 14023 / 8192 | 11439 / 8192 | 5963968 / 5921864 / 5898240 | 14 |
| 2 | 18811 / 13843 / 7936 | 11023 / 7936 | 5964240 / 5923352 / 5898240 | 11 |
| 3 | 18883 / 13995 / 10752 | 11095 / 10752 | 5975500 / 5922656 / 5898240 | 9 |

每轮均打开真实 Settings Wi-Fi 页和 Available networks，确认实际列表内容，返回后 Quick Settings 显示 Linked。三个独立成功 attempt 为 `wifi-5a52f8f1-49ab-4ee5-9c26-ec918002af36`、`wifi-57ae6681-7e13-4af0-9ca4-02734207bfe9`、`wifi-3a451ad2-0215-45e0-99e7-b1814f124fa9`。没有更改已保存 SSID、密码或连接偏好。

第二轮另有 `wifi-2e2990fc-eb24-4672-9477-5df721f6c7eb` 为 FAIL：Launcher 输入提交正逢自动息屏，Owner 返回 `invalid_state`，没有执行网络扫描。保留该 attempt；从已息屏状态明确唤醒后独立重测通过，不把原 FAIL 改写为 PASS。

表盘切换、重启稳定 ID、时间校准和截图证据见 [031 设备记录](../../031-chronos-dials-research/records/2026-10-17-watchface-device-acceptance.md)。SNTP 成功后时间/日期显示并跨分钟刷新；重启刚开始未同步时明确隐藏，未伪造数据。

## App 回归与资源边界

同一候选的标准 `resources` suite attempt `20261017T141854Z-972853f3-b19f-4f99-96e5-e3f268df0ef6` PASS，45 个步骤，三轮 Native Hello 和 Runtime Hello 启动/详情/Home/息屏唤醒；Runtime 还覆盖 deferred Back 等待确认时 PWR Home。最后为 Watch Face、亮屏、无前台实例、无残留 input。没有启用音频播放套件。

Water 经真实 Launcher 第 5 页打开，合成搅动、全局 Quick Settings 覆盖/恢复、20 秒无请求窗口、设备截图与 PWR Home 均 PASS。截图显示实际水面与纸船；没有“倾斜不可用”提示。该 20 秒窗口 QMI 重初始化计数为 0，不据此推断物理方向或长期 IMU 已完全验收。原始证据为 `launcher-water/` 和 `water/`。

完整统一检查最终 PASS，包含生产 Display 初始化预算回归、真实 GUI parser 与资源错误门槛；最后一组跨模块 200 项、跳过 2 项。对当前候选的 15 份已采集 serial 日志（包括最终 Home 确认）离线复查，已知资源失败为 0；其中包含保留的输入失败 attempt，不能把“没有资源错误”扩展成所有 attempt 均通过。

当前普通配置未启用 `CONFIG_ESPOCKET_M6_RESOURCE_TRACE`，因此上述重复 App 操作只证明受测路径没有已知资源错误，没有测得各 App 内部 heap/stack 峰值与返回稳态数值，不宣称无泄漏或通用安全余量。启动 numeric 采样、静态占用、App 运行证据分别保留；音频、TLS/聊天、安装峰值、LittleFS/NVS 实际容量和物理输入仍不在本轮通过范围。
