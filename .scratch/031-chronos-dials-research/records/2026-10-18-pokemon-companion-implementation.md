# 八精灵陪伴 Watch Face 实施记录

日期：2026-10-18。用户已授权实施认可的演示，并要求表盘内中文换为英文；本记录对应 [11 实施票](../issues/11-pokemon-companion-implementation.md)。完整镜像及真机验收独立，不沿用浏览器演示结论。

## 实现

- 同一 `pokemon_companions` 表盘按稳定 ID `1 → 4 → 7 → 25 → 54 → 94 → 133 → 143` 循环，分别为 Bulbasaur、Charmander、Squirtle、Pikachu、Psyduck、Gengar、Eevee、Snorlax。选择器显示 `Pokemon Companions`，正常表盘隐藏角色名称；日期、星期、未知占位、陪伴日及提示使用英文。
- 精灵摸摸、球扣投喂只在有效 Release 提交，不新增横滑手势。系统滑动仍进入 Cards／Launcher／Quick Settings；600ms 长按、选择器与 PWR 优先。同一短回应期间轻点消费且不排队。
- 仅 System 成功提交 Display State 后通知息屏边沿；背光失败／输入撤销失败／重复 Off 不推进。真实 Off 静默推进一只；唤醒只入场，持续亮屏 30 分钟出场 240ms、入场 320ms。指针、回应、选择器和覆盖延后一次，息屏清除到点；不累计多次补播。
- 复用 Shell 已有 50ms Owner tick，不建独立任务／timer。动画不报告用户活动，不延长熄屏期限。未知时间、夜间 22:00–07:00 和低电量使用静帧及安静交互；低电量阈值为低于 20%，恢复至少 25%。
- Storage 的 `espocket/pet_v1` 保存当前角色稳定 ID，以及每只精灵首次有效互动 UTC 和已展示最大陪伴日。首次有效互动后每完整 24 小时形成新跨度；回拨不重复庆祝。保存失败显示一次 `Not saved`，每 5 秒重试，成功清除失败状态；动作进度和声音不持久化。
- `PcmEffect` 通过现有 Audio Owner 原子空闲准入播放 Flash PCM，尊重系统静音／音量；忙、静音未知、服务或分配失败直接跳过，不补播。callback 不持有 Shell；中断仅清理自己的 source，不停止其他音源。

实现入口为 [Shell 适配](../../../firmware/components/shell_circular/src/shell_companion.cpp)、[纯状态模型](../../../firmware/components/shell_circular/src/companion.cpp)和[PCM 适配](../../../firmware/components/espocket_app_effects/src/pcm_effect.cpp)。资源再生成见[素材 README](../../../firmware/components/shell_circular/resources/companions/README.md)。

## 来源与资源

原始八只 GIF、原始叫声和派生 PCM 均纳入输入，固定 commit／SHA-256／帧时序见 [inputs.json](../../../firmware/components/shell_circular/resources/companions/inputs.json)，来源及权利边界见[素材调研](2026-10-17-pokemon-companion-assets.md)。保留原始 436 帧时序，去重为 229 个 LVGL 原生图像；生成图像与 PCM 数据合计 937,870 bytes（约 0.894 MiB），其中 PCM 为 405,676 bytes。原始／派生输入文件共 707,814 bytes，不在运行时另读入文件系统。

最多 8 角色、512 唯一图像和 1.5 MiB 数据预算由配置期及 host 标准库验证器检查；编译器和输入／产物 hash 固定。图像不预加载，直接引用只读 Flash descriptor；其他角色不在后台解码。数字和球背景以 466px 画布生成，角色整数放大，脚底 y=172、球扣顶部 y=185。

锁定 GUI Interface 0.8.2 与 GUI LVGL 0.8.5 维护逐图 `antialias` 补丁，像素角色显式 false，其余默认 true。补丁准确应用及源码 hash 继续走仓库既有流程，不修改原始 managed_components。

937,870 bytes 仅为生成数据量，不是链接后 App 增量，也不包含资源注册元数据、LVGL 缓存／绘制临时内存或 Audio Owner 的工作区。不能据此推定启动 RAM、Wi-Fi、音频或分区已验收。

## 验证

专项 host 检查已覆盖生产状态代码、全部角色／436 帧时序、摸摸／投喂路径与中央安全区，定时／息屏竞争、重复 Off、长时间息屏、按住／短回应／选择器延后、昼夜／电量、独立陪伴日／时钟回拨／保存恢复。

生产 Shell fixture 覆盖点击两入口、跨目标与移回取消、Card 横滑、长按消费原 Release、选择器冻结、英文未知占位、Storage 失败／5 秒重试、角色与陪伴恢复、关闭清理。真实 System 的 Display 方法覆盖硬件／输入失败和成功提交；真实 PCM 方法覆盖原子空闲、借用寿命、尾部时长、超时、部分失败、迟到回调与其他音源接管。

离线叫声转换脚本重新生成八条 PCM，八条 SHA-256 均与纳入文件一致。按下反馈不提交互动，只有 Release 后允许摸摸／投喂、声音和陪伴记录；每日新跨度增加第二颗爱心。

真实产品 GUI parser 已解析合并静态表盘后的完整 Shell 文档；采样字段类型／默认兼容、Backend source／尺寸／布局更新保持最近邻的回归通过。首次 parser 验证发现 viewTemplate 根节点不能含 `id`，已修正并复验。

首次全仓检查发现精灵模板的局部颜色违反现有主题契约，已改为两套产品主题共用的 `watchPet` 颜色组及命名样式，主题回归通过。同期 Launcher 工作的测试和文档中间状态也曾使首轮检查失败；最终结果以当前工作区复验为准。

运行 `python3 scripts/check.py` 完成全仓验证：各组件、Native／Runtime App 和通用 host suites 均通过，Shell 为 32 tests，通用 host 为 203 tests。通用 host 中既有两项 LittleFS migration／builtin update 检查因当前 Python 无 `littlefs-python` 按条件跳过，不作为本功能设备存储通过证据。

完整命令启动时，正在并行新增的 034 Launcher record 尚未被链接，因而该轮命令最后仅报告 `Failed: Markdown`；该链接完成后单独运行 `python3 scripts/docs/check.py --markdown` 通过（439 Markdown files）。本功能引入的主题与模板问题均已修正并通过上述最终 host suites，不重跑无关的已通过 suites。`git diff --check` 通过。

## 未验证边界

本轮未运行 ESP-IDF 完整构建、刷写或真机测试。新固件的 Flash 分区余量、资源注册后的内部 RAM／PSRAM、Wi-Fi 并存、实际帧率、物理触摸、息屏恢复和主观音量仍需绑定新候选独立验收。已有静态表盘镜像和浏览器演示不作为本功能设备通过证据。
