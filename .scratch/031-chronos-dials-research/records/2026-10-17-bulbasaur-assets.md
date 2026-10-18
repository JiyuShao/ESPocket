# 2026-10-17 妙蛙种子交互宠物素材调研

本记录是素材候选调研，不表示资源已集成或通过设备验收。范围为妙蛙种子（Bulbasaur，图鉴编号 0001）的动作、表情、静态图、游戏叫声和配音线索，以及可用于宠物 Watch Face 的素材适配判断；本次不修改 firmware。

## 结论

**交互动作优先选择 PMD Sprite Repository 的妙蛙种子动作集。**它具备待机、走路、睡觉、醒来、吃东西、点头和姿态动作，能覆盖简单陪伴宠物的主要状态；表情头像也在同一仓库中。Pokémon Showdown 的动态精灵适合作为外观备选，但本次核实的文件是单个循环 GIF，不具备上述独立动作集。[动作目录](https://github.com/PMDCollab/SpriteCollab/tree/master/sprite/0001)、[头像目录](https://github.com/PMDCollab/SpriteCollab/tree/master/portrait/0001)、[Showdown GIF](https://play.pokemonshowdown.com/sprites/ani/bulbasaur.gif)

后续用户已从六种画风中选择 D「黑／白」。上段 PMD 推荐是选择前的调研结论；当前视觉方案以本记录末尾的「用户确认」为准，不能继续默认使用 PMD 动作。

素材是小尺寸像素画，适合在 466×466 Watch Face 中以局部角色呈现。建议先按整数倍最近邻放大保留像素风格，时间、日期和电量独立绘制；这属于适配建议，不是素材原生提供的高清版本。

已额外生成仅供素材评估的六动作预览 GIF 与首帧 PNG，文件名为 `bulbasaur-actions-preview.gif`、`bulbasaur-actions-preview.png`，位于本地目录 `/Users/jiyu/.codex/visualizations/2026/10/17/01a148f4-8de9-7181-8141-22015b92ae9b/`。预览使用每张 sheet 的第一方向行、最近邻 4 倍放大、统一每帧 150 ms，并排列 `Idle`、`Walk`、`Wake`、`Eat`、`Sleep`、`Pose`。该演示时序不是游戏原始 timing，也不是完整 Watch Face UI 或设备运行证据。

## 来源与核实方法

- PMD 维护者网站：[PMD Sprite Repository](https://sprites.pmdcollab.org/)。本次使用其公开上游仓库 [PMDCollab/SpriteCollab](https://github.com/PMDCollab/SpriteCollab)，核实快照为 [`0b346b2be91935c16a95bd90939447289c3c83da`](https://github.com/PMDCollab/SpriteCollab/commit/0b346b2be91935c16a95bd90939447289c3c83da)。
- 核实 `.png` 的 PNG IHDR 尺寸，并结合 [`sprite/0001/AnimData.xml`](https://github.com/PMDCollab/SpriteCollab/blob/0b346b2be91935c16a95bd90939447289c3c83da/sprite/0001/AnimData.xml) 的 `FrameWidth`、`FrameHeight`、`Durations`、`CopyOf` 读取帧规格。表中“方向行”指 sheet 高度除以单帧高度的结果；不把原始 `Duration` 数值擅自换算为毫秒。
- Showdown 使用维护者自身域名的素材与 [credits](https://pokemonshowdown.com/credits)，并交叉核对其[客户端 README](https://github.com/smogon/pokemon-showdown-client/blob/master/README.md)。
- 临时媒体和元数据仅保存在 `/private/tmp/espocket-bulbasaur-research/`，不作为仓库资源或 firmware 输入。

## PMD 妙蛙种子动作资源

默认形态位于 `sprite/0001/`，不是 `sprites/0001/`。此目录的 XML 含 **36 个动作名、34 张实际动作 sheet**；`Strike` 通过 `CopyOf` 复用 `Attack`，`Dance` 复用 `Shake`。动作对应独立 `*-Anim.png`，另有 `*-Offsets.png`、`*-Shadow.png` 和 XML 时序元数据。[AnimData.xml](https://github.com/PMDCollab/SpriteCollab/blob/0b346b2be91935c16a95bd90939447289c3c83da/sprite/0001/AnimData.xml)、[目录 API](https://api.github.com/repos/PMDCollab/SpriteCollab/contents/sprite/0001?ref=0b346b2be91935c16a95bd90939447289c3c83da)

建议首版候选如下。帧数指每方向行的帧数；PNG 大小是原始压缩文件大小，不是运行时内存或最终固件占用。

| 用途建议 | 原动作 | 单帧规格 | 帧数 × 方向行 | 整张 sheet | PNG 字节 | 原文件 |
| --- | --- | --- | --- | --- | --- | --- |
| 待机、眨眼 | Idle | 32×40 | 3×8 | 96×320 | 7,322 | [Idle-Anim.png](https://raw.githubusercontent.com/PMDCollab/SpriteCollab/0b346b2be91935c16a95bd90939447289c3c83da/sprite/0001/Idle-Anim.png) |
| 散步 | Walk | 40×40 | 6×8 | 240×320 | 12,213 | [Walk-Anim.png](https://raw.githubusercontent.com/PMDCollab/SpriteCollab/0b346b2be91935c16a95bd90939447289c3c83da/sprite/0001/Walk-Anim.png) |
| 唤醒 | Wake | 32×24 | 6×8 | 192×192 | 4,734 | [Wake-Anim.png](https://raw.githubusercontent.com/PMDCollab/SpriteCollab/0b346b2be91935c16a95bd90939447289c3c83da/sprite/0001/Wake-Anim.png) |
| 喂食回应 | Eat | 24×32 | 4×1 | 96×32 | 1,114 | [Eat-Anim.png](https://raw.githubusercontent.com/PMDCollab/SpriteCollab/0b346b2be91935c16a95bd90939447289c3c83da/sprite/0001/Eat-Anim.png) |
| 夜间睡眠 | Sleep | 24×24 | 2×1 | 48×24 | 713 | [Sleep-Anim.png](https://raw.githubusercontent.com/PMDCollab/SpriteCollab/0b346b2be91935c16a95bd90939447289c3c83da/sprite/0001/Sleep-Anim.png) |
| 互动回应候选 | Pose | 24×32 | 5×8 | 120×256 | 3,554 | [Pose-Anim.png](https://raw.githubusercontent.com/PMDCollab/SpriteCollab/0b346b2be91935c16a95bd90939447289c3c83da/sprite/0001/Pose-Anim.png) |
| 点头回应 | Nod | 32×32 | 3×8 | 96×256 | 3,341 | [Nod-Anim.png](https://raw.githubusercontent.com/PMDCollab/SpriteCollab/0b346b2be91935c16a95bd90939447289c3c83da/sprite/0001/Nod-Anim.png) |
| 跳跃回应 | Hop | 32×80 | 10×8 | 320×640 | 18,361 | [Hop-Anim.png](https://raw.githubusercontent.com/PMDCollab/SpriteCollab/0b346b2be91935c16a95bd90939447289c3c83da/sprite/0001/Hop-Anim.png) |
| 多方向睡眠候选 | EventSleep | 24×24 | 2×8 | 48×192 | 1,527 | [EventSleep-Anim.png](https://raw.githubusercontent.com/PMDCollab/SpriteCollab/0b346b2be91935c16a95bd90939447289c3c83da/sprite/0001/EventSleep-Anim.png) |

其余动作名为 `Attack`、`Strike`、`Shoot`、`Dance`、`Shake`、`Hurt`、`Swing`、`Double`、`Charge`、`Rotate`、`Tumble`、`Pull`、`Pain`、`Float`、`DeepBreath`、`Sit`、`LookUp`、`Sink`、`Trip`、`Laying`、`LeapForth`、`Head`、`Cringe`、`LostBalance`、`TumbleBack`、`Faint`、`HitGround`。[动作定义](https://github.com/PMDCollab/SpriteCollab/blob/0b346b2be91935c16a95bd90939447289c3c83da/sprite/0001/AnimData.xml)

该默认形态目录的所有普通文件大小合计 **252,051 字节**，包括动作、offset、shadow、XML 和 credit，不包括子目录内容。实现时可只截取需要的方向和动作；实际资源格式、放大倍数、是否保留 offset/shadow 需要在设计与资源转换时决定，不能用原始 PNG 大小推断最终 Flash 或 RAM。[目录元数据](https://api.github.com/repos/PMDCollab/SpriteCollab/contents/sprite/0001?ref=0b346b2be91935c16a95bd90939447289c3c83da)

## PMD 表情头像

头像与动作在同一仓库，路径为 `portrait/0001/`。本次核实默认形态有 **17 张表情 PNG**：`Normal`、`Happy`、`Pain`、`Angry`、`Worried`、`Sad`、`Crying`、`Shouting`、`Teary-Eyed`、`Determined`、`Joyous`、`Inspired`、`Surprised`、`Dizzy`、`Special1`、`Sigh`、`Stunned`。仓库规定头像为 40×40；抽查 `Normal`、`Happy`、`Sad`、`Surprised` 文件均为 40×40。[目录](https://github.com/PMDCollab/SpriteCollab/tree/0b346b2be91935c16a95bd90939447289c3c83da/portrait/0001)、[README 头像规范](https://github.com/PMDCollab/SpriteCollab/blob/0b346b2be91935c16a95bd90939447289c3c83da/README.md)

可直接查看：[普通](https://raw.githubusercontent.com/PMDCollab/SpriteCollab/0b346b2be91935c16a95bd90939447289c3c83da/portrait/0001/Normal.png)、[开心](https://raw.githubusercontent.com/PMDCollab/SpriteCollab/0b346b2be91935c16a95bd90939447289c3c83da/portrait/0001/Happy.png)、[难过](https://raw.githubusercontent.com/PMDCollab/SpriteCollab/0b346b2be91935c16a95bd90939447289c3c83da/portrait/0001/Sad.png)、[惊讶](https://raw.githubusercontent.com/PMDCollab/SpriteCollab/0b346b2be91935c16a95bd90939447289c3c83da/portrait/0001/Surprised.png)。它们是静态头像，可用于对话气泡、状态提示或动作外的表情反馈；不是全身动画帧。

## 作者署名与使用条款

- 妙蛙种子默认动作的 [`sprite/0001/credits.txt`](https://github.com/PMDCollab/SpriteCollab/blob/0b346b2be91935c16a95bd90939447289c3c83da/sprite/0001/credits.txt) 记录作者为 **CHUNSOFT**。默认头像的 [`portrait/0001/credits.txt`](https://github.com/PMDCollab/SpriteCollab/blob/0b346b2be91935c16a95bd90939447289c3c83da/portrait/0001/credits.txt) 同样记录 **CHUNSOFT**；[`credit_names.txt`](https://github.com/PMDCollab/SpriteCollab/blob/0b346b2be91935c16a95bd90939447289c3c83da/credit_names.txt) 对应到 Spike Chunsoft 网站。
- 仓库 [`README`](https://github.com/PMDCollab/SpriteCollab/blob/0b346b2be91935c16a95bd90939447289c3c83da/README.md) 对投稿者提交作品采用 **CC BY-NC 4.0**，允许非商业复制、分发与改编并要求适当署名；[`LICENSE.md`](https://github.com/PMDCollab/SpriteCollab/blob/0b346b2be91935c16a95bd90939447289c3c83da/LICENSE.md) 也采用该许可。
- 同一 README 明确区分已有 Chunsoft 官方 sprite/portrait，并限制在仓库内覆盖这些资源。由于本候选署名 CHUNSOFT，本次未找到权利人针对这些默认素材的另行授权声明，**不能把仓库的投稿许可解释为已取得宝可梦官方素材的发行或商用授权**。该条是来源与许可核实结果，不阻止本次素材调研。

## Pokémon Showdown 动态精灵备选

已核实可直接访问的文件为 [`ani/bulbasaur.gif`](https://play.pokemonshowdown.com/sprites/ani/bulbasaur.gif)，GIF 逻辑画布 **45×49**，文件 **28,505 字节**，Pillow 读取到 41 帧、每帧 30 ms、循环时长 1.23 秒且无限循环。它适合快速观察动态外观或作为单一待机循环候选；本次没有找到与其配套的喂食、睡觉、抚摸回应独立动作包。

Showdown 的 [credits](https://pokemonshowdown.com/credits) 将 Gen 6、7、8 sprite ripping 归功于 PKParaíso；本次未对该文件的具体游戏版本或作者作进一步推定。其[客户端 README](https://github.com/smogon/pokemon-showdown-client/blob/master/README.md) 说明仓库不包含 `/audio/`、`/sprites/`，并将客户端代码置于 AGPLv3，因此客户端代码许可不能直接作为站外 sprite 素材的授权依据。

## PokeAPI 高清外观与动态备选

实际读取 [Pokemon 1 API](https://pokeapi.co/api/v2/pokemon/1/) 的 `sprites`、`cries` 字段，再下载对应文件检查图片头、帧数和时序。图片仓库快照为 [`289e842364648ec0495ae4ba12f48d5cbfbf670b`](https://github.com/PokeAPI/sprites/commit/289e842364648ec0495ae4ba12f48d5cbfbf670b)，目录定义见其 [README](https://github.com/PokeAPI/sprites/blob/289e842364648ec0495ae4ba12f48d5cbfbf670b/README.md)。下表均为本次读取的普通形态正面图，不混入异色或背面版本。

| 候选 | 实测规格 | 原文件字节 | 适用建议与限制 |
| --- | --- | ---: | --- |
| [HOME 静态图](https://raw.githubusercontent.com/PokeAPI/sprites/289e842364648ec0495ae4ba12f48d5cbfbf670b/sprites/pokemon/other/home/1.png) | 512×512，透明 RGBA PNG | 143,991 | 适合圆屏内较大的静态角色；没有配套互动动作。 |
| [官方立绘](https://raw.githubusercontent.com/PokeAPI/sprites/289e842364648ec0495ae4ba12f48d5cbfbf670b/sprites/pokemon/other/official-artwork/1.png) | 475×475，透明 RGBA PNG | 203,385 | 分辨率接近目标屏，适合静态封面；不能据此推断存在同风格动作帧。 |
| [剑／盾动态外观](https://raw.githubusercontent.com/PokeAPI/sprites/289e842364648ec0495ae4ba12f48d5cbfbf670b/sprites/pokemon/versions/generation-viii/sword-shield/1.webp) | 512×512，42 帧透明动画 WebP；33/34 ms 每帧，共 1,400 ms，无限循环 | 663,958 | 高清动态备选，只有已核实的单个待机循环；不等于现有 firmware 能直接解码，也不等于拥有吃饭、睡觉动作。 |
| [黑／白像素动画](https://raw.githubusercontent.com/PokeAPI/sprites/289e842364648ec0495ae4ba12f48d5cbfbf670b/sprites/pokemon/versions/generation-v/black-white/animated/1.gif) | 37×38，51 帧；100/200 ms 每帧，共 5,200 ms | 19,484 | 适合复古待机外观；动作覆盖仍少于 PMD。 |

WebP 时序通过 Pillow `seek()` 后 `load()` 读取每帧 `duration`，不把延迟加载前缺失的 duration 误记为 0。512×512 是原动画画布，并非每帧角色有效像素范围；后续可考虑裁切透明区域、抽帧和离线转换，不能把 663,958 字节压缩文件大小当成解码内存。已生成本地首帧 `bulbasaur-3d-preview.png` 供外观预览，未生成整套固件资源。

PokeAPI 图片 [LICENCE.txt](https://github.com/PokeAPI/sprites/blob/289e842364648ec0495ae4ba12f48d5cbfbf670b/LICENCE.txt) 开头明确写着 `All image contents within are Copyright The Pokémon Company.`，后附仓库 CC0 声明；不能把仓库声明直接解释成宝可梦图像权利人已授予商用授权。[README](https://github.com/PokeAPI/sprites/blob/289e842364648ec0495ae4ba12f48d5cbfbf670b/README.md) 另说明 Let's Go 及之后的游戏精灵由 FallenDeity 从原游戏素材渲染。

## 游戏叫声与角色配音

已核实的声音是**妙蛙种子的游戏叫声**，不是动画中说“妙蛙种子／ダネダネ／Bulbasaur”的台词，也不是可生成任意句子的语音模型。PokeAPI API 为编号 1 返回 `latest` 与 `legacy` 两条 OGG 链接；[Cries README](https://github.com/PokeAPI/cries/blob/b3a9044bb839b5e3152aaa536c7b463a0fcf0140/README.md) 说明该仓库收录各代宝可梦叫声，来源包括 Showdown、Veekun 和 The Sounds Resource。声音仓库快照为 [`b3a9044bb839b5e3152aaa536c7b463a0fcf0140`](https://github.com/PokeAPI/cries/commit/b3a9044bb839b5e3152aaa536c7b463a0fcf0140)。

| 叫声候选 | 原始格式／规格 | 长度 | 文件字节 | 直接来源 |
| --- | --- | --- | ---: | --- |
| 现代叫声 | Ogg Vorbis，单声道，32,728 Hz | 约 0.94 秒 | 13,733 | [latest/1.ogg](https://raw.githubusercontent.com/PokeAPI/cries/b3a9044bb839b5e3152aaa536c7b463a0fcf0140/cries/pokemon/latest/1.ogg) |
| 早期叫声 | Ogg Vorbis，单声道，10,512 Hz | 约 0.78 秒 | 5,813 | [legacy/1.ogg](https://raw.githubusercontent.com/PokeAPI/cries/b3a9044bb839b5e3152aaa536c7b463a0fcf0140/cries/pokemon/legacy/1.ogg) |
| Showdown 叫声 | MP3，单声道，44,100 Hz | 容器约 1.10 秒 | 8,433 | [bulbasaur.mp3](https://play.pokemonshowdown.com/audio/cries/bulbasaur.mp3) |

OGG 采样率与声道由 Vorbis identification header 读取，长度由末页 granule position 除以采样率得到；MP3 使用系统 `afinfo` 检查，容器长度包含编码延迟／填充，不能据此宣称它比 OGG 多一段角色台词。MP3 已复制到本次 visualization 目录的 `bulbasaur-cry.mp3`，供对话中试听；未自动播放，也未写入 firmware。

声音文件 SHA-256：

| 文件 | SHA-256 |
| --- | --- |
| latest OGG | `6233bc22546f161d61240c7eef8494a61c42f8ba56833f96313045d1cbbec575` |
| legacy OGG | `0dff41fa0a37c0cc5239fabbc8312710c6cf403a052707c6574db0aba84cb6e2` |
| Showdown MP3 | `1183ce411238926163d4d1cce45c84eb8d303baee2bfa9aa2dfd4925b104a5c6` |

角色配音另找到 Myinstants 的 [Bulbasaur](https://www.myinstants.com/en/instant/bulbasaur-3188/)（页面署名 saiyansilva2）和 [Bulbasaur sound](https://www.myinstants.com/en/instant/bulbasaur-sound-28561/)（页面署名 melon02）。页面有 MP3 链接，但未提供可核验的原作品、语种或官方授权，本次未听辨内容，故只记录为用户可试听的线索，不标成已核实的中文／日文配音，不推荐作为默认资源输入。The Sounds Resource 的 Pokemon Snap／Channel 目录在本次请求中返回挑战页，未取得音频条目；宝可梦官方图鉴请求亦返回防护页，不把 HTTP 200 当作成功核查。

对宠物首版可先将一段游戏叫声绑定到有效轻点后的回应动画，设置播放间隔并遵守系统音量／静音；这属于设计建议，尚未实现或验证设备播放。若后续要特定语言的动画配音，应逐条确认原始片段与使用条件，再定义欢迎、开心和困倦的语音映射。

## 2026-10-17 补充：其他像素画风选择

用户在查看 ChronoBall 改版后询问其他像素图选择。本轮继续以妙蛙种子为对象，比较同一角色的不同游戏版本和呈现方式，不将角色替换成其他宝可梦。PokeAPI 来源沿用本记录已核实快照 `289e842364648ec0495ae4ba12f48d5cbfbf670b`，通过实际下载和 Pillow 检查画布、帧数及透明背景。

| 预览标记 | 画风／来源 | 实测资源 | 动作范围 |
| --- | --- | --- | --- |
| A | [PMD Idle](https://github.com/PMDCollab/SpriteCollab/blob/0b346b2be91935c16a95bd90939447289c3c83da/sprite/0001/Idle-Anim.png) 第 1 行（从零计数）斜侧面 | 32×40 单帧，3 帧待机；同一现有动作集的另一个朝向 | 可复用原套动作资源，但部分吃饭／睡觉动作只有单方向，需处理动作衔接，不能声称全部动作都有 8 方向 |
| B | [火红／叶绿](https://raw.githubusercontent.com/PokeAPI/sprites/289e842364648ec0495ae4ba12f48d5cbfbf670b/sprites/pokemon/versions/generation-iii/firered-leafgreen/1.png) | 64×64 PNG，558 bytes | 本次取得的是单张静态全身图 |
| C | [心金／魂银](https://raw.githubusercontent.com/PokeAPI/sprites/289e842364648ec0495ae4ba12f48d5cbfbf670b/sprites/pokemon/versions/generation-iv/heartgold-soulsilver/1.png) | 80×80 PNG，722 bytes | 本次取得的是单张静态全身图；画布以实际文件为准，不套用其他宝可梦 96×96 的尺寸 |
| D | [黑／白](https://raw.githubusercontent.com/PokeAPI/sprites/289e842364648ec0495ae4ba12f48d5cbfbf670b/sprites/pokemon/versions/generation-v/black-white/animated/1.gif) | 37×38 GIF，51 帧，约 5.2 秒，19,484 bytes | 待机循环，尚无已核实的同套吃饭／睡觉动作 |
| E | [水晶](https://raw.githubusercontent.com/PokeAPI/sprites/289e842364648ec0495ae4ba12f48d5cbfbf670b/sprites/pokemon/versions/generation-ii/crystal/animated/1.gif) | 56×56 GIF，13 帧，约 2.72 秒，2,076 bytes | 复古短动画，非成套养成动作 |
| F | [PMD 开心头像](https://raw.githubusercontent.com/PMDCollab/SpriteCollab/0b346b2be91935c16a95bd90939447289c3c83da/portrait/0001/Happy.png) | 40×40 PNG，同目录 17 张表情 | 可做表情切换；保留头像自身的方形背景，不冒充全身动画或透明立绘 |

另核实 [金版透明静态图](https://raw.githubusercontent.com/PokeAPI/sprites/289e842364648ec0495ae4ba12f48d5cbfbf670b/sprites/pokemon/versions/generation-ii/gold/transparent/1.png)：56×56，426 bytes，作为复古静图线索；未额外占用对照图位置。

已生成同一精灵球布局下的六项对照 `bulbasaur-pixel-style-choices.png` 和 `bulbasaur-pixel-style-choices.gif`，保存在本次 visualization 目录。图中每张表盘仅为 300×300 的比较缩略图，不代替 466×466 产品验收；各角色以共同可见边界裁切、整数倍最近邻放大，动作期间不逐帧重裁而改变位置。组合 GIF 使用 100ms 采样展示，PMD 演示时序重新设定，不代表所有资源的原始时序；静态项保持静态，不用合成位移动画冒充独立动作。

外观推荐 D（黑／白），完整宠物动作优先 A（PMD）；B/C 可作为更细致的静态基础图，但若要求吃饭、睡觉等独立回应，需要另行补齐同风格动作。用户尚未选择最终画风。本轮不修改 firmware，原有表盘或素材选择未被静默替换；资源的版权与署名边界继续见本记录上文。

## 对 ESPocket 的建议

首个资源验证可只选 `Idle`、`Wake`、`Eat`、`Sleep`、`Pose`，再按交互需要加入 `Walk`、`Nod`、`Hop`。建议先展示一套统一像素风格供用户选择；随后再定义轻点回应、喂食、夜间睡眠及声音的映射，并在资源转换前固定输入文件和来源快照。

本次没有改变 Chronos 转换器或现有 Watch Face 的支持范围。PMD 的 PNG/XML 动作集需要独立的宠物动画资源转换与状态逻辑，不应通过宣称支持 Chronos 动画来接入。

## 2026-10-17 用户确认：D 黑／白

用户回复「D」，确定使用上述 D 候选。实际输入为固定 PokeAPI 快照中的黑／白 `animated/1.gif`，37×38，51 帧，原始循环 5,200ms，SHA-256 为 `354f4e74e6c3dfe5acfc0758707c07d0792ef592791d05a43dfddec13f34cb93`。

当前选定素材只覆盖待机循环。喂食、睡眠、唤醒或独立开心动作仍需同画风素材或另行设计；不将 PMD 的动作覆盖移植成 D 已具备的能力。本次只确认画风，不新增养成数值、交互入口或音频触发规则。

已生成 `chronoball-bulbasaur-bw-466.png` 和 `chronoball-bulbasaur-bw-466.gif`，独立预览规格与检查见 [ChronoBall 设计记录](2026-10-17-chronoball-pet-design.md)。本次未修改 firmware 或产品 catalog。
