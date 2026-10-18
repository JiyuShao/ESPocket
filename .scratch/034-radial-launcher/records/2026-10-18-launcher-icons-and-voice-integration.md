# 2026-10-18 — Launcher 图标与精灵语音统一集成

范围由 [034/03](../issues/03-launcher-icons.md) 与 [031/15](../../031-chronos-dials-research/issues/15-japanese-companion-audio.md) 持有。用户报告大白边和 Native App 缺图后，追加要求接管「设计并移植表盘切换」会话的最新交付。新交付是角色语音，不是重新替换表盘布局。

## 实现与归属

绘制项目自有 SVG，生成透明 64px PNG；七个 Native App 各自在 manifest 声明 `launcher_icon`、`images/index.json` 与自有资源目录。产品 CMake 从各 App 注册的资源包路径 staging `res/`，校验 imageSet、PNG 尺寸与源／输出字节。Shell 不按动态 App identity 选择图案；Core 原有注册、preload、释放和启动规则不变。源码与生成方式见 [Launcher artwork](../../../scripts/firmware/icons/README.md)。

Shell 四个固定入口和通用 fallback 使用编译期 I4 图像，共 10,560 bytes 像素 payload；七个 Native PNG 共 6,322 bytes。图标从 48px 改为 64px，承托底仍为 72px，原白底改为两个主题下均有对比的深色。保留 Runtime／Store App 自有图案。无新 timer、线程或整帧缓冲。

语音逐项核对交接的 41 个 SHA-256，包含皮卡丘摸摸 A／投喂 B、卡比兽独立互动录音、伊布及小火龙录音。保留此前 AudioPlayback 绑定生命周期修复，采用 16 kHz mono 借用 Flash 播放，最长约 2.62 秒；期限按本条时长加一秒处理。十条 PCM 共 360,022 bytes，比原八条 stereo 少 45,654 bytes。其余四只只下混声道，耿鬼没有新增日语替换。来源和试听边界归 [031 语音记录](../../031-chronos-dials-research/records/2026-10-18-japanese-companion-audio.md)。

## 来源与检查

统一源 `/private/tmp/espocket-product-settings-source-v15-20261018` 继承 v14 图标与 v12 selector 原尺寸绘制修正，再叠加明确交接的音频文件。并行 Assistant 改动不包含在候选中。App-only 的旧边界为保留用户文件；本次图标需额外迁移 LittleFS，但不使用全新构建卷覆盖设备。

首次 v13 检查和构建遇到主机磁盘不足；另发现新 Launcher 图像使用直接 ID，违反 `${image.<id>}` parser 契约，以及 LVGL descriptor 漏初始化保留字段。修正后重新冻结为 v14；失败候选均未部署。Solar System host fake 补齐真实 manifest 字段，未放宽错误断言。

`python3 scripts/check.py` 最终退出 0：22 组共 351 tests、3 skips，Markdown 和 lifecycle parser 通过，日志 `build/monochrome-system-20261018/check-v14.log`。本次命令读取的当前源码已包含全部新语音与图标；v15 冻结后另对该源码执行 PCM 和 Companion 定向回归。v14 图标候选 `ef11ac0c7` 构建通过但未部署；追加语音后另生成统一候选。

空间清理仅限确认无打开文件的旧构建 `.o/.obj/.a`，每项路径／大小／hash 留在本地 receipt；保留所有源码、ELF、bin、map、配置、设备备份与候选。

收尾 Markdown 检查首次因本地可选上游 Settings 依赖被重整而缺少历史引用目标失败；从 v15 冻结源码恢复该忽略目录的 78 个参考文件并逐项验证 SHA-256，复检通过。不新增产品依赖、不修改历史链接；恢复 receipt 和原始失败日志均保留。

## 部署与真机结果

统一 production 候选已完成构建、归档和实际组件／配置／输入校验：

