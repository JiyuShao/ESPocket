# 三张 Watch Face 合并候选与设备验证

日期：2026-10-17。对应 [04 验收票](../issues/04-watchface-acceptance.md)；设备 `c60a29d3b`，USB 串口 `/dev/cu.usbmodem2101`。使用真实 Owner 的合成输入和设备 RGB565 截图，不代表已验证物理手指、面板配色或声学效果。全程未执行聊天、声音播放或 HID 配对/主机输入。

## 可追溯输入与构建

- 三项顺序为 TIGER → Space → Blue Arctic；全部 accepted，无失败项。源文件、语言/点击决定、无损编码与此前失败见 [输入记录](2026-10-17-watchface-inputs.md)。
- 输入清单 SHA-256：`6cd07887941cf81fc386fb1b13c23d77571c0864c79543b3dc975720a5cd6a67`。
- Python adapter SHA-256：`34ebd20bbb78f0dd1b89592e52613ca501ed9779643d0f5090290b54dd93aeb8`。锁定 MIT 上游 commit `7ba3a93b1d2882c4e990927f13c8b0a2bdafbf61`；原始输入、预览和逐项产物摘要保存在生成 manifest，转换器快照另存候选证据目录。
- 最终构建目录 `/private/tmp/espocket-watchface-wifi-v2-20261017`，候选 identity `c98a86687`，input fingerprint `685cf0006f778e3e2f81d6153f94e8892cd3b8bf311392e1a26ca54b6a0575d0`。
- App 14,016,048 bytes，SHA-256 `f5f20460ee3c3facb10a6660a153b9503a64645abb4b992adfef94dbb280082a`；14,680,064-byte App 分区剩 664,016 bytes。静态 DIRAM used/free 246,057/95,703 bytes，IRAM 16,384 bytes，外部 BSS 14,448 bytes。静态占用不能替代运行期内存验收。
- 116 项候选产物摘要、52 项已跟踪 firmware 修改与全部 Shell 文件匹配检查通过。完整候选、ELF/map、配置、patch 输入、原始截图和日志位于本机 `build/watchface-wifi-v2-20261017/`。
- 仅刷 App `0x60000`，Flash hash 与 USB identity 校验通过；没有写 NVS、LittleFS、models、bootloader 或 partition table。

`python3 scripts/check.py` 最终全部通过，跨模块最后一组 200 项、2 项跳过；Shell 23 项，其中转换专项 8 项。真实 GUI parser 4 项包含合并后的全部表盘模板。首轮统一检查遇到另一份并行编写的调研文档暂态链接错误；链接完成后重新运行整个统一检查通过，未用局部检查掩盖失败。当前 Markdown 413 份通过。最终检查原始日志为 `/private/tmp/watchface-wifi-v2-host-checks-final.log`。

这些构建与检查绑定冻结的三张资源快照。验收收尾时另一会话已按 [07](../issues/07-additional-watchfaces.md)追加 A Clean Outline/BatSlap、转换器适配和生成资源，并明确不执行其完整固件构建；本轮没有覆盖这些改动，也没有把五张工作区再次构建或部署。归档时全部 Shell 文件与冻结输入一致；后续当前工作区与本候选存在已知差异，不能继续声称逐文件完全相同。三张 adapter 以 `conversion-tool/` 归档快照和冻结生成 manifest 的摘要为准。

## 合成输入、截图与失败保留

第一次选择器脚本仅给出 Press/Release，没有发送超过 600 ms 的持续 Pressing 采样，设备仍显示 TIGER；随后手势进入普通 Home Space 导航而超时。该 attempt `switching-3d73bda5-6167-4da3-a863-e05d7f29783f` 为 FAIL。真实 `TouchInputSequence` 逐个发送给定点，不补造静止采样；脚本增加 700 ms 的 pressed 点后独立重测，未修改固件或覆盖旧记录。

第二次 attempt `switching-e668190e-9692-422d-a504-4b04444ef362` PASS，共核查三张实际渲染图、选择器名称、循环顺序和确认后的无浮层状态：

- 移动 16px 的长按取消；随后 PWR 直接息屏，证明没有进入选择器。
- 静止长按进入 TIGER 选择模式，向左依次 Space、Blue Arctic、TIGER，向右回 Blue Arctic。
- 选择期间顶部下拉 Quick Settings，再收起恢复 Blue Arctic 与选择浮层。
- 左边缘向右划切换到 Space，不执行 Edge Back。
- 切回 Blue Arctic 后 PWR 确认但不息屏；下次 PWR 息屏，唤醒仍为同一表盘。
- 再次长按、点击确认；确认后 PWR 直接息屏，唤醒显示不带选择浮层。

第二轮硬件复位后，attempt `restore-319e8c2f-8988-4000-9b83-0de428e2dc07` PASS，实际截图确认 Blue Arctic 的背景/电池图层和选择器名称恢复。此时 SNTP 尚未同步，时间/日期隐藏并明确显示 `Waiting for time sync`；不能将其描述为日期缺失或伪造已校时。第一轮已校时截图中 TIGER/Space 的秒数随时间更新，三张均显示真实 93% 电量；期间跨分钟，Blue Arctic 从 22:11 刷新为 22:12。

## 验收边界

Wi-Fi 三轮启动/扫描与其余 App 回归归 [032 修复记录](../../032-resource-contract/records/2026-10-17-wifi-startup-memory.md)持有。Sound 实际因 ES8311 I²C 错误禁用，未验证 Mute ON，未播放音频；不将截图灰色开关当作已静音。

最终 `final-state/home.png` 已查看，Blue Arctic 在第三次启动后完成 SNTP，同步显示 22:22、星期/日期及 93% 电量，没有等待校时提示或选择浮层。最终 Owner 快照为 Watch Face、亮屏、无前台 App、inputBusy=false。该截图也只验证当前日期/电量，不能代替跨日或电量变化条件。

物理长按、边缘滑动、最终面板色彩与放大清晰度尚需用户确认。零 catalog 的错误页/PWR、失效稳定 ID、存储失败与 GUI 创建/销毁失败已有 host 回归，但未为这些故障条件再刷专用镜像。未人工改变系统日期或电量，因此日期跨日与电量变化的物理路径未验；本票保持开放，不用已完成的普通路径代替这些条件。
