# 2026-10-18 小精灵角色语音与游戏叫声核查

用户反馈不同小精灵听起来不对，并进一步说明希望听到动画中类似“皮卡皮卡”的角色叫声。本记录区分现有游戏叫声与新增动画语音候选，保存可追溯的物种映射、声音实测数据和未验证项；本轮没有替换 firmware 音频或完成设备播放验收。

## 结论

找到了覆盖现有 8 只小精灵的同一套 **Anime 角色语音候选**。来源作者明确将这一组标为“Cries from the Anime TV show”，同时保留了另一套 FireRed 叫声；不能把两套目录混用。文件按全国图鉴编号命名，上游实现中的编号到角色映射与 ESPocket 的 8 个角色一致。该事实能证明上游作者的分类和绑定关系，不能代替逐条试听，也不能证明每段均为无背景声、无其他人物声音的干净动画原声。[来源 README](https://github.com/AlucardTheFirstHunter/CryReplacementMod/blob/15ccec1271e36e3bec01da4ea73847a71785573a/README.md)、[来源代码](https://github.com/AlucardTheFirstHunter/CryReplacementMod/blob/15ccec1271e36e3bec01da4ea73847a71785573a/CryReplacementMod/main.lua)

现有输入使用 PokeAPI `latest` 叫声目录。其 API 只把两种字段定义为最新和旧版的叫声表现，没有承诺提供动画角色说名字的配音。本次本地核查未发现 8 只共用一个音频或文件内容串错；用户期望与所选素材类别不同，是已明确的一项问题。设备上是否还存在播放失真，仍没有物理复现证据。[PokeAPI 数据契约](https://pokeapi.co/docs/v2#pokemon)、[Cries README](https://github.com/PokeAPI/cries/blob/b3a9044bb839b5e3152aaa536c7b463a0fcf0140/README.md)

## Anime 候选来源与映射

仓库固定在 commit `15ccec1271e36e3bec01da4ea73847a71785573a`。作者 README 说明该 mod 给第一世代 151 只宝可梦提供 Original、FireRed、Anime 三种选项；Anime 文件由 Discord 用户 vMarik 提供。仓库没有给出每段动画的集数、时间码或原始录音来源，因此这里把它标为**作者声明的动画语音包**，不标为已经逐集核实的官方配音素材。[固定 README](https://github.com/AlucardTheFirstHunter/CryReplacementMod/blob/15ccec1271e36e3bec01da4ea73847a71785573a/README.md)

上游 `main.lua` 的 `SPECIES` 数组按图鉴顺序列出角色；`applyCries()` 遍历 `ipairs(SPECIES)`，使用数组序号作为 `dex`，再由 `packCryPath()` 拼出 `assets/<pack>/<dex>.ogg`。因此下表的物种绑定来自实现本身，不是根据音频文件名猜测角色。[固定 main.lua](https://github.com/AlucardTheFirstHunter/CryReplacementMod/blob/15ccec1271e36e3bec01da4ea73847a71785573a/CryReplacementMod/main.lua)

| 图鉴 ID | 小精灵 | Anime 原文件 | 真实编码／声道／源采样率 | 解码时长 | 原文件字节 |
|---:|---|---|---|---:|---:|
| 1 | 妙蛙种子 Bulbasaur | [1.ogg](https://raw.githubusercontent.com/AlucardTheFirstHunter/CryReplacementMod/15ccec1271e36e3bec01da4ea73847a71785573a/CryReplacementMod/assets/Anime/1.ogg) | Ogg Vorbis／双声道／48,000 Hz | 1,403.33 ms | 21,123 |
| 4 | 小火龙 Charmander | [4.ogg](https://raw.githubusercontent.com/AlucardTheFirstHunter/CryReplacementMod/15ccec1271e36e3bec01da4ea73847a71785573a/CryReplacementMod/assets/Anime/4.ogg) | Ogg Vorbis／双声道／48,000 Hz | 1,487.50 ms | 21,744 |
| 7 | 杰尼龟 Squirtle | [7.ogg](https://raw.githubusercontent.com/AlucardTheFirstHunter/CryReplacementMod/15ccec1271e36e3bec01da4ea73847a71785573a/CryReplacementMod/assets/Anime/7.ogg) | Ogg Vorbis／双声道／48,000 Hz | 1,751.63 ms | 24,382 |
| 25 | 皮卡丘 Pikachu | [25.ogg](https://raw.githubusercontent.com/AlucardTheFirstHunter/CryReplacementMod/15ccec1271e36e3bec01da4ea73847a71785573a/CryReplacementMod/assets/Anime/25.ogg) | Ogg Vorbis／双声道／48,000 Hz | 976.90 ms | 18,417 |
| 54 | 可达鸭 Psyduck | [54.ogg](https://raw.githubusercontent.com/AlucardTheFirstHunter/CryReplacementMod/15ccec1271e36e3bec01da4ea73847a71785573a/CryReplacementMod/assets/Anime/54.ogg) | Ogg Vorbis／双声道／44,100 Hz | 1,377.23 ms | 32,309 |
| 94 | 耿鬼 Gengar | [94.ogg](https://raw.githubusercontent.com/AlucardTheFirstHunter/CryReplacementMod/15ccec1271e36e3bec01da4ea73847a71785573a/CryReplacementMod/assets/Anime/94.ogg) | Ogg Vorbis／双声道／44,100 Hz | 2,732.69 ms | 36,778 |
| 133 | 伊布 Eevee | [133.ogg](https://raw.githubusercontent.com/AlucardTheFirstHunter/CryReplacementMod/15ccec1271e36e3bec01da4ea73847a71785573a/CryReplacementMod/assets/Anime/133.ogg) | Ogg Vorbis／双声道／44,100 Hz | 663.21 ms | 15,418 |
| 143 | 卡比兽 Snorlax | [143.ogg](https://raw.githubusercontent.com/AlucardTheFirstHunter/CryReplacementMod/15ccec1271e36e3bec01da4ea73847a71785573a/CryReplacementMod/assets/Anime/143.ogg) | Ogg Vorbis／双声道／48,000 Hz | 2,017.50 ms | 29,282 |

实测：8 个文件全部通过浏览器 `decodeAudioData()`，文件 SHA-256 有 8 个不同值。表中源采样率／声道读取 Vorbis identification header；时长以浏览器实际解码结果为准，而不是将分析时使用的 `OfflineAudioContext(1, 1, 48000)` 误写为源采样率。Vorbis 末页 granule 时长与浏览器实际解码时长可能有少量差异，例如皮卡丘约 979.56／976.90 ms，伊布约 666.12／663.21 ms。实测脚本与 JSON 保存在本地临时目录 `/private/tmp/espocket-anime-cries/`，不是 firmware 的新输入。

## 对照试听

会话试听包含八只的 Anime 候选与当前游戏源文件，共 16 条；位置为 `/Users/jiyu/.codex/visualizations/2026/10/17/01a148f4-8de9-7181-8141-22015b92ae9b/pokemon-voice-audition.html`。保留原始音频供比较，不做加速、剪裁或归一化；一次只播放一条，默认播放器音量 45%。该音量不等于设备音量或响度已经匹配。

本地 Chrome／Playwright 核验 16 条逐一成功进入播放状态、再次点击停止，736px 与 320px 宽度无横向或按钮文案溢出，没有页面脚本错误；已检查两种宽度截图。结果临时保存在 `/private/tmp/espocket-anime-cries/audition-checks.json`。检查证明试听功能可用，不代替人耳确认内容。

## 现有资源审计

本次主任务核查了 `inputs.json`、浏览器演示内的 8 段音频与生成后的 PCM：演示中每只的音频字节与各自登记的源文件一致，生成音频数组与各自 PCM 输入完全一致，8 只分别具有不同的内容 hash。没有发现通过复用同一条妙蛙种子叫声来冒充其他角色的情况。该检查能排除这些文件层面的错误，不能排除耳机、浏览器输出或设备扬声器的主观听感问题。

PokeAPI Cries 固定 commit 为 `b3a9044bb839b5e3152aaa536c7b463a0fcf0140`，README 说明文件由 PokeAPI ID 绑定角色、收录源包括 Pokémon Showdown、Veekun、The Sounds Resource。本次读取的 [Pikachu API](https://pokeapi.co/api/v2/pokemon/25) 返回 `id: 25`、`name: pikachu` 及对应 `latest/25.ogg`、`legacy/25.ogg`。官方 API 文档只定义 `latest` 为“The latest depiction of this Pokémon's cry”、`legacy` 为“The legacy depiction of this Pokémon's cry”；未给出精确世代、语言或声优保证。[README](https://github.com/PokeAPI/cries/blob/b3a9044bb839b5e3152aaa536c7b463a0fcf0140/README.md)、[API 文档](https://pokeapi.co/docs/v2#pokemon)

现有文件中皮卡丘 `latest/25.ogg` 实际为 MP3，其余 7 个为 Ogg Vorbis。已有离线转换使用实际解码结果，并将该文件以 `.mp3` 保存，不依据错误扩展名解释编码；这与 Anime 包内真正的 Ogg Vorbis `25.ogg` 是两个不同文件。其余已有游戏声音的来源、时长和早期版本见[前次素材核查](2026-10-17-pokemon-companion-assets.md)。

## 另一条候选来源：PokéPark

公共索引发现 The Sounds Resource 的 **Voices — PokéPark Wii: Pikachu's Adventure** 包：当前 [asset/395300](https://sounds.spriters-resource.com/wii/pokeparkwiipikachusadventure/asset/395300/)，旧地址为 [sound/1748](https://www.sounds-resource.com/wii/pokeparkwiipikachusadventure/sound/1748/)。但本轮直接请求页面、公开下载端点和旧资源 ZIP 均返回 HTTP 403，未取得包内容；因此只记录为后续候选，没有声称已经确认其中 8 个对应文件或它们的语言。搜索索引也不能代替包内映射与试听。

## 接入前的明确限制

当前 [PcmEffect](../../../firmware/components/espocket_app_effects/src/pcm_effect.cpp) 对 16,000 Hz、双声道、16 bit 音频施加 64,000 字节／1 秒的上限。新 Anime 候选中 6 条超过 1 秒，直接沿用当前转换／播放约束会拒绝它们；只有皮卡丘、伊布在该时长之内。本轮没有为了满足上限而加速或任意截断语音，也没有通过放大音量来掩盖素材差异。

后续替换前需要逐条试听确认：是否为对应角色、是否保留完整叫声、是否有背景音乐或别人的声音，以及实际设备音质。确认后再选择合适的完整短片段或调整受控播放预算，并将源 SHA、截取区间和转换参数一起登记。自动更换精灵仍应保持静音；本次声音研究不改变互动准入、系统静音／音量或 Audio Owner 契约。

本轮未完成逐条人工听辨、动画集数溯源、语音语言确认或真机扬声器测试。Anime 来源仓库的作者声明是当前出处证据的上限，不能将公开文件自动表述为官方发布的可商用语音包。

## 仓库检查

`git diff --check` 通过。`python3 scripts/docs/check.py --markdown` 已执行，未报告本次 031 文档的问题；全仓结果因并行 036 工作的缺失目标与过期链接退出 1，涉及其 `02-design-invocation-contract.md`、`2026-10-18-invocation-contract-baseline.md` 和 `ai-capability-contract.md`。本次未修改这些并行文档，也未将全仓 Markdown 声称为通过。

## 后续语言反馈

2026-10-18：用户试听后反馈“动画怎么是英语的，有原版日语的吗”，确认本轮候选不符合其语言偏好，后续选材以日语原声为目标。先前未核实语言的边界保留；新找到的官方日语视频参考与民间日语合集另记于[日语原声核查](2026-10-18-pokemon-japanese-voices.md)，不把上一套改称日语资源。
