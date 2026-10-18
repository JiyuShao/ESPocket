# 2026-10-18 — 精灵互动无声排查

任务由 [13 音效生命周期](../issues/13-companion-audio-service-lifetime.md)持有，来源为用户在统一部署后的真实无声反馈；此前静音验收保持其原范围。

## 真机复现

镜像 `755e7277b`，`sound-current-audio-normalized/` 实际帧显示 Mute Off、音量接近最大，SvcAudio 从 Storage 加载 false，不能归因于此前收尾留下的 Mute On。`audio-diagnosis-2c70ebd1-105c-46a2-be6d-bdfbba28792d/` 通过真实 Owner 输入触发三次间隔三秒的摸摸与一次投喂；实际为白天 11:22、电量 65%、正常皮卡丘表盘，用户明确确认完全无声。脚本 PASS 仅表示输入与 Owner 稳定，不等于音频成功。

## 生命周期回归

锁定版 ServiceManager 在首次 bind 时启动服务，最后 unbind 时停止；Settings 按自己的生命周期释放 `AudioPlayback`。原 `PcmEffect` 和 `ShortEffect` 在申请 `AudioDecoder0` 前先要求 `AudioPlayback::is_running()`，自身没有控制服务 binding。其他 App 释放最后的绑定后，音效在控制服务尚未运行时直接返回，无法加载并读取系统静音／音量。

在现有实际生产方法 host 测试中增加该场景，模拟真实 Owner 的 binding 启动及引用计数，测试控制服务停止后的首个及连续三次互动。命令 `python3 -m unittest discover -s firmware/components/espocket_app_effects/test -p 'test_*effect.py'`：旧生产代码两项均在新增播放断言 SIGABRT，日志 `build/product-settings-device-20261018/audio-lifecycle-red.log`；修正后两项通过，日志 `audio-lifecycle-green.log`。原有静音／未知、忙、部分失败、迟到回调与借用缓冲清理条件继续执行。

修正只在两个适配中增加本次音效持有的 `AudioPlayback` binding，先按已注册能力准入，再启动并读取真实控制状态；静音、未知与失败路径也清理 binding，解码流先释放，控制服务后释放。不改变系统音量、不绕过静音，不创建常驻服务、额外线程或第二套音频事实。

## 候选与后续验证

独立 v9 冻结来源 `/private/tmp/espocket-product-settings-source-v9-20261018`，只叠加两个适配的头文件、实现与生产测试六个文件；其余字节继承已部署 v8。旧 v8 候选及不可变输入移至 `/private/tmp/espocket-product-settings-build-v8-completed-20261018`，全部保留。45,416 个文件采用独立 APFS clone，输入 inventory 校验后刷新全部 product mtime 再复用编译缓存，避免此前 stale object 问题。输入指纹 `699606237e9717ee3a4cb1af82196eebb322f07d47435d7a151b5a289a66827e`。

初次本地准备脚本把旧来源路径错误替换成未创建的新来源，在复制前退出；修正后 stage 成功，保留失败日志。此次未改变上游 managed_components。

## 完整构建与部署

v9 `31b4268b1` 完整构建成功，App 14,555,248 bytes，SHA-256 `b877af020ce048626f8cd84d3db79f1537b3218b9449ae2c6e3ca20d49605b31`；14 MiB App 分区余量 124,816 bytes，相比 v8 增加 960 bytes。候选全部产物 hash、输入、锁定依赖、实际产品 Settings 来源和共享 GUI／主题字节核对通过。实际重新编译两个 effect 和 `shell_gesture.cpp`，没有继承旧的头文件对象缓存错误。

`python3 scripts/check.py` 退出 0：22 组、348 tests、3 skips，日志 `host-audio-v9.log`，汇总 `host-v9-result.json`。其中模拟 idf.py 失败输出属于原有负向测试，最终 All host checks passed。Markdown 独立检查通过，后续收尾修改后再次检查。

编译时空间偏紧，确认旧 `firmware/build/m6-reclaim` 没有打开的进程后，仅删除可重建的 `.obj`、`.o`、`.a` 2,085 项，共 1,471,567,998 bytes；逐项路径、大小和 SHA-256 先保存到 `host-old-object-cache-cleanup-v9.json`。保留 ELF、bin、map、源码、配置、所有候选和回滚文件。

