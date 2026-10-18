# 2026-10-18 日语小精灵现成语音包核查

本轮按用户要求继续找**已整理、可下载的日语角色语音包**，不把需要人工切视频的合集当作交付。目标是当前 8 只：妙蛙种子、小火龙、杰尼龟、皮卡丘、可达鸭、耿鬼、伊布、卡比兽。前序背景见[日语原版来源核查](2026-10-18-pokemon-japanese-voices.md)和[首轮声音包核查](2026-10-18-pokemon-cry-sources.md)。

## 结果

找到并完整下载一个作者明确声明为日语的《任天堂明星大乱斗 特别版》语音包，压缩包校验与发布者一致。实际文件能定位**伊布、卡比兽，以及场景音库中的小火龙候选**。它是已经按音库、音效条目整理的现成包，不需要手工切视频，但仍须从游戏音库提取、解码为设备音频格式。

首轮包清单核查没有听辨其日语台词，也没有确认其中哪些条目是纯角色叫声、哪些是动作音效；“日语”依据是作者的明确声明。用户随后要求试听，已导出下文记录的 9 条 WAV；当前仍没有核实覆盖全部 8 只、可直接替换 firmware 音频的日语独立文件包，未修改 firmware。

## 已下载并检查：Japanese (JP) Assists, Pokemon, and Stage Hazards

