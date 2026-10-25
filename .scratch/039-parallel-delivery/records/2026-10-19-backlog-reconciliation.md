# 2026-10-19 — 旧任务核销与依赖整理

## 输入与范围

用户先要求核对旧任务是否已经完成，随后明确“可以，先帮我处理一波”。本轮据此整理原 Matt Spec／ticket；不执行业务开发、完整固件构建、部署或真机验收，也不选择首批业务票。

源码基线为 `f9546491e2f932138e43126d3109a3c2f527b07f`，分支 `codex/mario-assistant-integration-20261019`；开始时工作区干净。本次只修改 `.scratch/`，原 ticket 继续持有当前状态和验收条件，本记录保存判定依据及迁移关系。历史失败、镜像身份、用户验收决定和未验证条件保留。

同日后续又调整定制模型、正式签名输入及状态／主题／语言范围，最新待办为 **48 张**，见末尾[状态、主题与语言范围收敛](#状态主题与语言范围收敛)；以下 52 张是首次核销快照，中间的 50 张是前次调整快照。

## 核销结果

| 原票 | 处理 | 依据／剩余条件归属 |
|---|---|---|
| [014/05 Card 样例与 API](../../014-app-navigation-card-contract/issues/05-card-samples-api-finalization.md) | `resolved` | 用户已接受样例交互；唯一余项 replacement／配置迁移已由已关闭的 014/03 补齐，本次两项定向 host 回归重新通过。014 全部五票完成，Spec 同步关闭。 |
| [019/13 构建与 Profiler 评估](../../019-system-shell-remediation/issues/13-evaluate-build-and-profiler-tools.md) | `resolved` | 五项研究条件已完成，已有锁定版本、clean／incremental 测量及采用／延后结论；不要求实际启用 ccache 或宣称 Profiler 设备开销通过。 |
| [017/03 旧 Launcher 箭头](../../017-theme-token-migration/issues/03-check-built-in-glyph-coverage.md) | `wontfix`，旧布局替代 | 六槽 Launcher 已无旧 U+F054 chevron；通用字形静态门槛保留，当前 Launcher 归 [035/02](../../035-035-product-settings-app/issues/02-unified-build-device-acceptance.md)。旧像素条件未勾选，不再安排旧布局验收。 |
| [019/03 Overlay 仲裁](../../019-system-shell-remediation/issues/03-arbitrate-overlay-input-and-deadlines.md) | `wontfix`，合并重复票 | 剩余两项竞争／停止安全与统一检查、构建、新增设备条件原文迁入 [024/01](../../024-shell-overlay-presentation/issues/01-overlay-presentation.md)，仍未勾选。 |
| [020/02 部署与替换](../../020-local-runtime-apps/issues/02-device-replacement.md) | `wontfix`，合并剩余听感 | 部署、保留迁移、卸载和重启发现已有证据；唯一余项完整语音回复听感原文迁入 [020/03](../../020-local-runtime-apps/issues/03-conversation-stutter-echo.md)，仍未勾选。 |

三张 `wontfix` 只表示原票不再单独执行，不等同其历史未完成条件通过。承接票继续开放；没有据此取消 Overlay 竞争、真实听感或当前 Launcher 验收。

## 共享工作与旧前置

- **启动响应统一归 023/04**：[019/04](../../019-system-shell-remediation/issues/04-add-loading-and-responsive-startup.md) 的 Owner 阻塞治理、慢 Native/Runtime／失败启动／输入竞争各三次的 PWR 250ms 条件，以及 [021/01](../../021-global-quick-settings/issues/01-global-pull-overlay.md) 的阶段内顶部下拉条件，原文迁入 [023/04](../../023-owner-seam-remediation/issues/04-phased-app-start.md)。两张消费者票通过具体依赖引用；Loading 动画／呈现和逐页面恢复／物理触摸仍各归原票。PWR 指标从短按已识别到 Watch Face，识别耗时另外记录，既有慢调用红灯不改判。
- **Runtime 已交付条件回填**：[005/10](../../005-m5-application-ecosystem/issues/10-reduce-runtime-startup-blocking.md) 回填四项：同机同包启动对照、ADR-0019 持久验证复用、Storage 修改保护及受控失效、启动与运行分测。证据来自[启动性能](../../005-m5-application-ecosystem/records/2026-10-05-runtime-startup-performance.md)、[运行延迟](../../005-m5-application-ecosystem/records/2026-10-05-runtime-timer-latency.md)及当前真实 wrapper／guard host 矩阵。完整包／导航门槛、失效设备矩阵、持续 FPS／可玩性保持未完成，不重新实施已交付缓存和队列优化。
- **生命周期与主题 fixture 已存在**：[019/02](../../019-system-shell-remediation/issues/02-complete-stop-and-normal-restart.md) 原票已记录 10-12 外部三轮协调入口，无需再造；[019/05](../../019-system-shell-remediation/issues/05-fallback-unavailable-saved-theme.md) 将旧“缺测试夹具”明确标为历史，复用[九模式 fixture](../../../firmware/test/device/fixtures/reliability/README.md)及现有 theme host 回归。完整分配点／GUI 锁／callback 竞争与设备视觉／重启仍未通过。
- **字体 backend 已有**：[019/09](../../019-system-shell-remediation/issues/09-design-language-and-font-support.md) 更新前置，复用 `product_fonts.cpp`、CJK 资产与 icon fallback；继续保留全产品翻译、动态字集、失败规则、预算及设备覆盖。Settings 当前保存后重启不等于即时切换。
- **真实非 GUI producer 已有**：[019/12](../../019-system-shell-remediation/issues/12-design-non-gui-display-sources.md) 复用 [028/12 Mario](../../028-badge-native-app-migration/issues/12-super-mario-nes.md) 的 named source／selection guard，不再等待“首个非 GUI App”。通用重叠 Overlay、源撤销／同名替换、Owner 停止与切换失败矩阵仍缺，游戏性能不归入本票。
- **目标唤醒词缺外部模型**：[020/04](../../020-local-runtime-apps/issues/04-chat-wake-hardware-reset.md) 改为 `needs-info`，余项是定制“啊灰啊灰”模型及兼容性／预算／识别验收。已有唤醒和实体 Reset 不重做；对外申请草稿仍未发送。

## 依赖修正

1. [005/03](../../005-m5-application-ecosystem/issues/03-enforce-core-package-trust.md) 移除下游 005/09 的职责引用造成的反向前置，保留 005/08 正式签名发行输入和实际设备矩阵。005/09 仍依赖统一 gate，不把基础实现存在当作上游整票完成。
2. [031/04](../../031-chronos-dials-research/issues/04-watchface-acceptance.md) 移除已完成的 02／03／07／10 构建前置，保留物理手指／面板、时间日期电量变化与故障 catalog 专用镜像证据；消除 04 与已关闭选择器／精简票的历史回指循环。
3. 019/04 不再依赖退出队列的 019/03；019 各活动设计票的仲裁链接统一转到 024/01。旧票列表和历史记录仍保留旧 Sequence，不重编号。

`wontfix` 在调度器中不视为已满足的实现依赖。整理后没有活动票通过 `Blocked by` 依赖本次三张 `wontfix` 票，没有活动票处于依赖环。余下 028/01↔02、036/01↔02 均是已关闭票间的历史回指，本轮不改动。

## 数量与剩余范围

全仓仍为 176 张 ticket，清理前待办 57 张，清理后待办 **52 张**。本记录的待办口径排除 `resolved`、`retrospective-resolved` 和已退出队列的 `wontfix`；不表示 52 张都可立即派发，实际就绪集合仍受依赖、授权与资源约束。

| 状态 | 清理前 | 清理后 |
|---|---:|---:|
| resolved | 106 | 108 |
| retrospective-resolved | 13 | 13 |
| wontfix | 0 | 3 |
| ready-for-agent | 27 | 25 |
| ready-for-human | 10 | 7 |
| needs-info | 15 | 15 |
| needs-triage | 5 | 5 |

仍有主要实现已经存在、但未完成全部验收的票；不批量关闭，也不将其剩余矩阵自动改成 PASS。正式签名输入、Assistant 抢占／恢复与 App capability、Store 稳定性、游戏与语音性能、Settings 长文案及 040 测试体系等真实缺口继续保留。039 的真实业务 production 候选和统一真机试运行尚未开始。

## 本轮验证

- `python3 -B firmware/components/espocket_system/test/test_card_replacement_rollback.py`：1 项通过，5.434 秒。
- `python3 -B -m unittest discover -s firmware/test/host -p test_runtime_package_admission.py`：1 项通过，5.604 秒；故意构造重复 member 的 fixture 输出 `Duplicate name` warning，测试通过。
- tracker 计数：176 张；108 resolved／13 retrospective-resolved／3 wontfix／52 待办。三张退出票无活动前置引用，005 与 031 的两处环已消除。
- `python3 scripts/docs/check.py --markdown`：533 份 Markdown 通过。
- `git diff --check`：通过。额外只读核对确认关闭票清单全勾选；两项 Overlay、一项听感、三项启动条件在承接票中按原文保持未完成；历史清单保留，改动全部位于 `.scratch/`。
- `python3 -B scripts/agents/run.py overview`：已刷新本地概览；当前执行授权仍仅为 039，该投影不扩展为全仓业务派发。全仓核销数量以本记录及原票为准。
- 本轮未运行完整固件构建或访问设备；当前没有业务领取、构建批次或设备预约。整理只保存于工作区，未新增 Git commit 或 push。

## 用户后续范围调整

首次核销后，用户明确：“‘啊灰啊灰’模型、正式签名发布输入帮我先作废吧，后面再说”。据此只调整当前范围，不执行固件修改、部署或外部申请。

- [020/04](../../020-local-runtime-apps/issues/04-chat-wake-hardware-reset.md) 的定制目标词余项取消，票转 `wontfix`；原五项已完成的唤醒／检查点／实体 Reset 条件保留，目标词未验收条件不勾选。未发送模型申请，不自动安排后续跟进。
- [005/08](../../005-m5-application-ecosystem/issues/08-publish-compatible-signed-package.md) 的真实发布者身份、生产签名材料与 Catalog 发布／更新路径取消，票转 `wontfix`；四项历史条件保持未勾选。未生成、索取或上传正式发布材料。
- 005/03、005/05 移除对已取消 005/08 的活动前置；技术包生命周期可使用已有固定 test-only 签名输入验证，候选须声明测试信任配置／数据边界。普通产品的签名规则、成员校验、事务／回滚和开发者模式例外继续有效，剩余设备条件保留，不据此声称正式发行通过。
- 020/05 移除对定制词的活动前置，使用现有已配置唤醒词，记录实际词与模型 identity；AEC／打断、静音自触发、麦克风／播放参考、连续语音及触摸条件保持未完成。
- 005、020、019 与 039 的当前范围／前置同步回填。恢复两项范围须由用户重新提出，再重开原票并重新核对输入，当前不排期。

本次后续调整后，全仓 176 张：108 resolved、13 retrospective-resolved、5 wontfix、25 ready-for-agent、7 ready-for-human、13 needs-info、5 needs-triage，待办 **50 张**。这里的状态数量不代表全部就绪或已授权业务执行。

本轮只做 tracker 文档调整。状态计数、无活动票依赖这两张 wontfix、历史未验收清单保留及活动依赖无环核对通过；`python3 scripts/docs/check.py --markdown` 检查 533 份 Markdown 通过，`git diff --check` 通过。本地概览已刷新，执行授权仍限于 039；未运行固件测试、构建或设备操作，改动尚未新增 commit／push。

## 状态、主题与语言范围收敛

用户进一步要求：“状态显示从简，主题不是已经有了吗，语言切换暂时不需要吧先英语就行”。本次调整当前产品契约与 Matt 范围，不启动业务开发或访问设备。首次核销只修改 `.scratch/`；本次另同步产品、架构和开发文档，避免旧范围被再次派发。

### 现有能力依据

- `firmware/components/espocket_system/src/system.cpp` 的 GUI 默认环境已为 `en`／`dark`；`init_product_theme` 注册 Light/Dark，`restore_product_theme` 恢复已保存主题并处理默认回退。
- `firmware/components/espocket_settings/src/i18n/language_theme.ipp` 的 `schedule_theme_switch` 已校验 Light/Dark、保存偏好，再通过 `show_restart_prompt` 提示立即或稍后重启。已有主题选择与保存／重启路径不应再列为全新待实现功能。
- `firmware/components/shell_circular/src/shell_document.cpp` 在文档初始化时读取主题颜色；这不等于所有运行中原生控件均会即时刷新。019/10 原票要求的是额外不重启增强，不能按已有主题能力勾选完成。
- `firmware/components/shell_circular/src/shell_status.cpp` 已有 Wi-Fi、SNTP 和 Device 读取／订阅及未知电量降级。保留这些真实 Owner 路径，后续只核对最小显示规则的缺口；本轮不将源码存在视为物理验收通过。

### 当前决定与票据

| 原票 | 当前处理 | 保留边界 |
|---|---|---|
| [019/06](../../019-system-shell-remediation/issues/06-design-status-validity-and-presentation.md) | 从 `needs-info` 转 `ready-for-agent`，状态显示从简 | 现有 Watch Face／Card／Quick Settings 显示基本 Wi-Fi、有效电量及有效时间；未知值降级，不展示旧电量，不新增详情、peek、age 标签或离线保时缓存。原扩展规则不再是设计 blocker；实施／构建／真机条件仍未勾选。 |
| [019/09](../../019-system-shell-remediation/issues/09-design-language-and-font-support.md) | `wontfix`，多语言增强暂不推进 | 当前交付按英语界面验收；保留已有语言资源、CJK 字体、icon fallback 和用户内容显示，不把英语界面理解为禁止中文聊天／SSID／文件名。原双语言矩阵不勾选。 |
| [019/10](../../019-system-shell-remediation/issues/10-design-live-theme-switching.md) | `wontfix`，额外即时主题刷新后置 | 沿用现有 Light/Dark 保存后重启生效；[017/02](../../017-theme-token-migration/issues/02-deploy-and-fix-default-control-colors.md) 最终颜色视觉验收与 [019/05](../../019-system-shell-remediation/issues/05-fallback-unavailable-saved-theme.md) 启动回退／重启门槛保留。原即时刷新矩阵不勾选。 |

Files 与 Expansion 不再依赖全产品多语言扩展；它们使用英语界面和既有字体，并继续验证代表动态内容／缺字降级、Overlay 仲裁、生命周期与各自物理条件。未删除已有 Settings 语言入口、字体或翻译文件，未写设备偏好；后续需要多语言或即时主题时重开原票。

本次调整后，全仓 176 张：108 resolved、13 retrospective-resolved、7 wontfix、26 ready-for-agent、7 ready-for-human、10 needs-info、5 needs-triage，待办 **48 张**。当前执行授权仍只含 039，不表示这些业务票均可自动开始。

本次验证：533 份 Markdown 检查通过；`git diff --check` 通过；tracker 计数、活动依赖无环、无活动前置依赖 wontfix，以及 019/06 无剩余设计 blocker 的断言通过。09／10 历史条件仍全部未勾选。未修改 firmware、图资产或设备状态，未运行固件构建／真机验收，改动尚未新增 commit／push。
