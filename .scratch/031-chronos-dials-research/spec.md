# Chronos 表盘兼容性调研与接入方案

Sequence: 031

Status: resolved
Blocked by: 无；完整构建与设备验收由 04 执行。

## Problem Statement

Chronos Dials 页面公开了表盘目录和分享链接，但表盘文件下载接口要求授权 key。ESPocket 目前没有 Chronos 应用的授权上下文、BLE watchface 接收协议或运行时 LVGL 表盘资源加载器；现有 App Store 只安装经过 Core 信任门的 `.bpk`。如果把公开目录、`md5` 参数或第三方转换器误当作可直接安装的资源，会产生下载失败、完整性不足、尺寸错配和信任边界绕过。

## Solution

记录 Chronos Dials 与 `fbiego/esp32-lvgl-watchface` 的可核实边界，并给出分阶段接入方案：首波只接受 TIGER、Space、Blue Arctic 三个已获授权的主机/CI 导出的 `.bin`，在主机运行固定版本转换器生成 466×466 的 C/H/LVGL 资源，作为固件编译期 Watch Face 变体；不把 Chronos API 当作匿名设备下载源，也不把 `.bin` 当作 Runtime `.bpk`。需要设备运行时导入时，另立签名资源包、动态 LVGL 资源加载和 BLE/USB 导入设计。

追加适配将 A Clean Outline 与 BatSlap 纳入同一 catalog，Blue Arctic 保留既有稳定 ID。BatSlap 采用明确的矩形内接圆规则，A Clean Outline 保留边缘安全区；此次按用户要求只转换资源和运行 host 检查，完整固件候选后置。

精灵陪伴扩展作为同一选择器中的 `Pokemon Companions` 表盘，由 Circular Shell 拥有互动和角色轮换；复用真实时间、电量、Storage 与 Audio Owner，不依赖 Chronos 动画或运行时下载。八只角色、英文文案和实施范围由 [11](issues/11-pokemon-companion-implementation.md)持有。

## User Stories

1. 作为固件维护者，我能判断某个 Chronos `.bin` 是否在受支持尺寸、组件和 LVGL 配置范围内，并在构建期失败而不是静默生成不可用表盘。
2. 作为用户，我能使用已授权并经过来源/完整性检查的表盘构建版本，而不会因匿名下载、错误尺寸或未验证资源破坏现有 Watch Face。

## Implementation Decisions

- Chronos 页面元数据不等于文件授权；下载接口返回 `403 No authorization key` 时停止，不绕过授权或抓取应用凭据。
- 目标板为 466×466 圆屏，第一阶段优先筛选方形 `412x412` 和 `360x360`，再由构建期转换器统一缩放到 466；`fbiego` 转换器当前默认 240×240，因此必须先扩展并验证坐标、资源和透明度处理，不能只改画布常量。
- `240x286`、`240x288`、`240x296`、`320x360`、`320x380`、`320x385` 等非方形尺寸首版排除，除非另有明确裁剪/安全区规则；`240x240` 仅作为功能基准，不作为 466 体验候选。
- 主机转换器固定来源版本并保留 MIT 许可声明；构建检查组件数量、输出尺寸、未知组件和颜色字节序，生成结果进入固件资源审查。
- 生成资源优先使用 LVGL 9 原生无损索引调色板并去重；不适合索引时使用 `RGB565A8`，颜色平面为 native little-endian RGB565，随后独立 A8 平面；不沿用 LVGL 8 的 `LV_COLOR_16_SWAP` 假设；不得将黑色透明化、动画/点击组件跳过等转换器行为描述为完整 Chronos 兼容。
- 现有 Runtime 安装信任链只用于 `.bpk`。在线分发表盘时应复用受保护验证原则，设计 ESPocket 自己的签名资源包和原子激活；不创建私有 Installer 绕过 Core。

## Testing Decisions

- 首波代码、主机检查和早期隔离构建见 [实施记录](records/2026-10-17-watchface-implementation.md)，新增两张的转换与当前 host 检查见 [追加记录](records/2026-10-17-additional-watchfaces.md)；实际资源预览、完整固件构建及设备显示分别验收。
- 修改 Markdown 后运行 `python3 scripts/docs/check.py --markdown`。
- 主机 fixture 测试编译实际 Shell/选择状态/手势代码及真实 LVGL 9 图像头，验证转换边界、像素、审查门槛和排序；实际资源与硬件显示仍需独立验收。

## Out of Scope

- 逆向 Chronos 应用授权、批量抓取或绕过 API 认证。
- 在 01 调研票内实现 Chronos BLE 下发协议、手机 App、动态 LVGL 加载器、缩放算法或固件 Watch Face 选择 UI；后续实现由 02–04 tickets 持有。
- 把 `md5` URL 参数当作 ESPocket 的可信发布签名，或把第三方样本当作目标设备已验收资源。