- [发布页](https://gamebanana.com/sounds/87334)；[原站 API 元数据](https://gamebanana.com/apiv11/Sound/87334/ProfilePage)。
- 作者 **Quartet_shi**，署名职责为 `ported sounds from JP`；原声音署名 Nintendo/Bandai Namco。
- 作者明确写 `Japanese voices for Assist Trophies, Poke Balls, and stage cameos!`，受影响清单含 `All Poke Balls`、`Saffron Pokemon`。这是语言声明，不是从文件名或日语网页推断。
- [压缩包直链](https://gamebanana.com/dl/1651640)：`japanese_assist_trophy_pokemon.7z`，版本 1.0，25,369,177 字节。
- 发布者 MD5 与本次下载实测均为 `7d791b7b66b68e3884752e511fa4bfe5`。
- 本次实测 SHA-256：`acd3f17a92ae14995e37646517dc2771b07d2ce017d756b93ab329ef6348d25b`。

压缩包实际包含 `.nus3audio` 音频容器、`.nus3bank` 元数据及 `.tonelabel` 标签。检查了压缩包清单，并读取以下 `.nus3audio` 的 `NUS3/AUDI` 文件头、分块和 `TNNM` 命名条目。路径以下列共同前缀为基准：`Japanese Assist Trophy & Pokemon/sound/bank/`。

| 目标 | 实际文件与大小 | 实际条目 | 证据边界 |
|---|---|---|---|
| 伊布 / Eievui / 133 | `pokemon/se_pokemon_eievui.nus3audio`，59,680 B | `se_pokemon_eievui_vc`，另有 `landing`、`search`、`attack` | 文件与声线条目都明确对应伊布；尚未解码试听 |
| 卡比兽 / Kabigon / 143 | `pokemon/se_pokemon_kabigon.nus3audio`，131,456 B | `se_pokemon_kabigon_up`、`se_pokemon_kabugon_down` | 文件明确对应卡比兽；第二个条目的 `kabugon` 是原包拼写；尚未确认哪个条目包含合适叫声 |
| 小火龙 / Charmander / 4，候选 | `stage/se_stage_poke_yamabuki.nus3audio`，794,880 B | `se_stage_poke_yamabuki_charm_in`、`charm_in_foot`、`charm_fire` | 作者声明包括 Saffron Pokémon，场景音库含 `charm` 条目；尚需对照游戏、解码与试听确认角色及叫声边界 |

包中未找到妙蛙种子、杰尼龟、皮卡丘、可达鸭、耿鬼的独立对应音库。场景音库还有 `venu`、`poly`、`elec`、`chan` 等条目，不能把妙蛙花相关 `venu` 误算为妙蛙种子。作者的 `All Poke Balls` 指这款游戏中的精灵球出场角色，不表示全国图鉴全部角色。

## 可继续核查：All Japanese Voices

- [发布页](https://gamebanana.com/sounds/67926)；[原站 API 元数据](https://gamebanana.com/apiv11/Sound/67926/ProfilePage)。
- 作者署名 **plumbingsoon**，职责 `audio getter`。
- 标题明确 `All Japanese Voices`，描述含 `includes ... pokemon ...` 和 `all audio is ripped from game`。前一个已核验包的作者也明确链接此包作为配套 roster Japanese voice pack。
- [压缩包直链](https://gamebanana.com/dl/1651373)：`all_japanese_voices.7z`，46,876,330 字节；发布者 MD5 `c0d3db03c2b73d071b315d10c0f9f40b`。
- **本轮没有下载或核验压缩包文件清单。**它是继续寻找可操作角色语音的线索，不能据描述认定已取得皮卡丘、杰尼龟或其余目标的日语文件。

## 其他整理包为何暂不列作日语成果

| 来源 | 找到的整理形式 | 本轮判断 |
|---|---|---|
| [BDSP Anime Cries](https://gamebanana.com/mods/425742) | 可下载的 7z 模组包，作者描述来源含 Pokémon Channel、PokéPark Wii、Puzzle League、SSB | 描述未声明日语，且明确排除皮卡丘、伊布，因为作者称其动漫叫声已在原游戏内；不能直接作为 8 只日语包 |
| [Jaizor11：初代动漫语音 remastered](https://www.youtube.com/watch?v=mGxrSq0J5hY) | 作者描述提供按名字、按图鉴编号整理的两个下载包 | 这是一条现成包线索，但标题与描述未声明 Japanese，本轮未下载和听辨，不能当作日语成果 |
| [PokeMMO HQ Anime Cries](https://forums.pokemmo.com/index.php?/topic/86447-hq-pokemon-anime-cries-gen-1-5/) 的 `RealCries.zip` | 完整角色 WAV 包，原帖提供 MediaFire 下载 | 未声明日语；多项目标 WAV 帧长与已被用户确认为英语的来源一致，不作为新的日语候选 |
| [Modrinth 动漫叫声包](https://modrinth.com/project/sk1UEnyP) | 描述列出 29 只，包括妙蛙种子、小火龙、杰尼龟、皮卡丘、伊布 | 发布说明未声明日语，不能算作已确认的日语来源 |
| [Original Anime Cries for Cobblemon](https://modrinth.com/project/CrjptjUY) | 作者称含 649 只的 OGG 叫声 | 发布说明未声明 Japanese 或具体配音语言，覆盖数量不能替代语言核查 |

Jaizor11 原作者描述里的两个下载链接分别为[名字版](https://mega.nz/file/o44TwLyb#YF213VxLrqf4RvPTaWt_MeaMSgVAP5zaG-CexkUSWDU)、[编号版](https://mega.nz/file/t15xRaaC#IiYESS1VjJqM4D569u56iqYJ7DC1E2eLLukhrFcz0as)。只保存其线索身份，不宣称语言或可用性。其相关 GitHub 衍生仓库的部分文件不能替代原包的语言核查。

## 追加：用户试听导出

2026-10-18 用户要求试听。根据 NUS3AUDIO 的 `NMOF` 名称偏移与 `ADOF` 音频偏移／大小逐条提取 IDSP，再按 Nintendo DSP ADPCM 解码为单声道 48,000 Hz、16-bit PCM WAV。头部字段与预测算法参照 vgmstream 的 [IDSP Namco 解析](https://github.com/vgmstream/vgmstream/blob/master/src/meta/ngc_dsp_std.c)和 [NGC DSP 解码实现](https://github.com/vgmstream/vgmstream/blob/master/src/coding/ngc_dsp_decoder.c)。

不改变速度、音高、音量或采样率，不截断原始条目。校验全部预测器索引、原始声明的采样数与输出采样数；9 条输出均有有效非零信号，无 16-bit 满幅削波采样。Chrome Web Audio 成功解码全部 9 条，采样数、采样率与声道数均匹配原始声明，结果保存在试听目录 `checks.json`。该技术校验不能替代人工听辨或证明所有条目都是角色配音。

| 角色 | 原始条目后缀 | 时长（秒） | 本次呈现 |
|---|---|---:|---|
| 伊布 | `eievui_vc` | 0.747 | 主要试听候选，`vc` 为原条目名 |
| 伊布 | `eievui_landing` | 0.503 | 附加条目，尚未区分声音与动作音效 |
| 伊布 | `eievui_search` | 0.223 | 附加条目，尚未区分声音与动作音效 |
| 伊布 | `eievui_attack` | 0.669 | 附加条目，尚未区分声音与动作音效 |
| 卡比兽 | `kabigon_up` | 2.622 | 试听样本 1，不依据后缀猜测台词 |
| 卡比兽 | `kabugon_down` | 2.153 | 试听样本 2，保留原拼写 |
| 小火龙候选 | `charm_in` | 0.552 | 场景音库候选，需用户听辨确认 |
| 小火龙候选 | `charm_in_foot` | 0.257 | 附加动作音效候选 |
| 小火龙候选 | `charm_fire` | 2.642 | 附加喷火音效候选 |

本地试听输出位于 `/Users/jiyu/.codex/visualizations/2026/10/17/01a148f4-8de9-7181-8141-22015b92ae9b/pokemon-japanese-audio/`，逐条路径、SHA-256、时长、采样数和音量统计保存在同目录 `manifest.json`。这批文件用于试听选择，没有写入 firmware，也没有把卡比兽的完整长条目强行裁到当前设备的一秒预算。

## 接入判断

当前可复查的最强候选是已下载的日语 Smash 音库。伊布、卡比兽和 `charm` 条目已完成结构化提取并保留原音库映射，接下来由试听确认日语角色身份、是否含音效和可播放的完整长度。只有核实完成的角色才可登记为替换资源；其余角色仍需补齐明确语言及文件映射的来源。没有结果不等于日语包不存在，本轮的结论只覆盖已访问的发布页和实际取得的文件。

本次下载与解包均留在临时研究目录，尚未将候选音库纳入固件。

## 追加：皮卡丘与耿鬼

2026-10-18 用户继续询问这两只的角色声音，新增[皮卡丘与耿鬼日语角色声音补查](2026-10-18-pikachu-gengar-japanese-voices.md)。已完整核验上文 All Japanese Voices 的实际清单：369 项中没有皮卡丘或耿鬼音库。另取得 Melee 皮卡丘声音模组并导出可试听 WAV，保存了原资产、条目映射、语言证据边界、SHA-256 与设备格式体积估计；耿鬼仍未取得可交付的可靠日语音频。
