# Pokémon Companions 素材权利核查

日期：2026-10-18（Asia/Shanghai）。本记录响应用户在编写中英项目 README 时提出的「自建宝可梦表盘是否有法务风险」，保存本次仓库事实、上游条款和公开发行建议。它不改变产品行为，不删除素材，不建立发行授权，也不判定某一司法辖区下侵权已经成立。

## 核查结论

**存在实质性的版权与品牌使用风险，当前证据不足以把 Pokémon Companions 连同其媒体素材描述为可自由再发行或可商用的开源内容。** 表盘交互和转换工具由本项目实现，不代表其中的角色动画、游戏叫声及其派生产物为本项目原创或已获权利人许可。

已读取的 Pokémon 官方支持政策要求不要把 Pokémon 知识产权用于项目或与项目关联；PokeAPI 的图片、音频仓库分别明确把媒体版权归于 The Pokémon Company。两者附带的 CC0 声明受声明人自身拥有的权利和第三方权利限制，不能据此推导出 Pokémon 权利人已开放角色或游戏媒体的权利。[S1][S2][S3]

公开免费、注明来源、标注 fan project 或加入「不隶属官方」的声明，均不构成新的授权；非商业用途也不自动满足美国 fair use。具体例外、权利归属、适用法和执法结果仍需按实际发行地区与使用方式判断。[S1][S2][S3][S6]

## 已核实的仓库事实

| 项目 | 本次核查结果 | 本地证据 |
|---|---|---|
| 实际角色 | 妙蛙种子、小火龙、杰尼龟、皮卡丘、可达鸭、耿鬼、伊布、卡比兽，共 8 只 | [输入清单](../../../firmware/components/shell_circular/resources/companions/inputs.json) |
| 图片输入 | PokeAPI/sprites 的 Pokémon Black/White 正面动画 GIF，固定 commit `289e842364648ec0495ae4ba12f48d5cbfbf670b` | 同上；[原始素材核查](2026-10-17-pokemon-companion-assets.md) |
| 声音输入 | PokeAPI/cries 的 `latest` 游戏叫声，固定 commit `b3a9044bb839b5e3152aaa536c7b463a0fcf0140`；7 条实际为 Ogg，皮卡丘一条实际为 MP3 | 同上 |
| 仓库副本 | 原始 GIF、Ogg/MP3，以及 16 kHz stereo PCM 均纳入 `resources/companions/source/` | [转换说明](../../../firmware/components/shell_circular/resources/companions/README.md) |
| 派生产物 | GIF 转成 LVGL 图像 descriptor／数组，PCM 转成编译期数据，保存在 `src/companions_generated/` | [生成入口](../../../firmware/components/shell_circular/src/companions_generated/companion_assets.cpp) |
| 当前构建 | `companion_assets.cpp` 直接列入 Shell 的 `idf_component_register` 源文件，没有可据此声称默认发行包不含这些数据的许可隔离配置 | [CMakeLists.txt](../../../firmware/components/shell_circular/CMakeLists.txt) |
| 技术实现身份 | 自建 Shell 交互、最近邻缩放、重采样和格式转换，不改变图像／声音来自游戏素材这一来源事实 | [实施记录](2026-10-18-pokemon-companion-implementation.md) |

本次读取的上述输入、说明与来源记录中，未发现 Pokémon 权利人授予本项目复制、公开分发、改编或商用的许可证。这个发现仅描述已检查的仓库证据，不排除维护者另有尚未提供的书面授权。

## 已核实的一手来源

### S1：Pokémon 官方支持政策

