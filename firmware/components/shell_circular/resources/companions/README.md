# Pokemon Companions 资源

八只黑／白像素角色与录音的固定来源、顺序、帧时序及原始 SHA-256 保存在 [inputs.json](inputs.json)。全部十条声音均使用角色配音，不再绑定或保留原 `latest` 电子叫声。卡比兽和皮卡丘的摸摸／投喂各一条，其余角色共用各自的主录音。日语包来源与条目见[声音核查](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F031-chronos-dials-research%2F%22)，皮卡丘来源见[补查记录](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F031-chronos-dials-research%2F%22)，妙蛙种子、杰尼龟、可达鸭及耿鬼见[本轮替换记录](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F031-chronos-dials-research%2F%22)。耿鬼使用用户试听接受的候选，语种未核实；部分角色配音来自游戏语音库，不能称为动画剧集录音。原图片来源见[素材记录](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F031-chronos-dials-research%2F%22)。这不是包含原生投喂、开心或睡眠动作的素材包；额外动作由 Shell 位移和叠层生成。

输入保留原始 GIF、原始叫声与派生 PCM。schema 2 明确要求 mono、16 kHz；PCM 使用浏览器 `decodeAudioData` 解码，`OfflineAudioContext` 重采样为单声道，限制浮点幅度后乘以 16000 并四舍五入为 signed 16 bit little-endian。每条最多三秒，全部录音合计最多 384 KiB；不加速或裁断长叫声，不运行设备 Ogg/MP3 解码器，不写入 LittleFS。单声道通过 Audio Owner 既有声道转换适配设备输出，不在 Shell 展开整段 stereo 副本。

`voice_policy: reviewed_character_voices_only` 要求每条录音记录 `cry_kind: character_voice`、来源和语言证据；转换器与只读校验器拒绝旧电子叫声来源。`cry_gain`／`feed_cry_gain` 默认 1，只能使用经审查的有限正值且不超过 8；转换时若增益会造成削波则失败。当前仅妙蛙种子的低音量源使用 6 倍离线增益，不修改系统音量。八只十条 PCM 合计 367,866 B，约 359.2 KiB。

可选的 `feed_cry_path`／`feed_pcm_path` 与对应 SHA-256 指定独立投喂录音；未指定时复用主录音。转换与校验同时覆盖主录音和投喂录音，生成器报告独立的 `audio_bytes`；源 WAV 不直接嵌入固件。

需要重新派生 PCM 时，安装 Playwright 并提供 Chrome，运行[离线转换脚本](../../../../../scripts/firmware/watchfaces/convert_companion_cries.cjs)：

```sh
node scripts/firmware/watchfaces/convert_companion_cries.cjs /tmp/espocket-companion-pcm-new
```

输出目录必须尚不存在；脚本不下载素材、不覆盖已纳入的 PCM，只报告派生大小、hash 和是否匹配。浏览器版本可能影响重采样舍入，更新输入时必须审查派生文件并更新清单，再生成资源。

安装 Pillow 后在根目录重新生成编译期资源：

```sh
python3 scripts/firmware/watchfaces/companions.py
```

编译器逐帧合成 GIF disposal 后的完整图像、保留原时序，以 RGB565 颜色及独立 alpha 转为 LVGL 原生索引调色板，并去重相同帧。资源直接编译进只读 Flash；一次只绑定当前精灵的当前帧。源图按最近邻整数倍展示，原始 436 帧与最大 12px 上移均须通过圆形边界检查。

精灵节点显式使用 `imageProps.antialias: false`。锁定 GUI Interface／GUI LVGL 的采样补丁负责解析并保持这一设置，source 与 layout 更新不能把它改回平滑插值；其他图像默认沿用原行为。当前数据大小、验证结果及设备边界见[实施记录](https://github.com/JiyuShao/ESPocket-Private/issues?q=is%3Aissue%20%22.scratch%2F031-chronos-dials-research%2F%22)。

固件配置和 host 检查通过标准库验证器核对输入／产物 hash、最多 8 只角色、512 个唯一图像和 1.5 MiB 存储预算。生成资源不能手改；变更后重新生成并复核布局与实际设备资源。预算不包含 GUI 注册元数据、LVGL 绘制临时内存或 Audio Owner 的已有解码工作区，不能替代整机验收。
