# 已试听日语精灵语音集成

日期：2026-10-18。工作范围由 [15 — 集成已试听的日语精灵语音](../issues/15-japanese-companion-audio.md)持有。用户已试听伊布、小火龙候选与两条卡比兽录音，授权集成并要求注意体积；随后试听皮卡丘 A／B 并确认「两个可以都要吗」，追加为摸摸 A、投喂 B。耿鬼仍缺可用日语独立音频，继续保留原有游戏叫声。

## 输入与播放映射

前三只输入来自明确标注日语的 Smash Ultimate 语音模组包，属于游戏角色语音，未证明是动画剧集中的独立录音。发布者、原始归属、下载摘要、NUS3AUDIO 条目与试听导出过程见[整理包核查](2026-10-18-pokemon-japanese-packs.md)。皮卡丘来自 Melee 原声模组，发布者未标 Japanese；角色声优关联、来源与试听边界见[补查记录](2026-10-18-pikachu-gengar-japanese-voices.md)，输入清单如实记录其来源及用户试听确认。源 WAV、派生 PCM 的 SHA-256 与来源元数据固定在 [inputs.json](../../../firmware/components/shell_circular/resources/companions/inputs.json)，生成文件由 manifest 追踪。

| 角色 | 互动 | 原音库条目 | 时长 | 16 kHz mono PCM |
|---|---|---|---:|---:|
| 小火龙候选／4 | 摸摸、投喂 | `se_stage_poke_yamabuki_charm_in` | 0.552 秒 | 17,664 B |
| 伊布／133 | 摸摸、投喂 | `se_pokemon_eievui_vc` | 0.747 秒 | 23,890 B |
| 卡比兽／143 | 摸摸 | `se_pokemon_kabigon_up` | 2.622 秒 | 83,896 B |
| 卡比兽／143 | 投喂 | `se_pokemon_kabugon_down` | 2.153 秒 | 68,894 B |
| 皮卡丘／25 | 摸摸 A | `vc_pikachu_001` | 0.712 秒 | 22,772 B |
| 皮卡丘／25 | 投喂 B | `vc_pikachu_appeal03` | 0.962 秒 | 30,772 B |

妙蛙种子、杰尼龟、可达鸭、耿鬼继续使用原有游戏叫声，只改存储声道。四只派生 PCM 与旧 stereo PCM 的逐帧下混结果完全一致，采样数相同、最大 signed 16-bit 差值为 0。没有将它们登记为日语替换成果。初轮还包括皮卡丘的同等对比，随后按用户选择替换为上述两条原声。

## 体积与生命周期

| 项目 | 修改前 | 修改后 | 变化 |
|---|---:|---:|---:|
| PCM 数量 | 8 条 | 10 条 | 卡比兽、皮卡丘各增加一条投喂录音 |
| 全部 PCM | 405,676 B | 360,022 B | 减少 45,654 B，约 44.58 KiB／11.25% |
| 精灵存储资源总量 | 937,870 B | 892,216 B | 减少 45,654 B |
| 唯一像素图像 | 229 | 229 | 全部图像字节保持一致 |

统一采用 signed 16-bit little-endian、16 kHz mono。保留完整长度与原速度、音高，沿用既有浮点幅度乘以 16000 的播放增益；源 WAV 不进入 firmware 镜像。每条最多 48,000 samples／96,000 B／三秒，全部 PCM 上限 384 KiB；资源仍直接位于只读 Flash。

`PcmEffect` 借用不可变 Flash，通过真实 Audio Owner 的原子空闲准入与既有 feeder 声道转换输出；不新增播放线程或整段 PCM RAM 副本。stream queue 的字节准入上限取本条 PCM 实际大小。缺失完成通知的清理时限由固定两秒改为本条时长加一秒，正常播放在缓冲释放且名义时长结束后留 100ms 尾部，允许声音晚于视觉动作结束。静音未知、静音、占用、服务失败或分配失败仍跳过声音；夜间、低电量、选择器、离开和息屏保留原有无声／关闭语义。

## 验证

- 定向音效测试执行实际 `PcmEffect`，覆盖 mono、奇数采样数、空／超长拒绝、三秒上限、2.625 秒录音不被旧两秒期限关闭、缺失完成通知、迟到回调、忙／静音和失败清理。
- 精灵测试编译实际生成 catalog，覆盖摸摸主录音、卡比兽和皮卡丘独立投喂录音、其余角色投喂回退，校验全部原始／生成资源与 436 帧布局。
- 生成前后逐文件比较：229 个图像、geometry 与帧时序保持一致；只修改音频数组、catalog 和对应 manifest。

