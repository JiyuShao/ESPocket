# 2026-10-18 — 黑白系统界面实施与统一验收

## 范围与实现

用户批准「重设计 Launcher 交互」会话中的黑白方案，并授权本会话实施。对应 [034/02](../issues/02-monochrome-system-ui.md)：Launcher 改为三列两行，每组六项，末页固定槽位，底部分页点击循环、横滑边界停留；Quick Settings 统一 Wi-Fi、静音、亮度滑条和设置入口；表盘选择缩小预览并保留名称及底部确认提示。底部状态反馈和 Loading 的位置不变。

系统控件使用黑白中性色；App 自有图标、表盘原图和语义警告色保留。开发者模式入口继续位于 Settings，设备保持开启；原型的 Assistant 备用入口尚无可用产品接入，本次不放置无效按钮。

遵守 ADR-0005 与 ADR-0020：Core committed projection、manifest identity、Owner 生命周期和 Release 提交不变。亮度 GUI 回调只写原子 intent，由现有 Shell Owner tick 合并提交，不在回调执行服务 IO。AudioPlayback 仅在 Quick Settings 打开时绑定，关闭及停止时释放；静音状态读取真实 Owner，失败不伪造写入成功。表盘复用原有资源和选择生命周期；初版曾加外层缩放，后续按原尺寸绘制契约修正，详见下文。不新增 timer 或线程。

## 来源与构建

首个黑白版本来源为 `/private/tmp/espocket-product-settings-source-v11-20261018`，隔离 workspace 为 `/private/tmp/espocket-product-settings-build-v5-20261018`，候选在其 `candidate/`。冻结基线保留已被用户听感确认的 Pokémon 音效修复；未合入并行会话尚未完成的新能力。下表是 v11 历史身份，后续修正独立记录，不覆盖历史验收。

| 项目 | 结果 |
|---|---|
| 镜像 identity | `61831bd6f` |
| App 字节 | 14,573,632 |
| App SHA-256 | `87ba612bb443d111aac574878f0e49b0e99465a4da55937a0f35d6b6aec943c4` |
| 输入指纹 | `036a878a7e693b2bab791e622e17ede7338936b8144b0c9e922e9d25168c85d2` |
| App 分区剩余 | 106,432 bytes |
| Settings 资源 | R4，与设备已迁移资源一致 |

完整 production 构建、registry lock、maintained patch、frozen inputs 及实际组件选择校验通过。只写 App `0x60000`，Flash hash 校验通过；LittleFS、NVS、models、bootloader 与分区表不重写。旧 v9 与中间 v10 候选独立归档，v10 未部署。

首轮 v11 link 与 host checks 遇到磁盘耗尽，原失败日志保留。清理仅限 Git-ignored、未使用的 `firmware/build/m6-normal` 内可重建 `.o/.obj/.a`：2,084 个文件、1,471,549,154 bytes；完整 hash receipt 保存在本地证据。不删除源码、ELF/bin/map、配置、候选或备份。腾出空间后完整构建成功。

## Host 验证

执行 `python3 scripts/check.py`：22 个 firmware 检查组、349 tests、3 skips，firmware 组全部通过；其中 Shell 36 tests 通过，覆盖生产 Quick Settings 的服务绑定、读取/写入失败、真实状态与亮度合并。该次统一命令最终退出 1，原因是并行会话编辑中的 Markdown 链接；随后独立 Markdown 检查 479 文件通过。不能将这次统一命令记作退出 0。

## 启动与 Quick Settings

本地原始证据位于 `build/monochrome-system-20261018/`。`boot-v11/report.json` 启动通过，Wi-Fi 连接并取得 IP，静态 RX buffer 为 10。started 阶段 internal free 36,723、largest 26,624 bytes，DMA free 28,935 bytes，PSRAM free 4,969,052、largest 4,456,448 bytes；这些是当时日志值，不是完整资源预算或 FPS 证明。

`quick-settings-69a23723-44d1-4dae-beee-df3fdba5fb32/` 通过静音 On/Off、亮度拖动和恢复、Wi-Fi Off/On 重连、Settings 入口和 Home。实际截图核对开关、图标和亮度条；最终亮度恢复 20%、Mute Off、Wi-Fi On/Connected。没有执行音效、聊天、音乐或 HID 输入。

## Launcher

`launcher-b80bfdca-242d-4d3a-98b3-080224499422/` 全部通过：三组实际帧和组号像素摘要确认分页点击、首尾边界、循环、双向横滑、Quick Settings 恢复原组、每组下拉 Home、重进第一组与短横拖不误点。三组截图人工核对，六宫格及分页没有遮挡或圆屏裁切；App 自有图标保留颜色。

## App 与表盘回归

