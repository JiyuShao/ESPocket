# 2026-10-17 黑／白像素小精灵扩展素材核查

用户要求隐藏表盘顶部名称，并支持偶尔左右滑动更换小精灵。本记录只保存新增角色素材的来源与实测数据；交互要求由[宠物 Watch Face 产品设计](../../../docs/design/product/09-pet-watch-face.md)持有。本轮没有修改 firmware，也没有完成设备解码、播放或内存验收。

## 结论与范围

已核实妙蛙种子、小火龙、杰尼龟、皮卡丘、可达鸭、耿鬼、伊布、卡比兽这 8 种普通形态的同套黑／白正面像素动画，全部可读取；每种均取得 `latest` 与 `legacy` 两个叫声文件。保持现有 D 画风时，建议优先使用妙蛙种子、小火龙、杰尼龟、皮卡丘和伊布；可达鸭、耿鬼可作为风格不同的补充。该推荐是本次布局适配判断，不是上游的产品评级。

这些 GIF 只核实为**待机循环**，没有配套的原生喂食、睡觉、抚摸动作。叫声是游戏资源目录中的声音，不把它们标为已核实的中文／日文台词或任意角色配音；本轮没有逐条人工听辨。

卡比兽有 90 帧、9 秒循环、74,941 字节，明显大于本组其他 GIF。压缩媒体大小不等于解码 RAM、Flash 转换后大小或设备可支持的帧率；首版资源预算需另做构建与真机验收。

## 固定来源与核查方法