## Tickets

- [01 — Chronos 表盘边界与接入方案](issues/01-chronos-dial-boundary.md)
- [02 — 首波表盘输入与 466 转换流水线](issues/02-watchface-conversion-pipeline.md)
- [03 — Watch Face 渲染与表盘选择器](issues/03-watchface-selector.md)
- [04 — 构建候选与真机验收](issues/04-watchface-acceptance.md)
- [05 — 妙蛙种子宠物表盘素材调研](issues/05-bulbasaur-assets.md)
- [06 — ChronoBall 参考布局与宠物表盘改版](issues/06-chronoball-pet-design.md)
- [07 — 新增 A Clean Outline 与 BatSlap 适配](issues/07-additional-watchfaces.md)
- [08 — 妙蛙种子完整交互设计](issues/08-bulbasaur-interaction-design.md)
- [09 — 扩展精灵资源与自动轮换设计](issues/09-pokemon-companion-selection.md)
- [10 — 表盘精简、圆屏重排与提示统一](issues/10-watchface-refinement.md)
- [11 — 实施精灵陪伴 Watch Face](issues/11-pokemon-companion-implementation.md)
- [12 — 精灵与静态表盘统一候选验收](issues/12-unified-companion-acceptance.md)
- [13 — 修复精灵互动音效的服务生命周期](issues/13-companion-audio-service-lifetime.md)
- [14 — 核对精灵对应的动画角色配音](issues/14-pokemon-character-voices.md)
- [15 — 集成已试听的日语精灵语音](issues/15-japanese-companion-audio.md)
- [16 — 替换剩余电子叫声](issues/16-replace-electronic-cries.md)

2026-10-18 用户已授权底部反馈、四张静态表盘的完整构建与静音设备回归，由 [04](issues/04-watchface-acceptance.md) 持有。普通候选 `a37684dbd` 已部署：TIGER、Blue Arctic、A Clean Outline、BatSlap，未包含精灵实施 11、并行环形 Launcher 或新 Settings。当前身份、静音回归与未验证边界见[验收记录](records/2026-10-18-feedback-and-watchface-acceptance.md)。

## 首波实施计划

实施仍采用构建时导入。首波输入为 TIGER、Space、Blue Arctic 三个 `.bin`；当前范围由 07 和 10 更新为四项清单。每次转换按清单处理顺序分配成功序号，选择器按这个序号排列，不读取会随构建改变的生成文件 mtime。单张转换失败时记录原因并跳过该项；只要仍有一张成功，就生成包含成功项的固件；三张全部失败时生成 Watch Face 诊断错误页。

1. **输入与转换**：取得三个经过授权的 `.bin`，记录来源、SHA-256 和尺寸；固定上游转换器版本，扩展为 466×466 等比填满、居中和圆形裁剪，过滤到时间、日期、电量和表盘必要图层，删除已知点击区域，仅按输入明确选定星期语言；对未知组件、动画和其余不支持资源显式失败。
2. **资源与渲染**：为每个成功表盘生成 LVGL 9.5 的静态 descriptor、466×466 预览和构建 manifest，接入现有 Circular Shell 的 Watch Face 生命周期；descriptor 只负责必要图层和基础信息更新。
3. **选择器交互**：Watch Face 长按约 600ms 进入；期间明显移动取消。左右滑动切换并立即应用、持久化 ID，点击卡片或短按 PWR 确认并退出；不提供取消和 Edge Back。重启后恢复最后一次选择，只展示构建成功项。
4. **验收与收口**：逐张检查圆形裁剪、时间/日期/电量可读性、透明边缘、RGB565/字节序、Flash/RAM 预算；完成 host 检查、固件构建和设备交互验收。错误页保留 PWR 息屏/唤醒，选择器在无可用表盘时不可进入。

## 实施状态

- [16 剩余电子叫声替换](issues/16-replace-electronic-cries.md)已完成源码与资源条件：妙蛙种子、杰尼龟、可达鸭及耿鬼均换为角色配音，删除原电子声输入。耿鬼为用户试听接受、语种未核实的候选；其他三只记录日语来源证据。八只十条 PCM 共 367,866 B（约 359.2 KiB），全仓 host 检查通过，图像／时序／布局不变。本轮未完整构建新固件、刷机或做设备听感验收；来源、大小、首轮检查失败与最终结果由[替换记录](records/2026-10-18-replace-electronic-cries.md)持有，原轨筛选见[补查记录](records/2026-10-18-remaining-character-voice-sources.md)。

