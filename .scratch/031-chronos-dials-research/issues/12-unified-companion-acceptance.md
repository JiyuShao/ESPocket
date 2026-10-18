# 12 — 精灵与静态表盘统一候选验收

**What to build:** 接管已完成的精灵源码，与已验收四张静态表盘及底部反馈组成同一固件，保留已验证的 Launcher／Settings，完成隔离构建与静音设备回归。

**Blocked by:** 无；11 的源码／host 已完成，用户明确授权本会话接管烧录与测试。

**Status:** resolved

- [x] 实际完整链接检查 App 分区；必要时无损压缩静态图像，不降低分辨率、不删除已有 App、不覆盖文件系统。
- [x] 新增压缩使用 LVGL 原生格式，由真实 decoder 持有解压与行缓冲；host 验证像素、透明度、部分行、失败清理与重复释放。
- [x] 记录冻结输入、补丁、配置、资源、App／ELF identity 与分区余量；只刷 App 前核对设备旧镜像备份。
- [x] 同一候选检查正常启动／WiFi、五项选择器、静态渲染、精灵触摸反馈与息屏轮换、覆盖恢复和既有 Native／Runtime 静音路径。
- [x] 记录实际截图、失败与未验证范围；不把合成输入称为物理手指或按钮验证，不启动聊天、音频播放或实际 HID 输入。

## Comments

2026-10-18：用户要求等「设计并移植表盘切换」完成后统一接管；已读取该会话并确认空闲完成。本轮仅接管完成的精灵源码，保留四张候选的 Launcher／Settings，不混入并行改版。

首轮 App 为 `0xea3f20` bytes，超过 `0xe00000` 分区 `0xa3f20`（671,520 bytes），构建正确拒绝；未烧录。原生无损 RLE 将静态图像存储从 1,364,105 降到 494,087 bytes，像素与预览不变；实际解码、完整构建与设备门槛分别执行。

设备旧候选 `a37684dbd` 已读回核对，App SHA-256 与归档一致。NVS、LittleFS、models、bootloader 和 partition table 不在此次写入范围。

统一构建、真实渲染缺口、启动栈修正与设备复验进度见[本轮记录](../records/2026-10-18-unified-companion-acceptance.md)；构建／启动成功不替代普通候选的最终设备验收。

## Resolution

普通候选 `80bafd5cd` 已完整构建、只刷 App 并完成本票范围内的静音自动验收：五项表盘、八角色轮换与逐像素比对、八个 Native App、六个适用系统套件共 276 步、100 次实际亮度拖动、Wi-Fi 和 USB 硬件复位恢复。结束时 Mute On、亮度 20%、精灵 Watch Face。最终证据索引与 66 张实际帧位于本地 `build/unified-watchface-20261018/`；具体身份、失败和告警见[统一验收记录](../records/2026-10-18-unified-companion-acceptance.md)。

物理触摸／PWR GPIO、面板主观效果、声音／打断／防回音、实际 FPS／倾斜方向、白天动画、真实 30 分钟／跨日与电量变化、故障 catalog 专用镜像仍不在本票静音自动验收的通过范围；[04](04-watchface-acceptance.md) 的未完成条件保持开放。