仅写 App `0x60000`，Flash hash 校验通过，`flash-v9.json` 与 `deployment-identity-v9.json` 保存回执。没有写 LittleFS、NVS、models、bootloader 或分区表；Settings 资源仍为原 R4。`boot-v9-audio/` 启动、Wi-Fi/IP 与 RX 10 通过，started 时 internal free 36,987、largest 26,624 bytes，DMA free 29,199，PSRAM free 5,053,780、largest 4,456,448 bytes；这不是整机资源预算或音频压力验收。

## 真机 red／green 与静音对照

在实际旧 v8 的 30% 音量下，给同一辅助脚本加入控制服务加载次数断言：三次摸摸与一次投喂应各自冷启动 `AudioPlayback`。`audio-diagnosis-e7544da0-a40c-47ca-bf70-15d3171a8a0a/` 明确 FAIL，加载次数 0，错误为 Audio control not started for all four cold interactions。

新 v9 完成启动后，**没有先打开 Settings**，直接运行相同触发和断言：`audio-diagnosis-33ca00f9-e494-4bb1-b9fc-e2c09fa34db3/` PASS。四次均有从 Storage 读取 Mute false、Volume 30、AudioDecoder0 启动、Configuring PCM decoder、Audio feeder started successfully，播放器链路实际启动 4 次，没有 Failed to feed audio decoder stream data。每次音效结束后自己的解码、控制服务及 HAL 引用释放，重复互动不再依赖其他 App 存活。

`sound-v9-muted-comparison/` 实际帧确认 Mute 蓝色 On，然后 `audio-diagnosis-69be8d90-71ea-4eda-a3ef-efd1a48208cd/` PASS：四次实际加载 Mute true，PCM feeder 启动 **0** 次。修复没有绕过静音。`sound-v9-final-unmuted/` 再次通过真实开关恢复 Mute Off，实际帧确认音量保持 30%；最终非静音复跑另行记录。首次诊断时音量实际为 97%，本次明确调低到 30% 并由 Audio Owner 保存，不通过修改 PCM 或增益假装修复。

日志仍出现上游 `audio_playback_close` 在未建立 URL 播放管线时调用 GMF pipeline destroy 的 NULL Pointer 错误，以及 PCM 默认 parser／decoder 重注册提示；旧 v8 的 Settings 关闭日志同样存在该 NULL 管线错误。设备继续完成释放和后续四次播放，不能把这些日志称为新的无声根因，也不宣称底层关闭诊断已修复。此问题保留为上游清理观察，本次不修改上游组件。

用户已经确认旧镜像完全无声；已发起新镜像叫声的听感确认，目前尚未收到回复。PCM 链路实际启动和静音对照通过，不等于已经听到扬声器的实际声音。待回复前，13 的听感条件保持未勾选；不继承此前静音验收，也不把 035 的全部旧套件冒充为 v9 全量重验。

最终 `audio-diagnosis-d9f9ad89-432f-49c7-924e-42ee1bf1cfbe/` 通过严格对照，4 次控制加载、4 次 PCM feeder，确认从静音恢复后仍可反复启动。最终实际帧为正常精灵 Watch Face；串口进程已退出，Mute Off、音量 30%，亮度及其他用户设置未由本任务更改。`audio-acceptance-v9.json` 汇总原始日志计数与听感待确认状态；早期辅助脚本沿用静音模板的 `audio_playback_tested=false` 字段没有被伪改成听感通过，实际链路测试结果由这份独立汇总明确解释。

`acceptance-state.json` 已更新到 v9，旧 v8 汇总完整保存为 `acceptance-state-before-audio-v9.json`。v8 的系统、App、表盘旧套件不自动归入 v9；其布局、Weather 快照、偶发输入与物理／音频未验边界仍保留。最终 Markdown 与 `git diff --check` 通过，代码未提交。

## 用户听感确认与关闭

2026-10-18 用户对修复镜像自动执行的三次摸摸和一次投喂（30% 音量）明确回复：「听到了，声音正常」。实际扬声器叫声已有用户确认，13 的最后听感条件满足，票据关闭。此确认只覆盖本次宝可梦交互叫声，不扩大为全部角色逐一听感、语音回音／打断、全部游戏音效或长期音频压力验收。设备保持既有最终状态，没有再次访问 USB、改变设置或提交代码；本地音效与统一状态汇总同步解除该项 pending。