- 图片来自 [PokeAPI/sprites](https://github.com/PokeAPI/sprites/tree/289e842364648ec0495ae4ba12f48d5cbfbf670b)，固定 commit 为 `289e842364648ec0495ae4ba12f48d5cbfbf670b`；[README](https://github.com/PokeAPI/sprites/blob/289e842364648ec0495ae4ba12f48d5cbfbf670b/README.md) 描述其精灵图片目录。使用 `sprites/pokemon/versions/generation-v/black-white/animated/{id}.gif`，不混入异色、背面或不同世代的图。
- 声音来自 [PokeAPI/cries](https://github.com/PokeAPI/cries/tree/b3a9044bb839b5e3152aaa536c7b463a0fcf0140)，固定 commit 为 `b3a9044bb839b5e3152aaa536c7b463a0fcf0140`；[README](https://github.com/PokeAPI/cries/blob/b3a9044bb839b5e3152aaa536c7b463a0fcf0140/README.md) 定义 `latest`／`legacy` 目录和按图鉴 ID 命名的文件，说明来源包括 Showdown、Veekun 和 The Sounds Resource。
- 下表直链通过 jsDelivr 按 commit 镜像上述 GitHub 原文件，方便设计预览内嵌。镜像不另行提供宝可梦知识产权授权。
- 实际下载全部 8 个 GIF、16 个声音文件。Pillow 读取 GIF 的逻辑画布、所有帧、各帧 `duration` 与透明背景；循环长度为所有原始帧时长之和，不以统一演示帧率替代源 timing。
- Ogg Vorbis 读取 identification header 得到采样率／声道，以末页 granule position 除以采样率计算时长。皮卡丘 `latest/25.ogg` 实际为 MP3：以文件头核实格式，并将同一字节另存 `.mp3` 后用系统 `afinfo` 读取容器估算时长；不按扩展名推断编码。
- 临时目录为 `/private/tmp/espocket-pokemon-resources/`，含可重复读取的 `catalog.json`、下载文件和首帧 contact sheet；不将临时路径当作固件资源输入。

## 黑／白像素动画

所有文件均为透明 GIF 动画。逐帧 alpha 有效边界的并集均覆盖各自完整画布；不能通过逐帧重裁来改变精灵站位。下表整数缩放适配宽、高均不超过 150px 的上半区；脚底固定 y=172，具体几何检查见下一节。

| 图鉴 | 小精灵 | 画布 | 帧数 | 原循环 | GIF 字节 | 整数缩放建议 | 原文件 |
|---|---|---|---:|---:|---:|---|---|
| 1 | 妙蛙种子 Bulbasaur | 37×38 | 51 | 5,200ms | 19,484 | 3 倍，111×114 | [1.gif](https://cdn.jsdelivr.net/gh/PokeAPI/sprites@289e842364648ec0495ae4ba12f48d5cbfbf670b/sprites/pokemon/versions/generation-v/black-white/animated/1.gif) |
| 4 | 小火龙 Charmander | 41×42 | 55 | 5,600ms | 21,300 | 3 倍，123×126 | [4.gif](https://cdn.jsdelivr.net/gh/PokeAPI/sprites@289e842364648ec0495ae4ba12f48d5cbfbf670b/sprites/pokemon/versions/generation-v/black-white/animated/4.gif) |
| 7 | 杰尼龟 Squirtle | 39×43 | 30 | 3,500ms | 10,810 | 3 倍，117×129 | [7.gif](https://cdn.jsdelivr.net/gh/PokeAPI/sprites@289e842364648ec0495ae4ba12f48d5cbfbf670b/sprites/pokemon/versions/generation-v/black-white/animated/7.gif) |
| 25 | 皮卡丘 Pikachu | 50×46 | 58 | 6,000ms | 23,958 | 3 倍，150×138 | [25.gif](https://cdn.jsdelivr.net/gh/PokeAPI/sprites@289e842364648ec0495ae4ba12f48d5cbfbf670b/sprites/pokemon/versions/generation-v/black-white/animated/25.gif) |
| 54 | 可达鸭 Psyduck | 39×46 | 43 | 5,400ms | 9,253 | 3 倍，117×138 | [54.gif](https://cdn.jsdelivr.net/gh/PokeAPI/sprites@289e842364648ec0495ae4ba12f48d5cbfbf670b/sprites/pokemon/versions/generation-v/black-white/animated/54.gif) |
| 94 | 耿鬼 Gengar | 74×63 | 42 | 4,400ms | 24,933 | 2 倍，148×126 | [94.gif](https://cdn.jsdelivr.net/gh/PokeAPI/sprites@289e842364648ec0495ae4ba12f48d5cbfbf670b/sprites/pokemon/versions/generation-v/black-white/animated/94.gif) |
| 133 | 伊布 Eevee | 46×47 | 67 | 6,700ms | 29,310 | 3 倍，138×141 | [133.gif](https://cdn.jsdelivr.net/gh/PokeAPI/sprites@289e842364648ec0495ae4ba12f48d5cbfbf670b/sprites/pokemon/versions/generation-v/black-white/animated/133.gif) |
| 143 | 卡比兽 Snorlax | 74×75 | 90 | 9,000ms | 74,941 | 2 倍，148×150 | [143.gif](https://cdn.jsdelivr.net/gh/PokeAPI/sprites@289e842364648ec0495ae4ba12f48d5cbfbf670b/sprites/pokemon/versions/generation-v/black-white/animated/143.gif) |

伊布和卡比兽分别使用 3 倍、2 倍，与妙蛙种子保持最近邻整数缩放的风格。放大倍数按各自画布决定，不把妙蛙种子的 3 倍直接套给更大的角色。

8 个源 GIF 合计 213,989 字节。首帧对照图 `/private/tmp/espocket-pokemon-resources/pokemon-contact-sheet.png` 使用同底线、整数最近邻缩放，只用于查看体型和姿势，不是 466×466 表盘布局验收。

## 466 圆形显示区的素材几何核查

本次使用固定画布中心 (233,233)、半径 233 的圆形区域，缩放为 `floor(min(150/width,150/height))`，原点为 `left=floor(233-scaled_width/2)`、`top=172-scaled_height`。逐一读取全部 **436 帧**，对每个非透明源像素的放大矩形，检查其四角在静止和整体上移 12px 时是否位于圆内；与圆心的最远角仍位于圆内，代表该像素完整矩形未被裁切。

所有帧均通过，没有越界的非透明像素；最小圆边余量是卡比兽上移时的约 9.776px。由于所有角色图像矩形的脚底均为 y=172，距中央标志外圆顶部 y=185 至少 13px；向上位移进一步远离标志。此结果仅证明这组源图与指定位置／位移的几何，不代替爱心、树果轨迹、选择器缩放或实际设备的完整验收。

| 小精灵 | 缩放后 | 原点 (left,top) | 全帧／位移最小圆边余量 | 首帧嘴位置比例建议 (x,y) |
|---|---|---|---:|---|
| 妙蛙种子 | 111×114 | (177,58) | 43.915px | (0.32,0.72) |
| 小火龙 | 123×126 | (171,46) | 30.968px | (0.30,0.40) |
| 杰尼龟 | 117×129 | (174,43) | 29.334px | (0.35,0.45) |
| 皮卡丘 | 150×138 | (158,34) | 14.437px | (0.28,0.44) |
| 可达鸭 | 117×138 | (174,34) | 21.146px | (0.24,0.49) |
| 耿鬼 | 148×126 | (159,46) | 30.237px | (0.43,0.65) |
| 伊布 | 138×141 | (164,31) | 16.609px | (0.25,0.59) |
| 卡比兽 | 148×150 | (159,22) | 9.776px | (0.53,0.35) |

嘴位置来自首帧图的人工目测，原点为完整源画布左上角，比例分别以宽、高归一；它们是树果终点的设计建议，不是源文件携带的动作锚点，也未核实逐帧跟随嘴部的效果。检查脚本和详细结果保存在临时目录的 `check_geometry.py` 与 `geometry.json`。

## 现代叫声

除皮卡丘外，以下 `latest` 文件均为 **Ogg Vorbis、单声道、32,728Hz**。皮卡丘的文件名虽以 `.ogg` 结尾，实际是 **MP3、单声道、48,000Hz**；预览应声明 `audio/mpeg`，离线转换器也必须按真实格式处理。

| 小精灵 | 时长 | 原文件字节 | 真实格式 | 固定来源 |
|---|---:|---:|---|---|
| 妙蛙种子 | 938.65ms | 13,733 | Ogg Vorbis | [latest/1.ogg](https://cdn.jsdelivr.net/gh/PokeAPI/cries@b3a9044bb839b5e3152aaa536c7b463a0fcf0140/cries/pokemon/latest/1.ogg) |
| 小火龙 | 719.63ms | 11,257 | Ogg Vorbis | [latest/4.ogg](https://cdn.jsdelivr.net/gh/PokeAPI/cries@b3a9044bb839b5e3152aaa536c7b463a0fcf0140/cries/pokemon/latest/4.ogg) |
| 杰尼龟 | 876.07ms | 12,204 | Ogg Vorbis | [latest/7.ogg](https://cdn.jsdelivr.net/gh/PokeAPI/cries@b3a9044bb839b5e3152aaa536c7b463a0fcf0140/cries/pokemon/latest/7.ogg) |
| 皮卡丘 | 约 960ms（容器估算） | 7,080 | MP3 | [latest/25.ogg](https://cdn.jsdelivr.net/gh/PokeAPI/cries@b3a9044bb839b5e3152aaa536c7b463a0fcf0140/cries/pokemon/latest/25.ogg) |
| 可达鸭 | 844.78ms | 11,928 | Ogg Vorbis | [latest/54.ogg](https://cdn.jsdelivr.net/gh/PokeAPI/cries@b3a9044bb839b5e3152aaa536c7b463a0fcf0140/cries/pokemon/latest/54.ogg) |
| 耿鬼 | 844.78ms | 11,760 | Ogg Vorbis | [latest/94.ogg](https://cdn.jsdelivr.net/gh/PokeAPI/cries@b3a9044bb839b5e3152aaa536c7b463a0fcf0140/cries/pokemon/latest/94.ogg) |
| 伊布 | 782.20ms | 11,659 | Ogg Vorbis | [latest/133.ogg](https://cdn.jsdelivr.net/gh/PokeAPI/cries@b3a9044bb839b5e3152aaa536c7b463a0fcf0140/cries/pokemon/latest/133.ogg) |
| 卡比兽 | 406.75ms | 8,528 | Ogg Vorbis | [latest/143.ogg](https://cdn.jsdelivr.net/gh/PokeAPI/cries@b3a9044bb839b5e3152aaa536c7b463a0fcf0140/cries/pokemon/latest/143.ogg) |

8 条 `latest` 文件合计 88,149 字节。声音目录命名与像素图的游戏版本独立；选用黑／白像素图不要求默认同时选用 `latest`。

## 早期叫声备选

以下 `legacy` 均为 **Ogg Vorbis、单声道、10,512Hz**，8 条合计 42,912 字节。可在后续试听后选择同一组复古声音；本轮没有因为格式或文件更小而直接替换既有声音选择。

| 小精灵 | 时长 | 原文件字节 | 固定来源 |
|---|---:|---:|---|
| 妙蛙种子 | 778.54ms | 5,813 | [legacy/1.ogg](https://cdn.jsdelivr.net/gh/PokeAPI/cries@b3a9044bb839b5e3152aaa536c7b463a0fcf0140/cries/pokemon/legacy/1.ogg) |
| 小火龙 | 678.84ms | 5,588 | [legacy/4.ogg](https://cdn.jsdelivr.net/gh/PokeAPI/cries@b3a9044bb839b5e3152aaa536c7b463a0fcf0140/cries/pokemon/legacy/4.ogg) |
| 杰尼龟 | 679.22ms | 5,601 | [legacy/7.ogg](https://cdn.jsdelivr.net/gh/PokeAPI/cries@b3a9044bb839b5e3152aaa536c7b463a0fcf0140/cries/pokemon/legacy/7.ogg) |
| 皮卡丘 | 783.49ms | 6,020 | [legacy/25.ogg](https://cdn.jsdelivr.net/gh/PokeAPI/cries@b3a9044bb839b5e3152aaa536c7b463a0fcf0140/cries/pokemon/legacy/25.ogg) |
| 可达鸭 | 617.96ms | 5,294 | [legacy/54.ogg](https://cdn.jsdelivr.net/gh/PokeAPI/cries@b3a9044bb839b5e3152aaa536c7b463a0fcf0140/cries/pokemon/legacy/54.ogg) |
| 耿鬼 | 693.68ms | 5,529 | [legacy/94.ogg](https://cdn.jsdelivr.net/gh/PokeAPI/cries@b3a9044bb839b5e3152aaa536c7b463a0fcf0140/cries/pokemon/legacy/94.ogg) |
| 伊布 | 668.19ms | 5,256 | [legacy/133.ogg](https://cdn.jsdelivr.net/gh/PokeAPI/cries@b3a9044bb839b5e3152aaa536c7b463a0fcf0140/cries/pokemon/legacy/133.ogg) |
| 卡比兽 | 244.29ms | 3,811 | [legacy/143.ogg](https://cdn.jsdelivr.net/gh/PokeAPI/cries@b3a9044bb839b5e3152aaa536c7b463a0fcf0140/cries/pokemon/legacy/143.ogg) |

## 来源与使用边界

[Sprites LICENCE.txt](https://github.com/PokeAPI/sprites/blob/289e842364648ec0495ae4ba12f48d5cbfbf670b/LICENCE.txt) 明确写着 `All image contents within are Copyright The Pokémon Company.`，并附仓库 CC0 声明。该仓库声明与素材可公开访问不等于已取得宝可梦官方图像的发行或商用授权；声音的公开收录也不构成游戏声音权利人的商用授权。本记录保留来源事实，供后续资源选择使用，不增加本次设计调研的审批步骤。

未核实资源在当前 ESP32、LVGL 或 Audio Service 上直接解码的能力；后续需独立决定固件资源格式、抽帧／缓存策略、播放准入与预算。名字隐藏、左右滑动仲裁及切换持久化的具体语义应以产品设计与对应 ticket 为准。