- [15 日语语音集成](issues/15-japanese-companion-audio.md)已完成：集成伊布、小火龙候选、卡比兽及皮卡丘的六条已试听角色录音，卡比兽／皮卡丘各有独立摸摸与投喂录音。八只共十条 16 kHz mono PCM 为 360,022 B，比原版少约 45 KiB；其余四只保留现有声音，耿鬼未找到可靠独立日语音频。候选 `5cacb26b1` 完整构建并归档，App 分区剩余 171,264 B，尚未刷机或做新声音真机验收。输入、全仓回归的临时失败与补跑、大小和构建身份见[集成记录](records/2026-10-18-japanese-companion-audio.md)，来源与语言边界见[补查记录](records/2026-10-18-pikachu-gengar-japanese-voices.md)。

- [14 动画角色配音调研](issues/14-pokemon-character-voices.md)已完成首轮资源核对：现有八只声音文件绑定一致，覆盖八只的 Anime 候选已提供对照试听；用户确认该套为英语并要求日语。追加找到明确标注日语的已整理游戏语音包，目前核实到三只的声音库，完整八只的动画日语独立音频包仍未确认。六条英语候选超过当前一秒上限，未替换 firmware；来源与限制见[叫声核查记录](records/2026-10-18-pokemon-cry-sources.md)和[日语整理包核查](records/2026-10-18-pokemon-japanese-packs.md)。

- [13 音效生命周期](issues/13-companion-audio-service-lifetime.md)已完成：用户反馈非静音仍无叫声，已复现控制服务停止后首个及重复互动被跳过。修复两个 effect 的服务 binding，完整构建并 App-only 部署 `31b4268b1`；真实 PCM 启动、静音对照及恢复非静音通过，用户确认「听到了，声音正常」。范围、原始失败和证据见[排查记录](records/2026-10-18-companion-audio.md)。

- [12 统一候选验收](issues/12-unified-companion-acceptance.md)已接管精灵源码，与四张静态表盘及底部反馈组成普通候选 `80bafd5cd`，完成隔离构建、只刷 App 与静音设备验收。五项选择器、八角色息屏轮换、像素比对、八个 Native App、Native／Runtime 生命周期、系统页面、在线 Store、100 次亮度拖动、Wi-Fi 和 USB 硬件复位恢复均有各自证据；具体失败、工具修正、预算及未验证边界见[统一验收记录](records/2026-10-18-unified-companion-acceptance.md)。保留四行 Launcher／registry Settings，不混入并行改版；04 的物理触摸、面板效果、跨日／电量与故障 catalog 条件仍开放。

- [11 精灵陪伴实施](issues/11-pokemon-companion-implementation.md)已完成源码和 host 条件：接入八角色、摸摸／投喂、短叫声、独立陪伴日、实际息屏及 30 分钟轮换，界面文案改为英文。源码、资源预算、全仓 host／Markdown 结果和未构建／未设备验证边界见[实施记录](records/2026-10-18-pokemon-companion-implementation.md)；不将既有静态表盘候选视为精灵固件。

- 表盘精简与通用提示 [10](issues/10-watchface-refinement.md) 的源码与离线验证已完成：移除 Space，保留 TIGER、Blue Arctic、A Clean Outline、BatSlap 四张。312px 缩小选择预览、200ms 淡入及批量数据绑定见[实施记录](records/2026-10-17-watchface-refinement.md)；按用户追加反馈，Loading 保持底部，通用反馈改为无描边胶囊与有主次按钮的轻量面板。底部状态提示与 Loading 已统一；四张普通候选 `a37684dbd` 已完整构建、部署并取得实际 Owner 交互与渲染证据，初始化 catalog 栈帧缺口已修正。具体通过项和剩余验收由 [04](issues/04-watchface-acceptance.md) 与[本轮记录](records/2026-10-18-feedback-and-watchface-acceptance.md)持有，不以旧三张结果代替。

