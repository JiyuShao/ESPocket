# 电子吧唧开源调研与设计依据

日期：2026-10-17。本文保存源码与仓库文档核查事实，以及由这些事实推导的设计建议；建议不表示已经实现或已经通过设备验证。本次仅调研和设计，不修改 firmware、不构建、不刷机。

## 调研结论

优先参考 `btls4258/electronic-badge` 的手机处理与 BLE 传图闭环，参考 `nbtca/CABadge` 的壁纸库、显示模式和动画资源思路；`Glebka/esp32-animated-badge` 适合后续 GIF 播放研究。The-Badge 与目标板完全相同，但其重点是鼠标、时钟、录音与小游戏，不能因为名字叫 Badge 就把它当作现成传图相册。

推荐设计一个独立的 Native“吧唧”App，始终在同一个角色画面中展示与互动。每份作品包含一个或多个状态及事件切换规则：单状态保持显示，多状态按点击、计时或后续传感事件变化。手机编辑后通过 BLE 导入，素材管理通过独立入口打开。用户已明确希望两种体验统一，不设置“展示 / 互动”模式切换；以下状态与页面细节为设计草案，尚未进入实现。

用户已明确“先给设计，先不要动代码”。本次只查询公开资料、只读核查源码和保存调研文档；未修改 firmware，未执行上游源码或构建、未访问设备。

## 搜索与证据范围

2026-10-17 使用 GitHub 公开仓库搜索 `esp32 吧唧`、`电子吧唧`、`esp32 gif badge`、`esp32 badge`、`esp32 anime`，再读取作者 README、固定版本源码、LICENSE 与限制说明。未把论坛帖子、仓库描述或星数当作功能已完成的证据；下文区分代码实现、作者报告与本次设计推断。没有声称这些项目在本机编译或在目标板运行通过。

### 重点项目

