# 2026-10-18 剩余日语小精灵原声补查

本轮延续[日语声音包核查](2026-10-18-pokemon-japanese-packs.md)与[皮卡丘、耿鬼补查](2026-10-18-pikachu-gengar-japanese-voices.md)，重点补齐妙蛙种子、可达鸭，并记录耿鬼线索的证据边界。用户已拒绝先前英语动漫叫声包，不能因为音频存在就把未知语言或电子游戏叫声登记为日语原声。

本记录保存来源与技术筛选结果；firmware 的实际接入、处理参数、资源预算和验收由[剩余电子叫声替换记录](2026-10-18-replace-electronic-cries.md)持有。研究过程没有主观听辨，不以文件名、网页语言或自动字幕猜测角色台词。

## 已取得：妙蛙种子日语动漫短叫声

来源为上传者 **霍顿** 发布的[神奇宝贝 日语妙蛙种子终于不说种子了 你们觉得哪个萌](https://www.bilibili.com/video/BV1Xs411M7iD/)，投稿时间为 2018-08-09。Bilibili 公开 metadata 返回 `bvid=BV1Xs411M7iD`、`aid=28935888`、`cid=50174835`，P1 名称为 `精灵宝可梦 无印 - 50.妙娃种子的不思议花园(Av7419870,P50)_1`；视频共 201 秒。语言依据是上传者明确标为日语，画面对应原动画中妙蛙种子和皮卡丘的对话；上传者不是 Pokémon 原发布方，不能将这条传播路径写成官方素材包。

匿名访问正常播放器可以播放，页面显示「试看30秒」。研究仅使用这一公开试听范围，没有登录或越过试看限制。初次直接请求公开 API 返回的媒体地址收到 403；随后使用匿名 Chrome 正常页面播放，保存播放器实际取得的标准 206 媒体响应。播放器可能预取更远的媒体数据，提取时只拼接初始化段和前 6 段：视频累计 30 秒，音频按原 `sidx` 时长累计约 29.9948 秒。

可追溯本地材料位于 `/private/tmp/espocket-pika-gengar-jp/`：`bulba-bilibili-view.json` 保存视频元数据，`bulba-bilibili-browser.json` 保存匿名页面状态与播放情况；`bulba-bilibili-public-preview/capture.json` 保存实际媒体响应的 byte range 与 SHA-256。拼接时验证字节连续，没有填补缺失数据或获取未播放授权范围。

| 材料 | 实测信息 |
|---|---|
| 公开前 30 秒音轨 `audio-first-30s.m4a` | 255,171 B；SHA-256 `82e02cd03af2ef30c4414fffa58cf31ca5c1a605b80e427b985243079716e231` |
| 前 30 秒视频 `video-first-30s.mp4` | 577,098 B；SHA-256 `9d27df38ddf049e619deea9311cc53b3f6081b074a2ea4675228b2837da6edb3` |
| 解码单声道 `audio-first-30s-decoded.wav` | 44,100 Hz、PCM16；1,322,764 frames、29.994649 秒；2,645,572 B；SHA-256 `7a999c5bb3176806c15cd2ef112eb451a704d79fff1adb5cf567824e161814a3` |
| 短叫声 `bulbasaur-japanese-call.wav` | 来源音轨 4.35–5.05 秒，0.700 秒；30,870 frames、44,100 Hz、mono PCM16；61,784 B；SHA-256 `a702ca45755202e7d9a3e017f0b2a72950c7a3f3583dc3c8de4bfa62318d2c96` |

上述文件均位于 `bulba-bilibili-public-preview/`。对应短叫声 metadata 为同目录 `bulbasaur-japanese-call.json`。解码使用 Chrome Web Audio，立体声按算术平均转为单声道，再量化 PCM16；选段是原始 PCM 切片，没有调整音量、音高、速度、淡入淡出或分离背景声。

选段依据是画面中约 4.5 秒妙蛙种子转头开口，以及波形中 4.55–4.85 秒的独立发声区域。前一段约 4.0–4.28 秒的事件在皮卡丘开口画面内，已避开；选段前后回落至原片环境底噪。短叫声 peak 为 3,241、RMS 为 665.75，无满幅削波采样。设备使用 16 kHz、mono PCM16 时，0.700 秒对应 22,400 B PCM，另加 WAV header。角色映射采用画面与口型佐证，未声称听辨日语字词或核实单条配音演员。

## 已取得：可达鸭《宝可梦礼宾部》日语原声候选

来源为 **Netflix Japan** 已认证账号发布的[コダック好きは必見！ 癒し効果抜群のシーン集](https://www.tiktok.com/@netflixjapan/video/7545024487012584734)。公开页面 metadata 中 `author.uniqueId=netflixjapan`、`verified=true`，描述明确是 `ポケモンコンシェルジュ` 的可达鸭场景集，music 标为 `original sound - Netflix Japan`、`original=true`。公开元数据精确时长 37.92975 秒。

这是《宝可梦礼宾部》的原声来源，不应误署名为 TV 动画可达鸭的演员。**高坂宙 / Hiroshi Kousaka** 的[所属事务所个人资料](https://aksent.co.jp/profile/kousaka_hiroshi/)明确列出 `ポケモンコンシェルジュ（コダック）`。其[本人开播公告](https://x.com/chu5838/status/1740282521542398141)为补充线索，本轮没有直接读取公告正文。Netflix 另有[作品官方日语介绍](https://about.netflix.com/ja/news/pokemon-concierge-new-episodes-premieres-september-4)。官方日本发布方、作品身份与第一方演员资料构成来源链，不等于已经逐条人工听辨。

| 材料 | 实测信息 |
|---|---|
| 原始公开 music 音轨 `psyduck-netflixjp.audio` | 实际为 MP3；607,132 B；SHA-256 `4a519382940a5236ffaa87abe42f7bfc782c3abbdc27b1626c772f7d04683a2d` |
| 解码 `psyduck-netflixjp-decoded.wav` | 44,100 Hz、mono PCM16；1,672,704 frames、37.929796 秒；3,345,452 B；SHA-256 `d2f5f166bfda71ec95ccecc06b914a06b04e7daa200a1c37b43ae9d62ccdcbbf` |
| 候选 1 `psyduck-netflixjp-call-1.wav` | 来源 1.25–2.15 秒；0.900 秒、39,690 frames；79,424 B；SHA-256 `2c8c9026d303a72d4f4e2edbae1f4bf8f9d183bbbf8cfc81c01a0f01b769c9da` |
| 候选 2 `psyduck-netflixjp-call-2.wav` | 来源 5.05–5.95 秒；0.900 秒、39,690 frames；79,424 B；SHA-256 `e10a9c630f6a5278dc67d856ee15cc37c9410eb8f61ed9f6eff22be9a4409126` |
| 候选 3 `psyduck-netflixjp-call-3.wav` | 来源 0–0.80 秒；0.800 秒、35,280 frames；70,604 B；SHA-256 `c1b692fa346fb235824beb5cb8605b6eef2990420acf3943fa3f05567ba87464` |

上述文件直接位于 `/private/tmp/espocket-pika-gengar-jp/`。原始来源描述与校验保存在 `psyduck-netflixjp-source.json`；逐条筛选数据保存在 `psyduck-short-candidates.json`。使用与妙蛙种子相同的解码、混声和 PCM 切片方法，没有增加效果。3 条均无满幅削波采样。

候选 2 的主要波形约 5.1 秒开始增强、5.3–5.5 秒达到高点、约 5.9 秒回落；下一发声事件约 6.2 秒。其 peak 为 15,731、RMS 为 2,899.09。设备使用 16 kHz、mono PCM16 时，完整 0.900 秒对应 28,800 B PCM。时间戳基于下载的 music 音轨，不宣称与原剧集帧时间完全相同。候选 3 从发布音轨起点开始，可能已被原发布剪辑截断，不作为优先候选。

公开自动字幕把部分角色发声猜成韩语「어」「왜」，机器翻译又显示为英语「Uh」「Why」。这些是自动识别的猜测，不能据此把角色语言判为韩语或英语，也不能当作真实台词。

## 妙蛙种子官方 ASMR：取得音轨但没有合适叫声证据

另取得 Pokémon 已认证账号的[ASMR 片段](https://www.tiktok.com/@pokemon/video/7106793247837637890)，原文明确链接主题为 `「ASMR・森の音 - フシギダネといっしょ」`，对应[官方 YouTube 原视频](https://www.youtube.com/watch?v=HcMeAvf5-xo)。发布 music 标为官方 original sound，来源身份明确。

原音轨 `bulbasaur-official-source.audio` 为 M4A/AAC、647,321 B，SHA-256 为 `8744f6d16d5091b3571bf105a2e652c70f4d37c4892676abc897f8b7d9acf0b9`；Chrome 解码得到约 39.3333 秒的 44,100 Hz mono PCM16。按 100 ms 统计，其大部分 RMS 约 170–300，少量峰值约 542，尚未定位到明确、独立的角色发声区域。本轮不将环境音片段冒充妙蛙种子叫声，也没有据角色名称给这条 ASMR 指定配音演员。

官方账号其余数条妙蛙种子线索返回 WAF 页面，未取得公开 metadata；没有绕过限制。找到的 NicoCommons「Skypeチャット音」发布者明确称 `声マネ`，属于模仿，未纳入原版候选。

## 其他整理包与耿鬼线索

| 来源 | 本轮实际取得或核查 | 判断边界 |
|---|---|---|
| [PokeMMO SoundPackTV](https://forums.pokemmo.com/index.php?/topic/59823-anime-sounds-and-cries-soundpacktv/) | 原作者 AdrielMendoza 提供 `SoundPackTV 2.2.zip` 的公开 Mega 链接，描述为动漫声音小合集 | 原帖未声明日语；未下载、解密或试听，不能算作新日语素材 |
| [BDSP Anime Cries](https://gamebanana.com/mods/425742) | 下载作者 RivalMarik 的 `pokemon_bdsp_anime_cries_v20a_23ff6.7z`，8,927,885 B；实测与发布 MD5 均为 `3070c54ac45e9367d4927f4f22e5c8ee`；检查实际清单 | 文件为数字 ID 的 WEM，附有英文台词命名替代项；作者未声明日语，也没有角色 ID 映射，未作为日语妙蛙种子来源 |
| [Pokémon 3D Anime Cries](https://forum.pokemon3d.net/threads/6370/) | 搜索定位作者发布帖，访问时 TLS 连接失败 | 没有取得包或语言声明，不重复把它列为可用成果 |
| [Hey You, Pikachu! Sounds Resource](https://sounds.spriters-resource.com/nintendo_64/heyyoupikachu/) | 搜索显示有 Bulbasaur & Venusaur 条目，直接公开页面返回 403 | 未取得实际文件与语言证据，未绕过访问限制 |

耿鬼方面，本轮取得下列 Pokémon 官方账号的公开视频 music 音轨。官方账号及角色标签不能单独证明其中含耿鬼叫声，未把这三条登记为合适日语短叫声。实际音轨与对应 `-metadata.json` 同在研究临时目录。

| 来源 | 原始文件 | 时长／字节／SHA-256 |
|---|---|---|
| [7564231057826942209](https://www.tiktok.com/@pokemon/video/7564231057826942209) | `gengar-official-756423.audio` | 约 14.759 秒；236,191 B；`6377aedefd582518d7c3c6bfed5b54366791d031343a6cce8441d44f08111168` |
| [7566839748866624786](https://www.tiktok.com/@pokemon/video/7566839748866624786) | `gengar-official-756683.audio` | 约 15.987 秒；256,356 B；`c544563fb6ce6fd68f6ebf7d2b26896b2557c0ee12b9df77bec746392c77fd73` |
| [7566572895825087751](https://www.tiktok.com/@pokemon/video/7566572895825087751) | `gengar-official-756657.audio` | 约 10.344 秒；166,024 B；`3b830704b4a56b44851050e0eb468f9a139c7beac70ff4ec487e9258fae26f1e` |

另取得 ABSOLPLAYZ 上传的 [Tuna Gengar 候选](https://tuna.voicemod.net/sound/4fa355cf-5214-4ec3-a9c0-b69603ef6603)，原始 MP3 为 22,656 B、1.416 秒，SHA-256 为 `d01595965a649b01c051aeaee617771a88e2c139d62a6efc3747b15fbca18e74`。发布者只写「Gengar」，没有原始录音出处或语言声明；网页通用 `inLanguage=en` 也不能替代对声音本身的辨认。这条只按未知语言候选记录，用户是否接受及后续接入由主 ticket 另记，不在本记录内宣称日语已证实。

## 验证范围

本轮确认了实际取得文件、来源 metadata、原始压缩音轨校验、PCM 解码与切片统计。妙蛙种子额外比对了原动画画面与口型。没有主观听辨台词、完整剧集配音表核查或设备扬声器试听；手机／电脑上可解码也不代表设备音量与质感已经验收。