| 项目 | 结果 |
|---|---|
| 镜像 identity | `77f910e7c` |
| App bytes | 14,542,560 |
| App SHA-256 | `14270f11d03d68168884e35edefdb577d923e38c9735054735e99584134cce73` |
| 输入 fingerprint | `db2c19c27a90ea3fccfd555d5fbcbd0c0af746ba90818d2529967864dc1a0637` |
| App 分区剩余 | 137,504 bytes |
| 新增 Native 图标文件 | 14 |
| 原文件字节保持不变 | 262 |
| 作废的派生 Core 验证记录 | 8 |
| LittleFS 剩余 | 13,242,368 bytes |

读取设备当时的完整 LittleFS 备份，在副本上只增加图标；按 ADR-0019 作废外部写卷后的派生校验记录，用户 App／数据／缓存内容保留。重新挂载副本并逐文件核对 inventory；备份摘要不变。只刷 `factory` 与该迁移卷，两者 Flash hash 校验通过；NVS、模型、bootloader 和分区表不重写，未使用 fresh LittleFS。

启动探针 `boot-v15/report.json` 通过，确认启动标记、Wi-Fi/IP 与 RX=10，未发现已知资源分配错误；不是完整资源预算。原日志有一次 touch read failure 及对应 Display warning，不把此探针当作实体触摸通过。后续合成输入也不替代真实触摸。

`launcher-7adb65c0-1eab-47dc-acce-920aff8db04b/` Launcher 完整通过；三页实际截图确认大白边消失，七个 Native 图标在首次启动 App 之前即可显示，Runtime 自有图案保留。分页循环、横滑边界、Quick Settings 恢复原组、各页下拉 Home、重进首组和短拖取消均通过。

`native-apps-baa4d899-a73f-4586-be1b-5ea1260a9815/` 八项均通过：BLE Remote、Brick Breaker、Bubble Wrap、Calculator、Gravity Maze、Solar System、Pinball 和 Water。各项覆盖启动、运行、Quick Settings、恢复与 Home；三项带额外页面操作。观察窗口内未记录 IMU 重初始化，但不由该短窗口推断长期稳定或真实游戏帧率。

`quick-settings-4a74b9e3-60f4-49b0-a086-6545dfc61b9f/` 全部通过：真实静音状态 On/Off、亮度拖动及恢复 20%、Wi-Fi Off/On 恢复连接、Settings 入口与 Home。最终保留原 Mute Off、Wi-Fi On；没有播放音频。

`switching-c5c8ca3e-8c15-472a-9ae5-6124854d1edf/` 完整通过：移动长按取消、静止长按进入、五张循环与反向切换、顶部 Quick Settings 返回选择态、边缘横滑仍切表盘、PWR 确认后再次 PWR 息屏并唤醒、点按确认。沿用原 240ms 输入轨迹与失败断言，未放宽超时或忽略资源错误；本轮未复现 v11 超时，不据此推断所有负载下均已消除。实际截图确认 312px 原尺寸预览、标题、名称和按钮互不重叠；底部反馈与 Loading 保留原位置。

`full-1451374c-ad24-49f8-8aa1-9c546585b62d/` 五张全尺寸表盘依次选择、确认和采集均通过，最后回到原 Pokémon 表盘。选择页及全尺寸图像均取自设备 framebuffer，不以原型代替。

最终 `acceptance-v15.json` 校验上述五套报告均为同一已部署镜像且 PASS，记录各报告 SHA-256 与未验边界。完整本地证据位于 `build/monochrome-system-20261018/`；`device-gallery.html` 只展示该镜像实际截图，旧 v11 证据不改写身份。

## 验收边界

USB 合成输入、真实 Owner 状态和截图不替代实体触摸、PWR GPIO、倾斜方向、功耗、FPS 或声学验收。旧 Pokémon 声音已有人耳确认；新 mono 录音与长句不继承旧声音的听感结论。本次保持静音测试，不自动播音或执行 HID。