| 项目与固定快照 | 硬件 / 形态 | 可核实的实现 | 借鉴价值与适配代价 |
|---|---|---|---|
| [btls4258/electronic-badge](https://github.com/btls4258/electronic-badge/tree/6451b75705e8f5cc77b59f3c0562bf5380541aa4)；`6451b757`，2026-07-25，MIT | ESP32-S3 SuperMini + GC9A01，240×240 圆 TFT；Flutter 客户端 | 手机导图/GIF、圆形预览、RGB565 帧打包、BLE 分包、分块/整包 CRC、进度、取消与完成后应用 | 本次最相关的传图端到端参考。原媒体常量固定 240×240、原版使用自己的 NimBLE/存储/播放器；需按 466×466 与 ESPocket Owner 重新适配，不是导入即用的 App |
| [nbtca/CABadge](https://github.com/nbtca/CABadge/tree/e8f3f0a53b935e7422bb106a306fd9c63ddf1fed)；`e8f3f0a5`，2026-09-30，MIT | ESP32-S3R8 + ST77916，360×360 圆触屏；专用硬件、固件与电脑工具 | 壁纸库、切换、USB/HTTP 上传、EAF 动态壁纸、逐帧 timing；BLE 为状态/管理 | 展示产品体验和素材管理最贴近。README 明确没有 BLE 传图/OTA；EAF 转换器没有随仓库发布，不能称为开箱即用的 GIF/视频导入链路 |
| [Glebka/esp32-animated-badge](https://github.com/Glebka/esp32-animated-badge/tree/117d193a471823671d0dc362a0ea4f1b5cb1debc)；`117d193a`，2026-03-29，MIT | Waveshare ESP32-S3 Touch AMOLED 1.8，microSD；Arduino / PlatformIO | SD 卡 GIF/PNG、手动/自动/playlist 模式、按钮与电量叠层；实际使用 AnimatedGIF / PNGdec / bb_spi_lcd | 借鉴动画解码与播放模式。不是本板的 1.75C，存储与屏幕驱动路径不同；没有此次所需的 BLE 传图链路。README 的 15–20 FPS 是作者在其设备上的描述，不能外推到本项目 |
| [curisama/The-Badge](https://github.com/curisama/The-Badge/tree/76172dfaf0fa0ffedee91a61da3261afdde56ce3)；使用 ESPocket 已锁定的 `76172dfa`，MIT | 与本项目相同的 Waveshare 1.75C，466×466 AMOLED | BLE 触控板/空中鼠标、时钟、录音与小游戏；本地已选取七个 App 的迁移输入 | 最适合同板显示/输入和资源寿命的参考；不提供本次要设计的用户照片素材库与 BLE 导图。整套固件的 Launcher、无线与电源控制不能直接搬进 App |

这里的 MIT 指项目原创代码的根许可证；依赖库、字体和角色素材不因此自动获得同一许可。只有真正选择复用的文件才进入后续精确来源锁及许可盘点。上述表格不建议现在复制上游固件。

### 重点源码核查

1. `electronic-badge` 的 [协议定义](https://github.com/btls4258/electronic-badge/blob/6451b75705e8f5cc77b59f3c0562bf5380541aa4/firmware/components/badge_ble/include/badge_ble_protocol.h)包含设备信息、BEGIN / DATA / FINISH / ABORT、200-byte 数据上限、offset、CRC16 与 CRC32；[接收实现](https://github.com/btls4258/electronic-badge/blob/6451b75705e8f5cc77b59f3c0562bf5380541aa4/firmware/components/badge_ble/badge_ble_transfer.c)检查严格顺序与写入长度，完成后先验证再提交/应用。不能因有 offset 就宣称已经支持跨断线续传：此实现拒绝非预期序号/offset，错误会终止当前接收。
2. 其 [Flutter 媒体编码器](https://github.com/btls4258/electronic-badge/blob/6451b75705e8f5cc77b59f3c0562bf5380541aa4/app/lib/core/media/badge_media_encoder.dart)把每帧 RGB565 和 duration 放进自定义媒体包；[媒体常量](https://github.com/btls4258/electronic-badge/blob/6451b75705e8f5cc77b59f3c0562bf5380541aa4/app/lib/core/media/badge_media_models.dart)固定 240×240。手机能选择 GIF 不等于板子在解码原始 GIF。仓库有 Android/iOS 工程，但本次没有验证两端真机连接或发布条件。
3. `CABadge` 的 [README](https://github.com/nbtca/CABadge/blob/e8f3f0a53b935e7422bb106a306fd9c63ddf1fed/README.md)、[BLE GATT 实现](https://github.com/nbtca/CABadge/blob/e8f3f0a53b935e7422bb106a306fd9c63ddf1fed/firmware-v7/usb_screen/device/src/ble_service.c)与 [HTTP 上传服务](https://github.com/nbtca/CABadge/blob/e8f3f0a53b935e7422bb106a306fd9c63ddf1fed/firmware-v7/usb_screen/device/src/wallpaper_service.c)一致：BLE 提供状态及控制特征，上传走 USB/HTTP。不能把“有 BLE 连接”读成“已支持 BLE 发图”。
4. `CABadge` 的 [EAF timing 文档](https://github.com/nbtca/CABadge/blob/e8f3f0a53b935e7422bb106a306fd9c63ddf1fed/docs/EAF_TIMING.md)说明转换器仅在作者本地维护；设备侧接受受限 360×360 调色板/RLE 资源及 timing，并不直接播放任意 GIF/MP4。其 [壁纸存储](https://github.com/nbtca/CABadge/blob/e8f3f0a53b935e7422bb106a306fd9c63ddf1fed/firmware-v7/usb_screen/wallpaper_store.c)采用内容校验和最后提交记录头的思路，值得借鉴导入失败保留旧图的行为。
5. `animated-badge` 的 [播放器源码](https://github.com/Glebka/esp32-animated-badge/blob/117d193a471823671d0dc362a0ea4f1b5cb1debc/src/gif_player.cpp)实际调用 AnimatedGIF 逐帧播放，并持有画布/工作缓冲；[PlatformIO 配置](https://github.com/Glebka/esp32-animated-badge/blob/117d193a471823671d0dc362a0ea4f1b5cb1debc/platformio.ini)说明它直接使用 Arduino 显示库。可研究算法和解码边界，不能把直接 LCD 写入照搬到 ESPocket 的 GUI 生命周期。

### 次级候选与排除理由

- [Azsoft-jp/MCard-StarterKit](https://github.com/Azsoft-jp/MCard-StarterKit/tree/9a222d5b36608b998b6125f48f024d7c7878f1de)，MIT：网页媒体准备、分包与 ACK/retry 实验有参考价值，但 [V1 ESP32-S3 说明](https://github.com/Azsoft-jp/MCard-StarterKit/blob/9a222d5b36608b998b6125f48f024d7c7878f1de/firmware/v1-esp32s3/README.md)明确是骨架，GPIO 为占位、显示控制器未实现、返回样例 ACK。不能当成成熟吧唧固件推荐。
- [yahoofunny/esp32-badge](https://github.com/yahoofunny/esp32-badge)：作者 README 描述 1.85B 圆屏相册、GIF 与养成桌宠，产品交互值得继续看；根许可为 AGPL-3.0，与前三个 MIT 候选的复用条件不同。本次只读了作者 README，没有完成源码审核，因此不把其完整功能当作本次已验证结果。
- [fourthstanza/esp32-display](https://github.com/fourthstanza/esp32-display/tree/9050ac12ade9cc97995641dc012e1bfcd3163f9e)：Waveshare 1.28 GIF 徽章早期实现，存在 GIF 转数组工具；根 README 很短，仓库树未发现顶层 LICENSE，不列为首选代码复用来源。第三方 node_modules 的 LICENSE 不能代替项目本身的授权。
- [houyawei-NO1/Electronic_Badge](https://github.com/houyawei-NO1/Electronic_Badge)：本次读取的 README 只有“电子吧唧-AI天气壁纸版”，不足以判断实现边界，未做进一步核查。

## ESPocket 适配核查

### 结论与现有基线

ESPocket 已有实现电子吧唧的显示、导航、存储和生命周期基础，但当前没有可以直接打开使用的电子相册 App，也没有图片上传业务。首版可以作为普通 App 交付，展示用户导入的角色图片；无需替换 Watch Face、Shell 或 The-Badge 整套固件。以下“已有”指源码能力，不代表本次完成了真机验证。

本地 [Badge 来源目录](../../../firmware/native_apps/badge/README.md) 明确只是不可编译、不可安装、不可注册的迁移参考输入；[来源锁](../../../firmware/native_apps/badge/upstream.lock.json) 固定 The-Badge commit `76172dfaf0fa0ffedee91a61da3261afdde56ce3`。已选择的游戏、流体、球体与鼠标源码及其图标/材质不能等同于“用户上传照片并管理相册”。[028 Spec](../../028-badge-native-app-migration/spec.md) 的产品范围是七个 Native App，不包含新增 App Card；[System 装配](../../../firmware/components/espocket_system/src/system.cpp) 也没有电子吧唧 App 注册。

| 能力 | 已有事实 | 电子吧唧仍需设计或实现 |
|---|---|---|
| 全屏静图 | Native App 可使用完整 466×466 画布；太阳系已有 RGB565 图像呈现与生命周期内清理 | 相册模型、图片导入、圆形裁剪预览、当前图片与失败占位 |
| 手动换图 | App 可拥有普通非边缘手势，System 保留默认导航与输入仲裁 | 点击/滑动映射、首尾边界、图片切换时资源寿命 |
| 轮播 | 既有 App timer、pause/resume 和受控异步工作模式可以复用 | 轮播间隔、是否循环、暂停后的计时恢复；轮播不能伪装用户活动 |
| 图片持久化 | Core 有按 App 身份隔离的 data/files/cache 目录，Storage 有二进制读写、重命名 | 图片目录、容量限制、导入临时文件、验证后提交、相册索引与损坏恢复 |
| BLE 接收 | HAL Peripheral 有写入/无响应写入/通知、MTU 与连接事件 | 接收会话、分包/流控/校验/取消、接收端客户端、准入与真实传输验证 |
| 动图 | 现有自绘 App 能呈现连续 RGB565 帧 | GIF/视频解码与相应业务并未因自绘能力而存在；格式和性能要单独定范围 |
| App Card | 现有 Native Card 与声明式 Runtime Card 已有独立呈现生命周期 | 动态图片刷新接口、业务数据读取、Card 配置入口与横滑冲突 |
| 前台常亮 | Native manifest 与 Runtime package 均有 `keep_screen_on`，System 已执行 | 用户可理解的展示模式与耗电/亮度策略；不新增绕过电源 Owner 的循环 |

表中显示/输入来源为[太阳系 README](../../../firmware/native_apps/solar_system/README.md)、[RGB565 呈现源码](../../../firmware/native_apps/solar_system/src/orbit_content.cpp)、[Native 自绘 API](../../../docs/development/native-content-api.md)和[手势 ADR-0020](../../../docs/adr/0020-shell-navigation-commits-on-release.md)；存储及 BLE 的具体限制见下文；Card 与常亮来源为[App 开发 API](../../../docs/development/app-navigation-card-api.md)。

### 图片格式、内存与显示

现有 GUI image loader 支持 LVGL `.bin`、`.png`、`.jpg/.jpeg`，JPEG 在 ESP 上依赖启用 `ESP_LVGL_ADAPTER_ENABLE_DECODER`，不能因为 LVGL 自带 `TJPGD` 关闭就判断 JPEG 不可用。核查的一手源码为锁定依赖中的 `brookesia_gui_lvgl/src/props.cpp` 与 `src/props_image.cpp`；依赖身份由 [dependencies.lock](../../../firmware/dependencies.lock) 固定。已有[PNG 内存与像素格式补丁](../../../firmware/patches/espressif__esp_lv_decoder/0.4.3/001-copy-opaque-png-as-rgb565.patch)只对完全不透明、且目标显示为 RGB565 的 PNG 转换成 RGB565；它先解码成 ARGB8888，转换时还可能同时持有第二块缓冲。

按 466×466、不计 stride padding 和 decoder 工作区估算，一张 RGB565 帧为 434,312 bytes（约 424 KiB）；ARGB8888 为 868,624 bytes（约 848 KiB）。两张 RGB565 帧约 848 KiB。压缩文件大小不能代表解码内存占用，更不能一次解码整个相册。以上为尺寸算术，不是设备峰值测量。太阳系现有[有界工作线程与双图像槽](../../../firmware/native_apps/solar_system/README.md)可作为资源寿命参考，不能从其存在推断任意 GIF 的帧率。

共享 decoded image cache 默认 512 KiB，最大可配置 2 MiB，不包括当前绘制缓冲、PNG 临时内存或缓存元数据；超预算图片绕过缓存，内存紧张时释放旧缓存仍不保证分配成功。该策略同时影响 Native 与 Runtime，来源为[固件图片缓存说明](../../../firmware/README.md)、[缓存 Owner 补丁](../../../firmware/patches/espressif__brookesia_gui_lvgl/0.8.5/008-own-image-decoding-policy.patch)与[配置](../../../firmware/components/espocket_system/Kconfig)。

因此建议由客户端先完成 EXIF 方向修正、裁剪/缩放和颜色转换，首版限制为不大于 466×466 的静态 JPEG/PNG，并明确压缩字节数及解码尺寸上限；具体阈值要由真实余量决定。角色立绘以 PNG 保真，照片可用 JPEG，圆形边缘用裁剪预览告诉用户哪些内容会被屏幕裁掉。重要五官、文字和操作按钮应放在圆内安全区域。Native App 可使用全屏；Runtime 包需明确声明 `supported_systems` 包含 `espocket`，否则现有兼容策略会使用居中的 329×329 安全 viewport。依据为[App 产品契约](../../../docs/design/product/04-app-contract.md)。

动图首版不应直接承诺 GIF、APNG 或 MP4。当前本地生成配置关闭 `LV_USE_GIF` 与 `LV_USE_ANIMIMG`；GUI loader 的上述路径也没有 GIF 分支。该生成配置不能代替最终候选身份，且修改构建开关本身仍不构成相应 App 能力。后续若加动画，需另选解码器或客户端转换的受限帧序列，限制分辨率、帧数、帧率与总时长，验证与 Wi-Fi/语音、Home、Quick Settings 共存。

### 存储与传图边界

产品构建使用 32 MiB Flash，其中 App 分区 14 MiB、LittleFS 17.625 MiB；这是分区预算，不能当成全部可供照片使用的空闲空间。内置 Runtime 包、安装应用及其他持久数据也使用 LittleFS。现有[分区表](../../../firmware/partitions_32m.csv)、[产品构建入口](../../../scripts/firmware/build_patched_firmware.py)与[Firmware README](../../../firmware/README.md)相互对应。根目录下本地生成的旧 `sdkconfig` 仍可能显示 16 MiB、关闭 PSRAM 或 BLE，不能据其推断当前产品候选的能力。

Core 的 `SystemApi::get_app_storage_paths` 为本 App 返回私有目录，`storage_write/rename/remove` 提供按调用者解析的访问。现有遥控设置已使用 AppData 临时文件与重命名，见[028 后端记录](../../028-badge-native-app-migration/records/2026-10-15-hardware-backends-and-offline-closure.md)。图片应作为可变用户文件存入本 App 的 files，索引/当前图保存在 data；不要写进受保护安装代码，也不要创建第二个 LittleFS/NVS Owner。

Storage Helper 的 `FSWrite` 接收 `RawBuffer`，但核查的 `brookesia_service_storage/src/service_storage.cpp` 按整文件二进制截断写入，当前 schema 没有分块 offset/append 上传接口。不能对每个 BLE 包反复调用整文件写入。首版可选择严格限制单张大小、在有界缓冲接收完整文件后交给 Storage 写入；若希望大文件流式落盘，应在真实 Storage Owner 增加受控写入会话，而非 App 的外部 RAM 线程直接操作 Flash。Flash I/O 必须沿 cache-safe 内部 RAM worker，依据为[Firmware README 的 IO 约束](../../../firmware/README.md)。这里的接收缓冲和写入会话均是提案，当前没有实现。

建议导入流程为：声明长度/格式/尺寸 → 有界接收 → 长度与内容摘要校验 → 解码验证 → 写临时文件 → Storage 确认重命名/提交 → 更新索引 → 显示成功。重名、断连、空间不足、写失败不能替换正在展示的有效图片；成功提示应以持久化结果为准。需要“接收图片”入口、剩余容量与失败重试，不能只画一个蓝牙连接图标。

### BLE Owner 的现状与缺口

既有 HAL 通用 `PeripheralIface` 支持自定义 GATT service、特征写入和 notify；锁定类型的默认 ATT MTU 为 247、连接数上限为 1。实际协商 MTU可能更小，应用 payload 也需要扣除 ATT 与自定义头部。`CharacteristicConfig` 现有字段为 write、write_without_response、notify，未提供 read、descriptor 或完整安全策略。以上来自锁定 `brookesia_hal_interface` 的 `bluetooth/ble/types.hpp` 与 `peripheral.hpp`；[028 的一手源码核查](../../028-badge-native-app-migration/records/2026-10-15-hid-owner-integration.md)记录这些基础接口，后续真正新增的 HID 能力则由下面补丁持有。

当前生产[第 009 份 HAL 补丁](../../../firmware/patches/espressif__brookesia_hal_adaptor/0.8.4/009-mouse-profile-in-ble-owner.patch)明确声明 `BleMouse` 与 generic GATT profile 互斥。`open_mouse()` 在 backend 已 initialized/started 时失败；它将 mouse profile 放进同一个 host/controller/GATT 生命周期，没有另外启动 NimBLE。因而“鼠标遥控连接仍在，同时手机 BLE 上传图片”不是现成能力。首版建议显式离开遥控、释放 HID，再打开吧唧的有期限接收会话；如未来需要并存，应先扩展真实 BLE Owner 的 profile 仲裁，不在 App 中初始化第二套 host。

`brookesia_service_helper/network/ble.hpp` 虽有 `Ble` service schema，但当前[生产依赖锁](../../../firmware/dependencies.lock)没有已集成的 `brookesia_service_ble`，本地 managed components 也只有该 helper 定义；不能把这个头文件当作已经可供 App 调用的服务或上传端。Native 可考虑沿真实 HAL Interface 封装本业务需要的有限端点；Runtime 若要使用同样能力，需要存在真实、可授权的 Service 或明确桥接入口。具体 seam 应在设计确认后再选。

现有 HID 的 bonding/加密及主机管理不能自动套给通用上传 profile：补丁中只有 `mouse_profile_` 启用 SC/bonding。传图仍需明确接收窗口、会话身份、准入、取消与会话结束后的资源释放。分包序号、允许长度、完整性校验、确认/流控是应用协议；继续使用标准 BLE，无需发明新的无线协议。协议和手机/电脑接收客户端均未在本仓库实现，当前也没有真实吞吐或完成时间数据。

### Native、Runtime 与 App Card 取舍

| 方案 | 适用之处 | 当前代价 |
|---|---|---|
| Native App | BLE/二进制文件、明确的图像缓冲所有权、之后的受限动画；已有自绘与有界 worker 模式 | 代码升级需固件交付；仍应复用 Core、GUI 与 Storage Owner |
| Runtime App | 先验证圆屏布局、包内预置图、纯图片浏览交互；可以独立发包 | 真实 BLE Service/安全二进制上传桥尚缺；自绘挂载首版没有 JS 绑定；不可直接借用 Native 内部对象 |
| App Card | Home Space 中显示当前作品的专门预览，点击进入完整 App | Card 不是常驻完整 App，也不具备任意后台收图或独立 JS 业务能力 |

两种 App 执行模型必须遵守同一生命周期，见[ADR-0003](../../../docs/adr/0003-native-and-runtime-share-the-system-core-contract.md)。自绘缺少 JS 绑定见[Native 内容 API](../../../docs/development/native-content-api.md)；Runtime Card 约束见[ADR-0014](../../../docs/adr/0014-runtime-card-starts-declarative.md)。以上建议偏向 Native，是针对本次硬件/文件需求的实施权衡，不是产品对 Runtime 的永久限制。

App Card 可先作为后续小范围预览设计，不应把全屏吧唧 App 直接塞进 Home Space。现有 `CardUi` 只公开 `set_text`，Native model 可在创建时提供 GUI/资源，但尚无对当前图的动态 `set_image`、原生自绘挂载或异步图片提交接口；源码见[CardModel](../../../firmware/components/espocket_navigation/include/espocket/card_model.hpp)。Runtime Card v1 的业务绑定只接受 App 名称/版本，动作只接受打开 App，不能读取相册索引并运行 JS 轮播。动态当前图 Card 需要有限扩展/重建策略，不能写成现成能力。

Home Space 拥有 Card 横滑，因此 Card 内的“左右滑换照片”会与系统导航冲突；轻量内容用点击/纵向操作，选图、轮播管理和传图进入完整 App。配置与可见生命周期、离屏/息屏暂停、PWR Home 规则见[Card 开发 API](../../../docs/development/app-navigation-card-api.md)与[ADR-0011](../../../docs/adr/0011-app-root-has-no-back.md)。

### 常亮、电源与首版设计建议

常亮能力已经有真实 Owner：Native `AppManifest.keep_screen_on` 与 Runtime `package.keep_screen_on` 均是不可变声明，默认 false；[System::handle_screen_timeout](../../../firmware/components/espocket_system/src/system_timeout.cpp)只为当前前台、Running 且声明 true 的 App 豁免自动息屏。暂停、Home 或停止后不再适用；实体 PWR 与显式息屏仍有效。[开发契约](../../../docs/development/app-navigation-card-api.md)没有授予任意后台点亮或跨实例电源控制权。

因此可建议“打开吧唧后保持展示，PWR/Home 随时退出”，通过既有声明实现。若要求在同一 App 内由用户即时切换常亮，现有不可变 manifest 并不是已完成的运行时开关，应作为独立电源策略需求设计。轮播动画、BLE 包抵达和后台任务不得假报用户活动来延长点亮；按[暂停/活动契约](../../../docs/development/app-suspension-and-activity.md)，有效用户操作才报告活动，Quick Settings 与息屏暂停动画/本 App 工作。亮度沿既有 Settings/Display Owner；续航、温升和 AMOLED 长期静态展示效果仍待真实设备评估，不能按电池标称值给出时长保证。

结合用户后续反馈，建议首版是统一体验的 Native“吧唧”App：Root 全屏呈现当前作品的当前状态，普通轻点交给角色规则，长按进入管理。单状态静图和多状态静图共享一套结构，先支持点击与计时切换；动画、摇晃触发、动态 App Card 继续按真实能力分阶段加入。导入只在显式“接收素材”页面开启；完整作品验证提交后再供展示，退出或断连保持已保存内容。

本建议沿用现有 Watch Face、Shell 和电源 Owner。用户已明确一个 App 内统一展示与互动，状态数量和切换规则决定内容行为。发送端平台、首批触发事件与素材预算仍待收敛；这里不生成代码或把方案写成已通过验收。

## 吧唧 App 设计草案

### 已确认的统一体验

2026-10-17 用户进一步明确：图片展示与互动都希望保留，并希望统一成一个模式；只有一个状态的内容保持呈现，互动由多个状态之间的切换表达。该方向取代此前提出的“展示 / 互动”两个模式，不要求用户手动进入互动。

App 暂定名“吧唧”。从 Launcher 打开就是当前作品的角色画面；用户观看时角色保持当前状态，发生已声明事件时角色立即回应。素材管理、导入和设置属于辅助页面。页面导航与作品内部状态是两个不同概念，角色换表情不创建新 Page。保留 ESPocket 的 Home 与 Quick Settings 规则。

### 作品、状态与切换规则

| 概念 | 含义 | 示例 |
|---|---|---|
| 作品 | 用户选择、导入和管理的一份角色内容 | 某角色的图片、表情集合或之后的动画集合 |
| 状态 | 角色此刻呈现的内容及播放行为 | 待机图、开心图、眩晕动画 |
| 切换规则 | 当前状态收到指定事件后，选择目标状态 | 待机收到轻点后进入开心；开心停留 2 秒后回待机 |
| 初始状态 | 打开该作品时进入的有效状态 | 待机 |

每份作品至少有一个状态，每个状态引用一份媒体资源。规则只声明有限事件、可选持续时间及目标状态，首版不引入用户脚本。初始状态与规则目标必须引用真实存在的状态；相同来源状态的同类事件首版最多有一条规则，避免无法解释的选择。

| 内容形态 | 作品状态 | 表现 |
|---|---|---|
| 普通图片 | 一个状态，引用静图 | 一直显示该图；没有已配置事件时，点击不改变角色 |
| 循环动图 | 一个状态，引用循环动画 | 画面可以持续动，但角色状态不切换；动画播放能力按后续范围交付 |
| 轻互动角色 | 待机、开心 | 轻点：待机 → 开心；计时 2 秒：开心 → 待机；两个状态都可先使用静图 |
| 更多反馈 | 待机、开心、眩晕等 | 可进一步配置摇晃、动画结束等事件；仅有多个状态并不会自动产生互动，仍需要切换规则 |

状态数量、每个状态的媒体和状态之间的规则分别定义：一张 GIF 的帧不是多个角色状态；有多张图片也不要求用户手动切换才能互动。没有适用规则时保持当前状态。首版暂建议在短暂回应期间忽略重复轻点，回应结束回到待机；是否允许打断、重播或切换到其他回应，后续按明确规则扩展。

不同作品之间的切换仍属于素材选择：左右滑换到另一个角色，加载它的初始状态。自动轮播可在作品之间切换，和同一个角色的状态机分开；近期发生角色互动时先延后轮播，避免点出回应马上被换走。初期不引入饥饿值、成长值等持续模拟；如后续增加，持久角色属性与当前短暂表情分开保存，不能靠状态数量冒充完整养成系统。

### 板端页面与输入

| 页面 | 看到什么 | 主要操作 | 返回 / 生命周期 |
|---|---|---|---|
| 角色画面，App Root | 当前作品与当前状态铺满圆屏 | 轻点产生角色事件；普通左右滑选择其他作品；长按打开管理入口 | Root 无 Back；PWR Home 离开；全局顶部下拉仍是 Quick Settings |
| 素材库 | 圆内安全区 2×2 作品缩略图分页，当前作品有标记 | 选择、查看该作品有哪些状态、删除；删除当前作品前说明下一份内容 | 子 Page 返回角色画面；管理输入不触发角色事件 |
| 接收素材 | 设备名、等待连接、接收 / 校验 / 保存阶段 | 开启有期限接收窗口；导入图片或状态集合；完成后选择立即展示 | Back 取消本次接收；Home 结束会话；断连保持旧作品 |
| 播放设置 | 作品轮播与顺序、5/15/30 秒间隔 | 默认手动选作品；轮播只使用已保存内容 | 保存后返回；不提供“展示 / 互动”模式开关 |

长按约 600 ms 唤出“素材 / 接收 / 设置”，普通轻点在释放后才发给角色，识别为长按、拖动或取消的同一次触摸不会再触发轻点。此设计避免“点一下既触发角色又打开工具栏”。管理入口有首次使用提示；需实现后真机检验长按发现性和佩戴误触。

控件摆在圆内中下区域，按钮命中区至少约 44 px，避开四角和最底部；图片可延伸到圆边界，重要文字和按钮放入约 329×329 的内接安全区。首版状态换图采用直接替换或轻量过渡，双图混合等效果在性能验证后决定。普通横滑只在完整 App 内容区选作品，App Card 中的横滑继续归 Home Space。

暂停时保留同次实例的当前角色状态和剩余计时，恢复后继续，不把被 Quick Settings 覆盖或息屏的时间计入角色回应；Home/停止取消旧实例事件。重新打开加载记住的作品及其初始状态，不恢复“开心剩余 0.2 秒”这样的短暂状态，也不重放过期动画结束回调。已保存的养成数据若未来存在，按另一类持久属性恢复。

前台常亮沿用既有声明，亮度沿系统设置，PWR/Home 随时有效。可变常亮开关仍需单独的运行时电源设计；状态动画和计时不会伪装用户活动，首版不承诺续航时长。

### 手机端编辑与导入

手机端也沿用同一结构：普通图片导入自动生成“一状态作品”；想互动时可为该作品添加状态并设置触发关系。单状态作品无需出现空的交互配置，多状态作品的编辑器用“轻点后显示什么、多久后恢复”等语言表达，状态机字段放在实现细节中。

1. 板子打开“接收素材”，手机连接对应设备；首次新设备由板端明确接受，同一时刻只接收一个发送端。
2. 手机导入原图并处理 EXIF 方向，使用实屏一致的圆形预览进行拖动、缩放和裁剪；重要五官、文字提前检查圆边界。
3. 普通图片直接保存为一个状态；互动作品可添加“开心”等状态，为各状态选图，设定初始状态，以及轻点/计时切换。手机预览中可直接点击测试响应。
4. 客户端渲染最终画布；“铺满”覆盖画布后受圆形裁切，“完整显示”需要把整图真正放入圆内。首版可保守使用内接正方形、外围黑底。
5. 手机先读取设备支持的媒体、事件、尺寸和容量，再发送作品描述与引用资源。完整性、状态引用和媒体验证都通过，才提交新作品并显示“已保存”；不把半套表情提前供选择。
6. 完成后选择“立即展示 / 仅加入素材库”。接收失败可以明确重试，原有作品与当前展示保持有效。

静图阶段用 JPEG/PNG，透明 PNG 在客户端合成到选定背景，手机保留原图/构图信息，设备保存处理后的版本。状态引用同一资源时可以复用，避免为每个规则重复保存图片。普通图片、互动状态集合和之后的动图都沿同一个导入入口，最终文件格式尚未冻结。

Flutter 可参考现有项目的编辑与 BLE 传输结构，实际手机/电脑平台仍待确定。网页发送需要确认 Web Bluetooth 支持，不能把普通 iPhone Safari 当成可用入口；Android/iPhone 客户端都保留真实连接验证条件。

### 传输与存储约束

每份作品保存稳定 ID、名称、缩略图、初始状态、状态列表、规则及资源引用；App 单独保存素材顺序、当前作品和轮播设置。设备目录不由显示名称决定，删除只针对本 App 已确认拥有的作品。

底层继续使用标准 BLE GATT，业务约定能力、开始、数据、进度、提交和取消。接收会话绑定连接与单次身份，分块携带 offset/序号，结束核对长度和摘要；块大小依据协商 MTU。原子提交的业务单位是一份完整作品，包含有效描述和所有必需资源；任一资源缺失、格式/触发事件不支持或引用无效，都不替换旧版本。是否更新已有作品及规则版本兼容留待协议设计。

Storage 首版可用有界缓冲接收受限文件，再沿真实 Owner 写临时文件并确认提交；多资源作品在全部资源就绪后发布索引。跨断线续传、全局大文件流式写入不是现成能力。单资源字节上限、状态数和作品总容量由设备余量确定，不承诺固定数量。

### 分阶段建议

| 阶段建议 | 用户价值 | 进入条件 |
|---|---|---|
| 第一版 | 统一作品/状态/规则结构；单状态静图、多状态静图的轻点和计时回应；BLE 导入、作品库与保存恢复 | 同一角色画面完成观看与互动；状态引用、计时/输入仲裁及导入失败恢复成立 |
| 第二版 | 状态内短动画、动画结束触发、摇晃回应、客户端合成装饰 | 动画/IMU 能力可用，事件仍沿相同模型；限制帧时长、解码内存和素材预算 |
| 后续 | 当前角色 App Card、持续养成属性、更多客户端 | Card 图片更新、持久属性与前后台时间策略分别有清晰设计 |

不直接沿用参考项目的未压缩全帧包：466×466 RGB565 每帧 434,312 bytes，约为 240×240 的 3.77 倍；按 20 FPS 保存整帧，1 秒约 8.28 MiB，尚不含包头。这只说明资源成本，不是性能承诺。多状态静图可以先提供互动，动画格式和固定帧率不需要在本次冻结。

### 后续需收敛的选择

- 发送端首先覆盖 Android、iPhone、电脑，还是其中一端。
- 轻点回应以外，第一批是否还必须有摇晃、动画结束或其他事件。
- 第一版是否要求动态媒体；当前建议先以多状态静图验证统一体验，随后沿同一模型加入动画。

这里只更新设计文档，不进入代码实现。用户已确认的统一体验在后续设计中继续成立，不重复询问是否拆 App 或拆模式。