验收执行中，最终结果待追加。首次 App 脚本的 Native/Runtime 示例均通过启动、Quick Settings、恢复和 Home；Store 启动后的 snapshot 返回 `invalid_state`，脚本严格 FAIL，保留日志，不将「Opened App Store」日志当作完整导航通过。后续观察时设备已自动息屏，截图同样因 `invalid_state` 失败；一次 PWR 实际仅唤醒到 Store Root，预期 Home 的辅助检查严格失败，不能当作 Home 成功。

八项 Native 接续测试中，BLE Remote、Brick、Bubble Wrap、Calculator、Gravity Maze、Orbit 全部通过。Pinball 已通过启动、两秒运行、Quick Settings 与恢复；后续 0.3 秒负向观察只收到一个快照，因 `insufficient observations` 严格停止，整体仍为 FAIL，未发生该项 Owner 不变量违例。辅助脚本将这段采样窗口改为 1 秒后独立复验；生产错误断言、固件输入期限和服务 deadline 不变。原失败继续保留，不能据此声明性能已修复或测得 FPS。

`native-apps-04590dfa-d587-42ff-b470-a2a98ea72d7f/` 的 Pinball、Water 全部通过，故八项 Native 均有完整启动、Quick Settings 恢复和 Home 证据。Native/Runtime 示例也在首个脚本中完整通过。各项记录的两秒 quiet window 内 QMI8658 reinitialization 为 0；不等于长时稳定性或真实帧率验证。

Store 的独立三秒启动观察仍因 `invalid_state` FAIL，日志显示 snapshot 请求时仍在加载各 App 的 metadata cache。`store-ready-6aeb0340-3811-416f-9ff4-4b81a111b4c6/` 随后从真实 Store Root 验证页面、截图、Quick Settings、恢复和 Home，全部通过；这是最终加载后的导航通过，不能替代启动时间或初期 snapshot 可用性的验收。两次启动失败与先前辅助检查失败均保留，未修改生产实现或错误断言，也未执行 Refresh、安装或联网写入。

首个表盘脚本 `switching-503df727-a904-4f8c-bb5b-da568dd7c522/` 验证移动长按取消、静止长按进入，并取得完整与缩放 Pokémon 实际帧；在首次 240ms 横滑时遇到 `Synthetic input tick failed: timeout`，整体严格 FAIL。设备仍响应 release 与 snapshot，无 panic 证据。这个失败不能归因为新布局，也不能宣称已修复。后续辅助脚本使用与已通过 Launcher 相同的 600ms 横滑独立验收，保留原失败；生产 deadline、资源错误与输入错误断言不变。

接续 `switching-0ff773db-4be4-43ed-994a-97b2710625a0/` 在开始横滑前的状态归一化遇到 `Synthetic PWR expired before Owner execution`；将归一化后的本地静默采集从 0.8 秒改为 2 秒后，`switching-f9fa5e34-78ea-4d7d-aa0c-39ce3d9721a1/` 通过归一化与完整帧采集，但在移动长按步骤再次 input tick timeout。两次仍为 FAIL，说明不能把减慢横滑或延迟 snapshot 当作修复。停止重复跑整套，转为不截图的最短输入探针；目前尚未证明是新 UI、旧产品行为、设备状态还是测试适配器的问题。

`input-probe-3f960594-f526-4dfa-8b64-3b8d3e21f09a/` 不截图的三轮移动长按全部通过；两次 snapshot 分别耗时 295.5、320.0ms。`selector-visual-cf2c34ab-ec73-4995-a532-5f6c9f5180a6/` 独立普通选择路径再次在首帧传输并唤醒后的首次横滑 input tick timeout，严格 FAIL，不能当作五张表盘通过。

## 预览原尺寸绘制修正

核查发现本次增加的 `dial_host` 整体 zoom 与既有表盘资源契约冲突：selector 已在构建时烘焙为 312px，外层再缩放会对实时子树增加绘制开销。不能仅凭这一发现就认定全部超时由它造成，但这个实现本身应修正。

扩展既有 selector 原尺寸回归到实际 Shell host，旧 GUI 的 `commonProps.zoom` 确实触发断言失败；移除后同一测试通过。改为 selector 原尺寸绘制并上移 24px，标题上移到 22px，维持名称与底部确认位置；完整表盘 host 回到 0px，不使用运行时缩放。无需改写原图、转换器、动态字段、资源格式或 decoder，也不引入中间帧缓冲。v12 只叠加 GUI、该渲染 translation unit 与此回归测试，重新冻结、构建与验收。

## 未验边界

本轮使用 USB 合成输入、设备真实 Owner snapshot 与渲染帧。实体触摸、PWR GPIO、面板颜色、真实 FPS、倾斜方向、功耗、语音回音/打断及听感没有重新验收。既有 Pokémon 音效听感确认继续有效。Weather 的 `invalid_state`、Settings 长文本和此前偶发合成输入失败保持历史观察，不能因新界面编译或导航通过称为已修复。代码未提交。
