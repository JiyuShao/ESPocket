# Chronos 表盘兼容性调研与接入建议

日期：2026-10-17。本文保存公开页面、固定上游源码和本地 ESPocket 代码核查事实；接入建议不表示已经实现、构建或在设备上验收。

## 结论

Chronos Dials 可作为受授权主机导出 `.bin` 的来源线索，不能作为 ESPocket 设备的匿名下载源。页面列出表盘目录和分享链接，但 `https://chronos.ke/api/dials/download?md5=<32位十六进制值>` 直接请求返回 `403 {"message":"No authorization key"}`；增加网页常见 `Referer`/`Origin` 头仍失败，页面 HTML 没有公开授权 key。授权信息应由 Chronos 应用持有，不能写入固件或假定可批量抓取。

第一阶段可复用 `fbiego/esp32-lvgl-watchface` 的主机转换思路，但必须扩展到目标板的 466×466：固定上游 commit `7ba3a93b1d2882c4e990927f13c8b0a2bdafbf61`，由受控构建机运行 `java -jar bin2lvgl.jar watchface.bin Name`，把生成的 C/H、`assets/*.c`、预览图和 `items.txt` 审查后编译进固件。它的默认画布是 `240x240`，输出要求 `LV_COLOR_DEPTH == 16`、`LV_COLOR_16_SWAP == 1`；仅修改 `wd`/`ht` 默认值不能证明组件坐标、资源像素和透明度已经按比例处理，因此当前工具不能直接视为 466 转换器。

## Chronos 页面与下载观察