首轮 `python3 scripts/check.py` 通过：22 组 unittest 共 349 tests，其中 3 skipped；另外通过 Markdown 与 lifecycle parser 检查。追加皮卡丘后重新运行全仓检查，共运行 351 tests、3 skipped；音效 2 tests 和 Shell 36 tests 均通过，覆盖本批声音与精灵 catalog／交互资源。

第二次全仓命令返回失败，保留以下原始结果与定向补跑证据：

| 原始失败 | 原因与边界 | 后续验证 |
|---|---|---|
| HID board endpoint 编译 | clang 临时对象写入时本机 `ENOSPC` | 空间恢复后补跑整个 HID 组，7 tests 通过 |
| Solar System app fixture 编译 | 并行修改时测试 fake 缺少 `icon_id`、`icon_path`、`resource_dir` | 该并行 fake 更新后补跑整个 Solar System 组，8 tests 通过 |
| Shell 文档的 GUI parser 检查 | `inline asset #10` 是 Launcher item，当时含不符合 parser 规则的直接图像资源 ID | 当前 Launcher 图像使用 `${image.<id>}` 引用后，补跑实际 GUI parser 全模块，6 tests 通过，包含完整生成表盘的合并文档 |

本任务没有修改这些并行 Launcher／Solar System 实现。失败项均取得后续通过证据；不把第二次全仓命令描述为全程干净通过。最终 Markdown 检查与 `git diff --check` 通过。

本次未刷写设备，新声音的真实面板听感、mono 输出与完整长句仍需独立真机验收。

## 构建范围

使用已通过音效生命周期验收的 `31b4268b1` 对应 v9 冻结源码，加上显式列出的本次音频源码、资源、生成器和验证器变更，在独立工作区构建；并行 Settings／Launcher 工作不包含在此候选中。冻结输入与 overlay 文件 SHA-256、本地构建日志及大小数据保存在 `build/japanese-companion-audio-20261018/`，不把当前整个脏工作区描述为该候选的输入。

首轮三只资源的完整编译、链接及分区检查成功，App 为 14,484,880 B；随后复制 426,100,940 B ELF 归档时遇到本机 `ENOSPC`，当时已复制的无效 ELF 为 159,383,552 B。这是主机候选归档失败，不是固件超分区。保存失败日志、初轮 input snapshot、已链接 App 与 SHA-256 后，仅删除本任务不完整 ELF 副本及可重建的初轮 ELF；没有删除其他任务的候选或缓存。

用户随后确认两条皮卡丘，工作区显式更新这批输入并重算 fingerprint，保留初轮 snapshot 与不完整归档。复用已有编译缓存重新构建完整镜像；最终归档采用独立 APFS copy-on-write clone，并逐项验证 SHA-256，避免再次复制大型 ELF 占满磁盘。

## 最终候选

完整固件构建、锁文件与 patch 来源、音频／存储／HID／性能配置、glyph、输入 fingerprint 和 App 分区检查通过。最终归档位于 `/private/tmp/espocket-japanese-voices-build-20261018/candidate/`，`deployed: false`，`physical_validation: false`。

| 项目 | 结果 |
|---|---|
| 镜像 identity | `5cacb26b1` |
| ELF SHA-256 | `5cacb26b11bee9e16e0b14f237ca22478acd712667aad61f69300e13c4e5179d` |
| App 文件 SHA-256 | `9e2b8d5f9ce8858b1a14f458299401621d3947473bd0f6c92eacb61d28f32c10` |
| 输入 fingerprint | `0e22a62762d1949e0fa1841dfaaf07945e27c190e17d1d944b3b10511d4476ed` |
| 旧 App／`31b4268b1` | 14,555,248 B |
| 新 App | 14,508,800 B，减少 46,448 B |
| App 分区 | 14,680,064 B |
| 剩余分区空间 | 171,264 B，167.25 KiB |

41 项本轮 overlay 文件与当前工作区对应文件逐项 SHA-256 一致；使用 accepted v9 产品基线，不包含并行 Settings／Launcher 改版。新的 App 文件与 ELF SHA 不相同，identity 取 App descriptor 中的 ELF SHA 前九位，未将文件摘要误作运行身份。
