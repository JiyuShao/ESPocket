# 2026-10-18 剩余电子叫声替换

本轮范围与状态由 [16](../issues/16-replace-electronic-cries.md) 持有。用户要求全部替换电子叫声，沿用之前的日语角色原声偏好。

## 输入基线

八只共十条 16 kHz mono PCM，合计 360,022 B。妙蛙种子、杰尼龟、可达鸭、耿鬼的四条 PokeAPI `latest` 仍为电子叫声，共 112,134 B；其余六条是前一轮已试听接入的角色录音。本轮保持后六条不变。

## 妙蛙种子来源

- 上传者霍顿发布的[日语妙蛙种子动画片段](https://www.bilibili.com/video/BV1Xs411M7iD/)，P1 metadata 对应无印第 50 集《妙娃种子的不思议花园》。上传者明确标注日语，角色关联采用约 4.5 秒画面中妙蛙种子开口与独立波形佐证；没有逐条听辨日语台词或声优身份。原轨、匿名播放范围及媒体 hash 见[补查记录](2026-10-18-remaining-character-voice-sources.md)。
- 仅使用匿名正常播放器开放的前 30 秒试听，选取 4.35–5.05 秒，避开此前皮卡丘发声。原 WAV 为 44.1 kHz mono、0.700 秒，SHA-256 `a702ca45755202e7d9a3e017f0b2a72950c7a3f3583dc3c8de4bfa62318d2c96`。
- 原始源保持不变，仅派生 PCM 使用清单 `cry_gain: 6` 补偿偏低音量。转换器拒绝造成削波的增益，不变速、不变调、不更改系统音量。最终 PCM peak 9,284、RMS 约 1,906，无削波；22,400 B，SHA-256 `6c22b187fb2f127fbfeb99af6d351c85b1ea08a5e218e738c42194b6353e444d`。

## 杰尼龟来源

- [plumbingsoon — All Japanese Voices](https://gamebanana.com/sounds/67926)，[发布者元数据](https://gamebanana.com/apiv11/Sound/67926/ProfilePage)，[归档](https://gamebanana.com/dl/1651373)。发布者明确标注为 Japanese 游戏角色语音；不把游戏内角色配音称为动画剧集录音。
- 归档 `all_japanese_voices.7z`：46,876,330 B，SHA-256 `4cb4e11c4d366bf4d25f291349243632fa84bdce17c478ce67682cd243f3efd5`。
- 原始库 `All Japanese Voices/sound/bank/fighter_voice/vc_pzenigame_c00.nus3audio`；选用入场角色 cue `vc_pzenigame_change_appear`，而非伤害音效。完整 35,200 samples／48 kHz mono，共 0.733333 秒，无裁切、变速或变调；导出 WAV SHA-256 `d9a522c7343d26635d3162cb1274657b4fe8460bc4342fd50c5ce44a31d837bd`。
- 按既有 Nintendo DSP ADPCM 解码器保留原始 sample count 与采样率，再由同一浏览器转换器生成 16 kHz mono PCM。候选库尾部 knockout cue 的采样率是 22,050 Hz，其余 48 kHz；未将其强行重解释为 48 kHz。

## 可达鸭来源

- [Netflix Japan 原发布](https://www.tiktok.com/@netflixjapan/video/7545024487012584734)，verified `@netflixjapan`，《宝可梦礼宾部》可达鸭场景集。公开原声音轨 37.9298 秒、607,132 B，SHA-256 `4a519382940a5236ffaa87abe42f7bfc782c3abbdc27b1626c772f7d04683a2d`。
- 采用原音轨 5.05–5.95 秒的角色短发声，平台短发声字幕窗口与波形用于定位，不将 ASR 的 `Uh` 转写认定为日语台词。截取 WAV 为 44.1 kHz mono，SHA-256 `e10a9c630f6a5278dc67d856ee15cc37c9410eb8f61ed9f6eff22be9a4409126`；派生 PCM 28,800 B、0.9 秒，SHA-256 `bf200af2edfdd099cc2311b88f6c3319da8c2f17e2e31fe7ad9425acf10e9d68`。
- 日语原版的角色关联由[声优事务所第一方履历](https://aksent.co.jp/profile/kousaka_hiroshi/)补强：高坂宙列有 `ポケモンコンシェルジュ（コダック）`。不将其误归为 TV 动画的爱河里花子，也不声称此段台词在念角色名字。

## 耿鬼来源与用户选择

- [ABSOLPLAYZ — Gengar Voice Clip 1](https://tuna.voicemod.net/sound/4fa355cf-5214-4ec3-a9c0-b69603ef6603)，[公开 MP3](https://us-tuna-sounds-files.voicemod.net/4fa355cf-5214-4ec3-a9c0-b69603ef6603-1741125781466.mp3)。22,656 B，SHA-256 `d01595965a649b01c051aeaee617771a88e2c139d62a6efc3747b15fbca18e74`。
- 原作者仅描述为 `Gengar`，站点 AudioObject 有 `inLanguage: en`，没有动画集数、原配音来源或日语证明。候选与三条官方耿鬼短片音轨的波形相关性均低于 0.07，不能据此建立原片对应关系。
- 本轮已将上述未核实语种的限制明确告知用户并提供实际 MP3 试听；用户选择「接受这条候选，以试听效果为准」。据此接入该条，清单保留语种未核实说明，不登记为已核实日语原声。
- 完整保留约 1.416 秒，PCM 45,312 B，SHA-256 `fc0a2748c0205dcf5ee01906d73ffe00b3f9186183d9b0cc49e57c08e82e5dc5`。

## 最终资源与守卫

| 角色 | 主录音 PCM | 时长 |
|---|---:|---:|
| 妙蛙种子 | 22,400 B | 0.700 秒 |
| 杰尼龟 | 23,466 B | 约 0.733 秒 |
| 可达鸭 | 28,800 B | 0.900 秒 |
| 耿鬼 | 45,312 B | 约 1.416 秒 |

八只共十条录音合计 **367,866 B（约 359.2 KiB）**，比本轮输入基线增加 7,844 B；低于 384 KiB 上限 25,350 B。每条均为非空 16 kHz mono PCM、最长三秒以内。生成资源总量 900,060 B，仍为 229 张唯一图像、436 帧；与本轮开始保存的生成清单比较，仅 `cry_1.inc`、`cry_7.inc`、`cry_54.inc`、`cry_94.inc` 四个 artifact 的 hash 改变。其余六条声音、图像、C++ 描述、角色几何和时序保持一致。

删除八个已无引用的 `source/*-latest.*` 旧音源。清单每条录音均标注 `character_voice`，并要求 `reviewed_character_voices_only`；转换器、生成器与只读校验器拒绝旧 PokeAPI 电子声绑定，负向回归验证即使只更改类型标记也不能通过。没有加入静音条目或电子声回退。

## 检查与执行边界

- 最终 `test_companion.py` 四项测试通过，覆盖资源与英文文案、完整 catalog 栈大小、旧电子声来源拒绝，以及真实模型轮换／中断／持久化／436 帧几何。
- 首次全仓检查受两项问题中断：新 ticket 使用非法 `active` 状态（已改正）；最后的 host 测试组发生 `ENOSPC`。不能把这次运行记为通过。为重跑，先验证本任务上一轮归档候选的 123 个 artifact hash，再仅删除其旧 build 下可重建的 238 个 `.o`／`.a`，共 1,239,197,752 B；候选、输入、源码与其他任务产物保留。
- 最终完整 `python3 scripts/check.py` 返回 0，末尾 `All host checks passed.`，其中 `firmware/test/host` 的 211 tests 通过、2 项按环境跳过；Markdown 首轮扫描 498 文件通过。日志中的预期补丁构建失败与重复 ZIP 条目输出来自负向测试，未导致用例失败。
- 单独只读 `verify_companions.py` 通过；离线浏览器转换出的十条 PCM 均与输入清单及实际文件逐字节一致，没有静音条目、缺失或无引用媒体。本地原始日志与资源对比保存在 `/private/tmp/espocket-remaining-character-voices-20261018/`。

本轮没有执行新的完整 ESP-IDF 链接构建、刷机或设备听感验收；不把旧候选身份与剩余分区空间当作本轮证据。耿鬼按用户试听决定接入，但仍不作为已核实日语素材。