2026-10-17 打开 [Chronos Dials](https://chronos.ke/dials) 时页面显示 1168 个表盘。卡片含名称、尺寸、作者、目标设备、文件大小和下载次数；观察到尺寸：`240x240`、`240x286`、`240x288`、`240x296`、`320x360`、`320x380`、`320x385`、`360x360`、`412x412`。分享详情使用 `https://chronos.ke/dials?share=<md5>`，预览图直接内嵌为 base64 PNG；猜测的 `/api/dials/preview` 路径返回 404。页面文字提示表盘在 Chronos v2.5.0 及以上应用可用。

下载端点的 `md5` 是 URL 路由参数，不是 ESPocket 可接受的发布签名或 SHA-256 完整性证明。未经授权拿到的文件仍应在构建侧计算摘要、检查输入长度和解析结果；在线分发时应使用 ESPocket 自己的签名资源包。

## `fbiego/esp32-lvgl-watchface` 核查

来源：[仓库 README](https://github.com/fbiego/esp32-lvgl-watchface/tree/7ba3a93b1d2882c4e990927f13c8b0a2bdafbf61)、[`bin2lvgl.kt`](https://github.com/fbiego/esp32-lvgl-watchface/blob/7ba3a93b1d2882c4e990927f13c8b0a2bdafbf61/src/faces/bin2lvgl.kt)、[`convert.bat`](https://github.com/fbiego/esp32-lvgl-watchface/blob/7ba3a93b1d2882c4e990927f13c8b0a2bdafbf61/src/faces/convert.bat)。README 推荐 240×240 表盘，并说明多个表盘数量受 ESP32 Flash 限制。

- 输入前 4 字节按 little-endian 解释为 component count；每个 component 按固定 20 字节记录读取，数量大于 100 直接退出。
- 资源会被转换为 RGB565 LVGL 图像和图层对象，生成 C/H、`assets`、预览图和文本清单。代码把未知 component 标成 `Unknown` 并跳过，因此生成成功不等于所有内容保留。
- 已识别类型包括时间、天气、状态、活动、健康、模拟指针、点击和动画等；生成代码实际提供时间/天气/状态/活动/健康更新函数，`onFaceEvent` 为空。点击、部分模拟指针和动画不能称为完整兼容。
- `getImage` 默认把黑色 RGB565 像素转成透明像素，黑色设计可能因此变化；生成 C 文件在编译期拒绝非 16-bit 色深或 `LV_COLOR_16_SWAP != 1`。
- 样本仓库中 `.bin` 大约 73–304 KB、component count 4–67（例如 `34_2_dial.bin` 为 120,632 bytes、15 components）；这是解析器样本规模，不是 ESPocket 可安装配额。

另见 [ChronosESP32](https://github.com/fbiego/chronos-esp32)：其源码处理 `bin watchface chunk info` 与 `bin watchface chunk data` BLE 包，说明原始工作流是 Chronos 手机应用通过 BLE 下发 `.bin`。ESPocket 当前没有这套接收协议，不能把已有 HTTP 下载或 App Store 下载自动解释为 BLE 表盘导入。

## ESPocket 适配判断

ESPocket 的 App Store 已有 HTTP GET、下载进度、取消、超时、缓存重命名、可用空间检查和 metadata SHA-256；下载结束后通过 `context.system_service().install_runtime_app_package(path, true)` 进入 Runtime `.bpk` 安装。Core 的 Runtime 信任 gate 负责签名、成员摘要、兼容性和事务激活。Chronos `.bin` 没有 BPK manifest、发布签名和 Runtime 入口，不能直接复用该安装调用。

当前 Watch Face 是固件编译期产品 Surface，也没有动态 LVGL 资源加载器。第一阶段建议：

1. 由受授权 Chronos 应用或用户导出 TIGER、Space、A Clean Outline 的 `.bin`，在主机/CI 保存来源和 SHA-256。
2. 用固定版本转换器生成 466×466 的 C/H/LVGL 资源，只保留时间、日期、电量和必要图层；单张失败跳过，全部失败时产出 Watch Face 错误页。
3. 构建脚本检查组件数量、未知组件、生成宽高、色深/字节序、资源总量和 Flash 预算；检查失败时阻止该表盘进入固件，但不阻止其他通过项。
4. 将生成表盘注册为 Watch Face 选择项，继续由现有 Shell/Watch Face 生命周期更新时间、日期和电量；选择器按成功生成序号排序并立即持久化当前 ID。

其他尺寸需要先实现可证明的缩放/裁剪和资源预算，不能仅修改 `wd`/`ht` 参数后宣称支持。若产品要求设备运行时导入，需要另行定义签名资源包格式、动态 LVGL 资源生命周期、BLE/USB 接收协议、断电恢复与原子切换；资源导入必须沿 Core/Storage Owner，不得由 App 私自写保护安装目录。

## 466×466 首版筛选规则

目标屏是 466×466 圆屏，当前 Chronos 目录提供的尺寸中没有原生 466×466。首版把“能否缩放到圆屏”作为第一道门：

1. **几何门槛**：优先 `412x412`（比例 1.131）和 `360x360`（比例 1.294），统一缩放后再做圆形安全区检查。矩形 `240x286`、`240x288`、`240x296`、`320x360`、`320x380`、`320x385` 首版排除，避免未经定义的裁剪把日期、文字或状态图标切掉；`240x240` 只保留为解析基准。
2. **资源软门槛**：目录卡片文件大小先取 `≤256 KB`，`257–384 KB` 进入人工复核，`>384 KB` 首版暂缓。卡片大小是压缩 `.bin` 大小，不是生成 C 资源大小；授权下载后必须再检查生成资源总量和固件 Flash 预算。
3. **组件门槛**：解析前 4 字节得到 component count；首版建议 `≤40`，`41–64` 需人工复核，`>64` 拒绝。未知 component、`Click (0xFB)`、`Animation (0xFD)` 和未实现的模拟指针类型先拒绝或单独标为降级候选；不能接受转换器静默跳过。
4. **像素门槛**：生成后确认 466×466、RGB565、`LV_COLOR_16_SWAP == 1`；对黑色背景和透明边缘做像素对比，因为上游 `getImage` 默认可把黑色当透明。检查时间/天气/状态字段更新和圆内安全区，保留转换日志与输入 SHA-256。

### 当前页面快照中的候选

本次保存的 HTML 是第 1 页（42 张卡片），不是 1168 张的完整清单；页面第 1 页没有看到 `412x412`。以下仅按尺寸和目录文件大小形成“授权下载后再解析”的候选，不代表组件数量或版权已确认：

| 优先级 | 表盘（作者） | 页面尺寸 / 文件 | 目标设备 | 选择理由与风险 |
|---|---|---:|---|---|
| A | `TIGER`（Nver） | 360×360 / 158 KB | X3 Pro | 方形、缩放 1.294、文件最小；组件和黑色透明风险未核验。 |
| A | `Workplace Elite`（sernason） | 360×360 / 174 KB | X16 Pro | 方形、资源预算余量较好；组件复杂度未核验。 |
| A | `ELECTRONIC`（RafSad） | 360×360 / 184 KB | X3 Pro | 方形、低文件大小；需检查是否含动画/点击。 |
| A | `AMBER`（sernason） | 360×360 / 186 KB | X16 Pro | 方形、低文件大小；字体和颜色转换需目测。 |
| B | `Adni8`（Nver） | 360×360 / 212 KB | X3 Pro | 仍在软门槛内；放大后资源预算和组件数需确认。 |
| B | `Indigo Dragon RUS`（sernason） | 360×360 / 214 KB | X16 Pro | 方形、下载量较高；俄文/字体资源许可和布局需核查。 |
| B | `Space`（Nver） | 360×360 / 228 KB | X3 Pro | 方形、资源中等；深色背景可能触发黑色透明化差异。 |
| 暂缓 | `METRO 2033`（Nver） | 360×360 / 671 KB | X3 Pro | 几何合适但文件很大，放大后 Flash 风险高；需组件解析和版权复核后再选。 |
| 排除 | `Lockscreen`（fbiego） | 240×296 / 94 KB | X8 Ultra | 文件小但非方形且比例不符；圆屏裁剪会改变布局。 |

候选的详情链接可由页面的 `share=<md5>` 组成；例如 `TIGER` 为 `0b2a257d5bc9e29403bb796d830acbd7`，`ELECTRONIC` 为 `0861367ad712847f3260298898bc3352`，`METRO 2033` 为 `00071b6ff8b81f4399bb4a861d761a27`。这些 md5 仅用于定位页面，不能代替授权或完整性证明。要得出最终名单，必须在授权下载后对每个候选运行解析器并记录组件清单、生成资源大小和 466 圆形截图。

## 风险与未验证项

- 页面列出的 1168 个数量、卡片元数据和尺寸是日期观察值，会变化；没有获得任何 Chronos 授权下载凭据。
- `md5` 参数不能替代发布者身份或 SHA-256；第三方转换器的 MIT 许可不自动覆盖 Chronos 资源、字体和图片的版权。
- 固定 240×240 解析器可能静默跳过未知 component，黑色透明化也可能改变设计；必须将转换警告纳入构建产物审查。
- 生成 C 资源占用固件 Flash，运行时 LVGL 绘制还需确认目标色深、字节序、RAM 和帧率；本次没有 IDF 构建或真机测量。
- Chronos BLE 分包协议、应用授权和 ESPocket 运行时资源加载均未实现；不能宣称手机到 ESPocket 的端到端导入可用。

## 2026-10-17 用户确认的首波计划

首波只做 TIGER、Space 和 A Clean Outline，采用构建时导入。每张表盘只保留时间、日期、电量和必要图层；步数、运动、健康、天气、点击区域、动画和未知组件不进入首波，遇到不支持内容时该表盘转换失败并报告。三张表盘独立处理，单张失败时保留其余成功项；只有三张全部失败才显示属于 Watch Face 的诊断错误页，错误页上的 PWR 仍可息屏/唤醒。

所有通过的表盘统一等比缩放、居中填满 466×466 画布，再做圆形裁剪，并必须通过 466×466 预览验收。选择器从 Watch Face 长按约 600ms 进入，移动取消；左右滑动立即预览、生效并持久化表盘 ID，重启后恢复。点击表盘卡片和短按 PWR 都确认并退出，不提供取消和 Edge Back。

选择器顺序定义为本次转换器按输入清单处理时的“成功生成序号”。成功项按该序号进入构建 manifest 和固件；不使用生成文件 mtime，以免重复构建改变顺序。A Clean Outline 尚未取得授权 `.bin` 时，先保留已通过的其他表盘，不能把缺失输入写成转换兼容性结论。