- 用户追加隐藏名称、多精灵与扩展素材调研，由 [09](issues/09-pokemon-companion-selection.md) 完成。已核实八种同套黑／白动画与对应叫声，见[资源记录](records/2026-10-17-pokemon-companion-assets.md)。最终要求为「实际息屏准备下一只，持续亮屏每 30 分钟轮换」：唤醒只入场，亮屏到点出场＋入场，均静音；普通手势与长按保留原系统语义。浏览器交互、几何与虚拟计时检查通过，设计与证据见[评审记录](records/2026-10-17-pokemon-companion-selection.md)；后续 firmware 实施转入 11。
- 妙蛙种子的完整交互设计与可点击演示由 [08](issues/08-bulbasaur-interaction-design.md) 完成；用户认可方案并要求避让中央标志，已补充 PWF-029 和至少 12px 的视觉间距。产品目标见 [宠物 Watch Face](../../docs/design/product/09-pet-watch-face.md)，输入／状态／布局验证及未实现边界见 [设计记录](records/2026-10-17-bulbasaur-interaction-design.md)。本轮只交付设计，不实施宠物 firmware 或设备音频。
- 妙蛙种子宠物 Watch Face 的画风已由用户选为 D「黑／白」；使用原始 37×38 待机循环，466×466 独立预览见 [ChronoBall 设计记录](records/2026-10-17-chronoball-pet-design.md)。画风与完整交互已获用户认可，尚未接入宠物 firmware；PMD 不再作为当前角色动作来源。
- 用户追加 A Clean Outline 与 BatSlap；再次提供的 Blue Arctic 与既有输入一致。[07 新增适配](issues/07-additional-watchfaces.md) 已完成，两张通过预览审查并进入五项 catalog，host 检查通过；本次按用户要求未运行完整固件构建。BatSlap 的矩形画布采用显式等比内接圆规则；输入与网上完整漫画参考见 [追加记录](records/2026-10-17-additional-watchfaces.md)。
- 用户已提供 TIGER、Space、Blue Arctic 三个 360×360 原始文件，取代先前缺失的 A Clean Outline；实际输入和摘要见 [输入核对记录](records/2026-10-17-watchface-inputs.md)。输入顺序为 TIGER → Space → Blue Arctic，仍使用连续成功序号。
- 转换器、静态 catalog、GUI 资源挂载、Storage 持久化及选择模式已编码；System 只增加 PWR 确认选择的调用，不修改上游 Core。
- 原始像素展开超过剩余 Flash；adapter 增加无损 LVGL 原生调色板编码和重复资源共享。保持圆形 alpha 与可见 RGB565 颜色；不改变原图分辨率，不新增平台 decoder。
- 用户确认快捷入口暂不实现。已删除 Space 原点击热区；星期显式选择原字形第 1 组（从零编号）：TIGER 英文，Space/Blue Arctic 俄文。Blue Arctic 纯白占位图层通过输入清单单独注明删除。三张 466×466 预览均已检查并写入摘要门槛；不宣称完整 Chronos 兼容。
- 之前 identity `7e91d69a9` 是零 catalog 的代码验证候选，不包含本次输入。新资源必须重新生成预览、完整构建并通过分区与设备验收后交付；不得将旧候选冒充本批资源候选。
- 三项真实输入的候选 `c98a86687` 已完成完整构建、只刷 App、三张实际渲染与选择/重启恢复的合成输入验收；实现票 02/03 完成，04 保留物理触摸、最终面板色彩、跨日/电量变化及故障 catalog 镜像条件。详见 [设备记录](records/2026-10-17-watchface-device-acceptance.md)。同一镜像的 Wi-Fi 启动 RAM 缺口与三轮网络复验由 [032](../032-resource-contract/spec.md)记录。

## Further Notes

- [2026-10-18 剩余角色原声来源补查](records/2026-10-18-remaining-character-voice-sources.md)：妙蛙种子、可达鸭与耿鬼的来源及筛选边界；素材取得与 firmware 接入分别记录。
- [2026-10-18 日语精灵语音整理包](records/2026-10-18-pokemon-japanese-packs.md)：核对现成日语模组包、实际声音库覆盖，以及未声明日语的 Anime 整包；未交付八只完整独立音频。
- [2026-10-18 日语精灵原声来源](records/2026-10-18-pokemon-japanese-voices.md)：用户确认上一套为英语后要求原版日语；区分官方日语原声视频、民间整理与独立音频的准备状态。
- [2026-10-18 宝可梦素材权利核查](records/2026-10-18-pokemon-ip-review.md)：按用户追加要求核对官方政策、固定来源和公开／商业发行风险；技术验收不建立素材再发行授权。项目入口与第三方边界见[来源与许可说明](../../THIRD_PARTY_NOTICES.md)。
- [ChronoBall 解析与妙蛙种子改版预览](records/2026-10-17-chronoball-pet-design.md)
- [妙蛙种子动作、外观与叫声资源](records/2026-10-17-bulbasaur-assets.md)
- [调研记录与接入建议](records/2026-10-17-chronos-dial-research.md)
- [ADR-0004：Core owns the Runtime package trust gate](../../docs/adr/0004-core-owns-the-runtime-package-trust-gate.md)
- [ADR-0019：复用受保护安装版本的验证结果](../../docs/adr/0019-reuse-protected-package-verification.md)
- [Runtime 包信任契约](../../docs/design/product/05-runtime-package-trust.md)

### 2026-11-02 用户作废决定

记录：[用户作废记录](../031-chronos-dials-research/records/2026-11-02-user-scope-retirement.md)

用户明确决定：Chronos Dials / watchface acceptance 需求作废；已完成的资源、设计和实现证据保留，不再进行剩余设备验收。 该状态是范围终止记录，不表示未完成条件已通过。