- 页面：[Can I use Pokémon images or materials?](https://support.pokemon.com/hc/en-us/articles/360000634094-Can-I-use-Pok%C3%A9mon-images-or-materials)。
- 实际读取：[该文章的官方公开 JSON API](https://support.pokemon.com/api/v2/help_center/en-us/articles/360000634094.json)。HTML 页面本次返回 HTTP 403；同站官方 API 返回 HTTP 200，包含文章标题、正文与 `html_url`，不是二手转载。
- API 中 `edited_at` 为 `2023-04-14T21:10:56Z`，`updated_at` 为 `2026-01-30T18:36:58Z`。这两个元数据不解释为本项目获得了任何新授权。
- 正文原句：

> Unfortunately, we're not in a position to review requests to use the Pokémon intellectual property (including its characters, names, and designs). As a result, we ask that you not use it in or associate it with your project in any way.

这是权利方公开的使用政策，**不是允许非商业粉丝项目使用的条款**，也不是法院对本项目的侵权裁判。它同时说明通过普通支持渠道提交请求并不等于能够获得许可；本次未向 Pokémon 或其他第三方发送申请。

### S2：锁定版 PokeAPI/sprites

- [README](https://github.com/PokeAPI/sprites/blob/289e842364648ec0495ae4ba12f48d5cbfbf670b/README.md) 与 [LICENCE.txt](https://github.com/PokeAPI/sprites/blob/289e842364648ec0495ae4ba12f48d5cbfbf670b/LICENCE.txt) 均按本项目使用的 commit 读取。
- `LICENCE.txt` 第一行：`All image contents within are Copyright The Pokémon Company.`
- 随后声明仓库按 `CC0 1.0 Universal` 分发，但 CC0 正文限定声明人只能处置其自身拥有的权利；第 4(a) 条不放弃或许可商标／专利，第 4(b) 条不保证权利完整或不侵权，第 4(c) 条不负责清理他人权利或取得所需同意。

因此 README 可以准确写「PokeAPI 仓库带有 CC0 声明，同时注明底层图像版权属于 The Pokémon Company」，不能把它压缩成「Pokémon sprites: CC0，可自由商用」。本次没有取得该版权归属声明背后的授权链或权利人批准文件。

### S3：锁定版 PokeAPI/cries

- [README](https://github.com/PokeAPI/cries/blob/b3a9044bb839b5e3152aaa536c7b463a0fcf0140/README.md) 说明目录和 Pokémon ID 映射，并称声音下载自 Showdown、Veekun 与 The Sounds Resource。这是素材来源说明，不是那些站点有权代表 Pokémon 权利人发放许可的证明。
- 实际许可证文件名为 [LICENSE](https://github.com/PokeAPI/cries/blob/b3a9044bb839b5e3152aaa536c7b463a0fcf0140/LICENSE)，不是 `LICENCE.txt`；通过该 commit 的 Git tree 核实文件名并读取正文。
- `LICENSE` 第一行：`All audio files contents within are Copyright The Pokémon Company.`，之后同样附 `CC0 1.0 Universal` 及上述第三方权利、商标和不保证条款。

游戏叫声与图片应分别披露。不能因为声音时长不足一秒、被重采样、转换成 PCM 或写入 C++ 数组，就假定底层录音和角色声音相关权利消失。[S3][S7]

### S4：PokeAPI 官方网站的品牌说明

[PokeAPI v2 文档](https://pokeapi.co/docs/v2)与 [About](https://pokeapi.co/about) 的页面底部均明确：`Pokémon and Pokémon character names are trademarks of Nintendo.`

这说明 API 的公开可访问性与角色品牌权利分开。该页脚不是本项目取得商标许可的证据，也不能据此完成各国商标注册及全部角色／声音权利人的调查。

### S5：Pokémon Legal／Terms 正文的读取限制

- [Pokémon 官方 corporate 首页](https://corporate.pokemon.com/en-us/)可读取，其页脚链接指向 [Terms of Use](https://www.pokemon.com/us/terms-of-use/) 与 [Legal](https://www.pokemon.com/us/legal/)。
- 本次两个目标地址都返回 HTTP 200，但正文实际为 Incapsula `Request unsuccessful` 挑战页。不能把状态码视为已取得条款正文。
- 因此本记录**没有核实或引用这些 Terms 中关于站点素材、许可、用户内容或 fan art 的具体规定**。不把网络记忆中的条款或其他地区政策填补为已核实事实；这项未知不改变 S1、S2、S3 已直接建立的授权缺口。

### S6：美国版权局对 fair use 的说明

[U.S. Copyright Office Fair Use Index](https://www.copyright.gov/fair-use/)明确列出使用目的与性质、作品性质、使用数量与实质性、对潜在市场的影响四个因素，并说明：

> This does not mean, however, that all nonprofit education and noncommercial uses are fair and all commercial uses are not fair; instead, courts will balance the purpose and character of the use against the other factors below.

页面还说明创作性作品相较事实性作品更不容易支持 fair use，且不存在保证允许使用的固定字数、百分比或数量公式。页面建议对具体 fair use 问题寻求律师意见。

本项目把可辨识的完整角色待机动画和叫声用于日常陪伴装饰／互动。基于这一本地事实，不能仅凭「学习项目」「开源」「免费」就认定 fair use；这属于风险判断，并非对四因素作出司法结论。美国 fair use 资料只用于说明相关抗辩不能自动成立，不直接代替中国或其他发行地的法律分析。

### S7：美国版权局公布的复制／改编／分发权

[17 U.S.C. § 106](https://www.copyright.gov/title17/92chap1.html#106)列出版权人控制复制、创作派生作品、向公众分发等行为的专有权，并受同章列明的法定限制约束。[§ 101](https://www.copyright.gov/title17/92chap1.html#101)的派生作品定义包括作品被重新表达、转换或改编的形式。

这支持本记录的操作性判断：**转换为 RGB565／LVGL 数组、抽帧、重采样、缩放或改成另一文件扩展名，不会单独建立源素材的发行许可**。不需要先把每个转换文件法律上定性为独创的派生作品，才能识别复制和公开分发仍需处理的权利问题。

## 不同使用方式的风险判断

下表为结合仓库事实与上述来源的定性风险推断，不是已核实的诉讼概率、侵权结论或授权范围。

| 使用方式 | 风险与边界 | 建议 |
|---|---|---|
| 个人本地实验、只在自有设备使用 | 传播面相对小，但不因此自动取得授权；当地个人使用／研究例外及素材取得方式需独立判断 | 保持私有不等于许可；不把这一场景的判断推广到公开仓库或商业用途 |
| 公开源码，保留 GIF、原始叫声、PCM 或生成数组 | 下载者能够取得素材的复制件；转为源码数组仍保留可还原媒体，代码开源许可证不足以许可这些内容 | 先取得适合该分发方式的书面授权，或提供剔除原始及派生媒体的公开版本 |
| 免费固件镜像、在线刷机或公开下载包 | 镜像实际含媒体数据；免费只影响风险因素之一，不等于不存在复制／分发问题 | 在发布镜像前完成同样的授权或替换工作，并检查 Release、缓存和附属下载 |
| 随硬件销售、付费固件、订阅、赞助推广或以 Pokémon 角色吸引销售 | 商业用途、传播规模与品牌关联更突出；不能承诺「开源所以可以卖」 | 使用授权范围覆盖实际商业场景的素材；否则改用可授权原创角色／音效，并按销售地区取得专业意见 |

将 `Pokemon` 名称隐藏在界面、关闭默认选择、改成可选下载、加入「非官方」声明，均不会自动解决媒体本身的授权。非官方声明可以帮助表达关系，但无法补足版权或商标许可。[S1][S2][S3][S4]

## 可执行的后续选择

1. **保留 Pokémon 素材**：向具有相应权利的许可方取得可证明的书面授权，覆盖具体图片／声音、转换方式、源码和二进制分发、商业用途、发行地域与期限。不要把 PokeAPI 项目维护者、CDN 或普通支持客服视为当然有权许可的人。官方支持政策没有承诺会受理此类申请。[S1][S2][S3]
2. **公开发布更容易复用的版本**：保留通用陪伴状态机与资源转换机制，改用本项目原创或授权清晰的角色、动画、声音，并记录作者、来源、许可证与授权证据。简单重绘同一 Pokémon 角色、重新配制相同角色叫声或仅改名，不足以自动解决角色设计与品牌相关问题。
3. **发布前剔除未获许可的内容**：处理 `resources/companions/source/` 的 GIF、Ogg/MP3、PCM，`src/companions_generated/` 的对应图像／声音数据，以及包含这些内容的镜像、Release、安装包、截图和演示材料。**只把表盘设为默认关闭或从菜单隐藏，既不会从仓库移除素材，也不能证明二进制已移除数据。** 验证构建输入和实际产物，而不是仅看配置开关。
4. **核对可辨识的品牌与设计元素**：替换角色后，另外审查 Pokémon／角色名称、精灵球式图形、标志、项目宣传与页面视觉，避免对官方隶属或许可造成错误印象。是否涉及具体商标或外观权利，需按实际视觉、地区与用途判断；本次没有完成完整商标检索。
5. **处理既有公开副本**：若曾公开，另行盘点 Git 历史、fork、下载包、Release 与缓存。当前工作树删除不等于历史和已发行副本消失。本轮未删除资源、未修改表盘代码、未重写 Git 历史，也未执行下架或对外联系。

## 根目录 README 的准确表述范围

中英版本应传达同样的事实，英文优先不改变权利边界：

- 本项目并非 Pokémon 官方项目，未在已检查的仓库中找到 Pokémon 权利人许可；不能把免责声明描述为取得许可的方式。
- Pokémon Companions 当前使用来自 PokeAPI 的角色动画和游戏叫声；原始与派生资源随仓库保存，图像／声音数据也列入当前固件构建。
- PokeAPI 两个锁定仓库均附 CC0 声明，同时明确底层媒体归 The Pokémon Company；项目代码的许可证不授予第三方角色、声音或商标权利。
- 公开或商业发行应先取得适用授权，或替换／移除相关原始与派生媒体。不要写「非商业即可自由使用」，也不要暗示只有收费发行才有风险。
- 链接本记录和完整第三方清单，使用户可以审查固定来源与未解决的授权范围；README 不应以「全部开源」「全素材 MIT／Apache／CC0」概括整个仓库。

## 范围与未解决项

本次核查覆盖仓库中的 Pokémon Companions、锁定 PokeAPI 源和所列官方政策，没有完成全部素材作者／权利链、各国商标、任天堂或 Game Freak 等主体的具体权利分配调查。实际发行地区、发行模式、是否已对外发布及是否另有书面授权尚未由本次记录建立。若计划公开推广、售卖硬件或发布含媒体的固件，应由熟悉实际发行地法律的专业人士结合这些事实评估；本记录提供事实依据与技术处置范围。
