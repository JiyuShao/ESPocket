# 2026-10-18 皮卡丘与耿鬼日语角色声音补查

用户试听并选择前一轮伊布、小火龙与卡比兽候选后，继续询问皮卡丘和耿鬼。本记录追加可下载文件与角色来源证据，不修改 firmware 或替换现有资源。前序见[日语现成包核查](2026-10-18-pokemon-japanese-packs.md)。

## 本次结果

皮卡丘取得一个明确来源于《Super Smash Bros. Melee》的现成声音模组，已完整提取、解码其 36 个命名 voice 条目，产生可试听 WAV。来源链能关联到大谷育江的皮卡丘角色发声；模组作者没有把包标成 Japanese，故本轮将其登记为**Melee 原声试听候选**，待用户确认是否符合期望。

耿鬼找到上传者明确标为 Japanese、说明取自动画 JN016 的片段，但本轮未取得其独立可试听音频文件。其他下载按钮或声音包未提供足够语言、录音来源证据，不计为已经找到的日语素材。当前没有可直接交付集成的耿鬼日语资源。

## All Japanese Voices 实际包内容

完整下载了前序线索 [All Japanese Voices](https://gamebanana.com/sounds/67926)，[直链](https://gamebanana.com/dl/1651373)。压缩包 `all_japanese_voices.7z` 为 46,876,330 B，本次 MD5 与发布者一致：`c0d3db03c2b73d071b315d10c0f9f40b`；本次 SHA-256 为 `4cb4e11c4d366bf4d25f291349243632fa84bdce17c478ce67682cd243f3efd5`。

实际清单为 369 项，**不含 `pikachu`、`pichu` 或 `gengar` 对应音库**。含杰尼龟 `vc_pzenigame_c00` 至 `c07` 和妙蛙草 `vc_pfushigisou_c00` 至 `c07`；妙蛙草不是当前目标妙蛙种子，卡比也有模仿这些角色的 `vc_kirby_copy_*` 条目，不能计作原角色语音。本轮没有提取这些非本次目标的条目。

临时文件与完整清单保存在 `/private/tmp/espocket-pika-gengar-jp/all_japanese_voices.7z`、同目录 `all_japanese_voices-filelist.txt`。这一步将前序“尚未下载核验”的线索推进为已查明实际覆盖范围。

## 皮卡丘：Melee Voice/SFX 现成包

### 来源与语言证据

- [模组发布页](https://gamebanana.com/sounds/45234)，[原站 API](https://gamebanana.com/apiv11/Sound/45234/ProfilePage)，作者 **BruhLookAtThis**。
- 作者明确写 `Replaces Pikachu's voice & SFX with his Melee counterparts`，并列出 `vc_pikachu.nus3audio (main voice clips, ALL slots)` 与 `se_pikachu.nus3audio (SFX + some voice clips, ALL slots)`。原资产署名 Nintendo。此处确认的是作者声明的游戏来源与实际音库映射。
- [大谷育江的声优事务所官方资料](https://mausu.net/talent/otani-ikue.html)明确列出 `「ポケットモンスター」シリーズ（ピカチュウ）`，作为角色声优的第一方证据。
- [SmashWiki 的 Melee 皮卡丘条目](https://www.ssbwiki.com/Pikachu_(SSBM))明确写 `Ikue Ōtani reprises her role as Pikachu in Melee with new voice clips.`。这是游戏配音关联的社区资料，证据等级低于原游戏演职员表；本轮没有核对游戏演职员表。
- [大谷育江本人访谈](https://www.howtodrawmanga.com/blogs/peek-at-chu/69336005-pika-chu-an-interview-with-ikue-otani-the-voice-of-pikachu)说明皮卡丘只说自己的名字，并说 `because Pikachu doesn’t speak Japanese, children all over the world can hear my voice.`。这解释了日本声优的角色发声在不同语言发行中沿用的背景，不能替代逐文件听辨。

模组没有 Japanese 标记，不能因发布在英文站点就说它是英语配音，也不能仅因声优是日本人就宣称每个文件已通过日语听辨。准确描述为：**作者声明来自 Melee 的皮卡丘角色声音，声线与大谷育江的角色演绎有可追溯关联，提供原条目供用户试听选择**。没有将它冒充为上文 All Japanese Voices 包中的文件。

### 下载与提取

- [压缩包直链](https://gamebanana.com/dl/1040423)：`pikachumeleesound---v1-3b.zip`，9,050,958 B。
- 发布者 MD5 与本次实测均为 `8652e58aefcfa3611bc8aca748e4a8b2`。
- 本次 SHA-256：`a9483046e9fe8994dfdb6594437bbeaace861bdc855990d3acf15b83cbd77cce`。
- 只提取 `sound/bank/fighter_voice/vc_pikachu.nus3audio`，按 NUS3AUDIO 的 `NMOF` 名称偏移和 `ADOF` 音频位置映射逐条读取 IDSP，复用前序已使用的 Nintendo DSP ADPCM 解码方法。
- 36 个条目全部按其声明的声道数、48,000 Hz 采样率和采样数导出 WAV；没有变速、变调、裁切或增加音量。包内有静音、近静音占位及重复内容，不把条目数量等同于 36 条独立可用叫声。`vc_pikachu_003` 解码信号有满幅采样，不选作本轮优先候选。

全部导出文件位于 `/private/tmp/espocket-pika-gengar-jp/pikachu-wav/`，同目录 `manifest.json` 保存原条目、采样数、时长、峰值、RMS、削波计数和 SHA-256。导出脚本为 `/private/tmp/espocket-pika-gengar-jp/export_pikachu.py`；原压缩包、原站元数据保存在同一临时研究目录。

### 短点击优先试听候选

本轮向用户呈现 `001` 与 `appeal03` 两条，另附更短的 `appeal01` 供比较。三条均为单声道 16-bit PCM、48 kHz，无满幅削波。这里根据长度、有效信号和原条目分类筛选，没有据名称虚构实际词句或情绪，需要用户试听确认。

| 原条目 | 时长 | 原采样数 | 当前 WAV 体积 | 预计 16 kHz 单声道 PCM 体积 |
|---|---:|---:|---:|---:|
| `vc_pikachu_001` | 0.711625 s | 34,158 | 68,360 B | 22,772 B；标准 WAV 22,816 B |
| `vc_pikachu_appeal01` | 0.371604 s | 17,837 | 35,718 B | 约 11,892 B；标准 WAV 约 11,936 B |
| `vc_pikachu_appeal03` | 0.961625 s | 46,158 | 92,360 B | 30,772 B；标准 WAV 30,816 B |

16 kHz 体积按原时长等速重采样、16-bit 单声道计算，采样数向上取整；表中只给出估计，本轮没有为 firmware 生成 16 kHz 替换文件。

- `vc_pikachu_appeal01.wav`：`/private/tmp/espocket-pika-gengar-jp/pikachu-wav/vc_pikachu_appeal01.wav`；SHA-256 `85dc1b54c92b151be9ca12630489b2a86df0379060341b6ccb3a0df0dcb4f111`。
- `vc_pikachu_appeal03.wav`：`/private/tmp/espocket-pika-gengar-jp/pikachu-wav/vc_pikachu_appeal03.wav`；SHA-256 `7936c2c2ecf441112d0b349521550f61acbe5a1b5d171ae5db9678a569e411a2`。

`vc_pikachu_001.wav` 的 SHA-256 为 `eefb5c29afd2d1f5286f76b7523497121008d32118afee9601a7d43036099fda`。`vc_pikachu_appeal02.wav` 为 1.348250 s、129,476 B，与 `vc_pikachu_win01.wav` 解码后相同，不计作两条不同素材。

## 耿鬼：证据与缺口

| 来源 | 本次取得的证据 | 当前结论 |
|---|---|---|
| [ゲンガー (Gengar)'s anime cry (Japanese)](https://www.youtube.com/watch?v=lEOa9h2H_QA) | 上传者标题明确 Japanese；原页面的 `attributedDescription` 写 `Gengar/ゲンガー (Gengā)'s Japanese cry. Taken from episode JN016 of Pokémon Journeys: The Series` | 明确语言与集数的片段线索；播放器返回需登录验证，本轮没有取得或切出音频，也没有绕过验证 |
| [Pokkén Tournament 的 Gengar 声包目录](https://sounds.spriters-resource.com/wii_u/pokkentournament/asset/399944/) | 搜索索引显示角色包、上传者 Random Talking Bush、133 项；直接访问返回 HTTP 403 | 没有取得文件清单、语言或音频，不计可用素材 |
| [Gengar Voice Clip 1](https://tuna.voicemod.net/sound/4fa355cf-5214-4ec3-a9c0-b69603ef6603) | 页面提供独立 MP3，作者 ABSOLPLAYZ；描述仅 `Gengar`，站点结构化元数据 `inLanguage: en` | 缺少录音原出处与日语声明，不能作为已确认日语角色原声；未下载交付 |
| [Gengar Cry 1 Pokémon](https://www.zedge.net/notification-sounds/274d683f-4575-408c-8d59-a3df87bbe148) | 页面有 MP3，作者 4w3s0m36uy，描述为空 | 无语言、演绎和作品出处证据，未下载交付 |
| [Gengar & Charmeleon Moveset](https://gamebanana.com/mods/525595) | 模组署名另列 Revilo!、CavNova 为 `Voice line, Characall` 贡献者 | 没有日语原配音来源说明，不能认定为官方日语录音，未下载交付 |

The Sounds Resource 的 PokéPark 日语条目仍主要能查到少数主角的明确 Japanese 分类，不能将它推广成耿鬼已存在对应日语文件。前轮已被用户确认为英语的 Anime 包及游戏电子叫声也不作为此次补齐方案。

本次没有找到耿鬼准备好的可靠日语单条或角色包。若继续处理 JN016 片段，仍需要取得可播放来源、确认对应声线、声音是否重叠和准确片段边界，完成这些步骤后才可登记为新的可试听与集成资源。

## 后续选择

同日用户试听 `001` 与 `appeal03` 后确认两条都保留，分别用于摸摸与投喂。该选择及随后的资源派生、大小、构建与未执行的真机听感边界由[集成记录](2026-10-18-japanese-companion-audio.md)持有；不改变此处对模组语言证据的限制。
