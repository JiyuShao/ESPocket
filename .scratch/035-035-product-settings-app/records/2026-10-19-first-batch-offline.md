# 首批 Settings 与最小系统状态：离线证据和统一真机清单

2026-10-19。仅覆盖 [035/03](../issues/03-settings-long-text-layout.md) 与 [019/06](../../019-system-shell-remediation/issues/06-design-status-validity-and-presentation.md)。本记录不提升旧镜像、合成输入或 Host 替身为新候选设备通过。

## 固定输入与独立证据

共同基线 `956f3285a005c9463141f666ac73e2ed3000441e`。Settings `5aa9e821b7c68ffcf1eaa25376e6dfd1a882e064`；Status 最终 `282ab1aafc9b7c5e3a0f4b6cdcbd77e41ca86f19`（包含初版 `499a492`、原始整数校验 `531f3e5` 和 bitmap 未知提示修复）。保留作者提交，在 `feature/integration-first-batch-20261019` 串行 merge；不包含主工作区无关的 12 个提交和未提交工作。

| 范围 | 观测结果 | 限制 |
|---|---|---|
| Settings | 4 项 Owner／资源测试通过；原始资源负控失败；实际 LVGL 长标题 110×44，中央区域 182×48，Back 右界 x140、标题左界 x142；完整长值换行保留 | 无新候选设备帧与物理触摸 |
| Settings 独立统一检查 | 新 detached snapshot，`python3 scripts/check.py` 退出 0；`check-be28d98b0acc4bfcb93b2d42d01c8b55` | 复制真实锁定组件和 Board Manager 输入；既有 3 skips |
| Status 首次独立复验 | 原始 JSON `100.5` 被 uint8 解码成 100，拒绝初版；新增真实路径矩阵先红后绿 | 失败历史保留，未接受旧版本 |
| Status 修正 | 原始 percentage 只接受 0..100 的 int64/uint64；覆盖小数、错类型、溢出、清旧值及恢复；Shell 全套 38 项通过 | 替身 transport/GUI/timer 不证明物理时序 |
| Status 独立统一检查 | 累计固定版本新快照，`python3 scripts/check.py` 退出 0；`check-d56f736442134468a0504219e440c5c9` | 无设备与物理结论；既有 3 skips |

Settings 独立统一日志 SHA256 `80bdac6a7bb45f8f57c84b39d221e8ea0ffb0037376ca402b0722e285bf46f69`；Status 独立统一日志 SHA256 `13e6c1a7a2299c51d9e490cbdc27c78b64444ecf94c9e89732990d9e042d9f14`。原始日志和不可变 attempt 保存在本地 `.agent-runtime/`；可读结论在本记录，CI 另公开可复验的执行结果。

作者统一检查最初因两处文档链接指向 ignored 生成目录失败。集成仅改为 tracked Board Manager 配置步骤；最后组合检查使用独立锁定组件复制，刻意不准备生成目录，验证 Host CI 不再依赖本机目录。另仅同步最小状态的 SCA-001/002 与状态采样段，不引入其他领域范围。

Status 修复后作者日志输出 All host checks passed，但外层 time 因 sysctl 权限返回 1，未单独捕获 inner exit；不把计时器结果改写为退出 0，最终通过结论取自独立检查。

## bitmap 最终 Spec 复验与修正

初次把普通 bitmap 未知电量仅隐藏数字层列作视觉限制，判断过宽。最终复验在时间有效且无 notice 时确认没有 `?`，按原票另作 P2 退回，撤回电量复合条件勾选。旧组合 `d582e1c97e8c5641ed42d27050fc146dea784f08` 虽已通过 CI 式 `--diagrams`，不能覆盖这项软件缺口，因此未冻结或构建。

修复 `282ab1aafc9b7c5e3a0f4b6cdcbd77e41ca86f19` 仅改现有反馈逻辑和真实路径回归：普通 bitmap 未知电量显示 `Battery: ?`，时间同时未知显示 `--:--  Battery: ?`；错误、临时 notice 与 selector caption 保持优先及互斥。没有新页面、glyph 资产、线程或状态缓存。Companion 沿用自己的 `?`，不叠加公共反馈。

作者统一检查实际退出 0，Shell 38 项、host 233 项通过，共 3 既有 skips。独立 reviewer 从精确 SHA 导出真实源，bitmap lifecycle 与 Companion 场景通过；仅换回 parent 生产文件保留相同矩阵，`Battery: ?` 断言失败（预期负控）。覆盖双未知、恢复数字与清问号、保存失败 notice、提交失败优先、重试及过期恢复。独立报告 SHA256 `ab6adaa998dbeb8a52e786031df2ac75ba9ad969f6bcc26c3aedf064cfbf336e`。

原 `/watch_face/diagnostic` 为 264×44、16sp，软件断言只证明文字/可见性请求，不代替 Brookesia 真实解析、组合文字的圆屏几何及面板帧。修复后的完整独立检查、重新组合 `--diagrams` 和构建分别执行并由最终 PR 绑定，旧组合绿灯不沿用。

## 候选与 PR 门槛

此记录在组合检查与全新 production 构建前固定，不能预先宣称组合或构建通过。最终 PR 必须记录本记录所在 head 完整 SHA、最新 base、组合检查 attempt、冻结配置、构建 manifest 与哈希、分区预算、实际 CI。任何 base/head 变化都重做适用验证。候选使用新 workspace，不复用旧 build；锁定依赖、真实 board 输入、esp32s3 16MB sdkconfig、466 profile 与生产补丁集分别冻结。

无持久化 schema 变更、无新状态线程或全局缓存；Settings JSON 增加 491 字节。最终 Flash/RAM 预算以该候选构建输出为准。候选 fresh filesystem 不能直接覆盖设备私人数据。

私有仓库当前 protection/rulesets API 返回 403，提示需 Pro 或公开；保持私有和现有套餐。缺少强制 PR／必需 checks／最新 base 门槛时保留 PR，不自动合并、不直接写 main、不管理员绕过。该阻塞与软件检查通过分别记录。

## 统一真机清单（均未执行）

1. 排定唯一设备窗口并领取预约；核对设备身份、当前镜像、分区及候选 manifest，备份用户文件、NVS、App 与 Settings 资源，确认迁移及恢复路径。不得直接刷 fresh filesystem。
2. 按 [035/02](../issues/02-unified-build-device-acceptance.md) 的统一候选检查 My device 完整板名／长设备名、Display & brightness 标题与独立 Back 区域，保存精确版本的实际帧。编辑、取消、失败恢复后原值与持久化正确；其他 Settings 页面、Back／Home／Quick Settings 无回归。物理触摸另记。
3. 在现有 Watch Face、Card、Quick Settings 检查无网络冷启动、Wi-Fi Off/On/Connecting/Connected/Unavailable；核对真实 Owner 事实，不能以未知枚举伪造 Off。
4. 时间未同步或读取失败显示 --:--；时间有效后断网不擅自作废，时区变化重格式化。核对 Service stop、恢复和迟到事件不写失效 GUI；物理时序压力独立记录。
5. 有效电量显示百分比，未知／缺失／读取失败后显示 ? 并清旧值，恢复后显示新值。故障注入只证明软件路径，真实电池与充放电须真实物理输入。
6. 恢复可逆设置，确认用户数据、导航、静音与设备最终状态，保存清理／释放记录；不执行恢复出厂。没有通过的条件保持原票未完成。

回退通过 PR 撤销整批实现与资源；不单独撤销电量边界修复以恢复已知 P2。设备回退使用前一已验镜像及匹配资源，并保留备份与精确身份。

## 2026-10-20 构建前置授权与修复

前一 production attempt 在编译前失败：构建脚本把锁文件与补充依赖的 11 个相同版本/hash身份直接视为冲突，没有候选。用户于 2026-10-20 明确确认将两文件最小修复纳入本批。仅新增严格身份合并并在 stage 和验证路径复用；相同身份可重复，版本/hash任一不同仍报错。新增回归覆盖幂等、输入不变、版本/hash冲突，以及生成锁漂移；不变更锁版本、补丁集、分区或设备数据。新固定组合必须重新独立复验、统一检查和全新构建；旧失败保留，不借用旧候选。

## 2026-10-20 既有图标构建前置补齐

用户确认纳入 11 张原资源索引已引用的既有图标（Settings 9、Chat 2，共 11287 bytes）。远端基线漏跟踪这些文件，干净 production 构建在资源检查时失败。图片字节均与历史 `350e762c17b542e35fc2e7a3545a0671702d6ae8` 及本机已有文件一致，无新设计或 Chat 功能变更。独立提案复验用原 checker 检查 3 Runtime、Settings、Store、8 Native 的全部资源，实际退出 0；报告 SHA256 `30433c7604bf82774d333caf78dee34dd366f212f8cc4903f04ef7405bfea035`。新固定 head 重新统一检查、冻结和全新 production 构建，之前失败不覆盖。

板卡输入此前未应用 11 项已生成的同板支持；原锁定 BoardManager 官方修正 sdkconfig 后，原 generated files 全部精确恢复，未改变既有音频参数。独立输入复验报告 SHA256 `f6ee1f513f6485ed873a94c8072f0216cb99c37bd3640e738e2eff558729b503`。生产策略仍为 32MB Flash 与 partitions_32m.csv，原 16MB board 输入不能被误报为最终候选配置；资源预算以最终构建为准。

## 2026-10-20 codec 精确补锁授权

用户确认将现有 BoardManager 音频依赖 esp_codec_dev 精确锁定为 1.5.11 / `df70f10af8d7b922add7b9d07372c9c97ab356e58d72b7a892050227c2d44348`。只在 supplemental dependencies 中新增这一项，身份与既有历史及真实生成锁一致；不修改校验逻辑。独立提案复验验证 93 文件 CHECKSUMS、真实 validator 原基线唯一 drift 失败→补锁通过，版本/hash负控仍拒绝，pin函数幂等通过；报告 SHA256 `6dcce4def5f829e38d94903d0652b9910ccbcdc65b9a0aa53c79f1e19dc22954`。此前图标补齐版本已通过组合检查，production 完成资源/CMake 后因这一缺失锁项失败；新固定版本重新检查、冻结和全新构建，不覆盖失败。设备及发布条件继续待验。

## 2026-10-20 CI 准备修复授权

用户确认纳入两项已独立复验的最小提案：Host 准备脚本在产品自有 Settings 存在时跳过已移除的上游 Settings，其他依赖继续严格校验；固件 CI job 设置 PYTHONDONTWRITEBYTECODE=1，覆盖 Python 子进程。后者已本地验证缓存机制，远端实际清单不匹配仍以新 CI 结果为准。新固定版本重新统一检查、冻结与全新 production 构建后更新同一 PR1；不产生设备通过或绕过远端保护。

## 2026-10-20 完整 CI 输入与工具链修正

首轮 CI 两行修复后，真实远端流程进一步暴露已有测试输入未全部物化、IDF 清理未启用的 esp-sr、Board Manager 移走 sdkconfig、board defaults 未加载及 Host 编译器不匹配。按继续跑通本批 CI 的授权，准备入口使用当前 lock、既有补锁与 patch manifest 的精确身份；旧 Settings 仅作历史回归 fixture，不加入产品依赖。目录旧哈希校验保留，现代包额外与独立官方下载完整 inventory 比对；现存变更不覆盖，冲突和篡改拒绝。Firmware CI 采用 gen → 显式 product+board defaults reconfigure → 锁输入准备 → production build；Host CI 使用 Clang18/libc++18，并实际探测 expected/栈帧警告，测试与警告门槛不变。

独立真实配置/stage及19源码清单、12定向测试、篡改负控和四项严格配置验证器通过；报告SHA256 `20a396edae32db923a46e95b3966c013eb73560e02dea5865a4606928e264f1e`。本地 Linux 工具链/完整远端流程仍以新 CI 为准；旧失败保留，不把局部通过提升为远端或设备通过。

## 2026-10-20 CI runtime preparation

固定源远端新增失败独立诊断：Orbit径向fixture依赖浮点融合残差，仅改非径向起点、全部断言保留，原off红→提案default/off绿；Host统一CC/CXX以避免ASan家族冲突，Linux完整结果待CI。Firmware clean流程本机staged reconfigure通过，尚未定位远端Kconfig失败；本次只增加工具版本、缺失键只读观察及失败白名单日志，不猜测产品配置，不放宽门槛。

Host诊断报告SHA256 `4cb57c3a5ce9ed39d72cf75fc53652025a63a97aae21d1dc354f8d3bb6d119f2`；旧失败与成功候选均保留，新的head仍须统一检查和独立验证，未设备。

### 2026-10-20 Component Manager CI 修复

远端 Host 在 83218b4 的 PR/push 均通过（235 tests、2 existing skips）。Firmware 缺失 CODEC_UAC_SUPPORT 已由独立全图重放定位为 Component Manager 3.0.2 残留未选中依赖候选的配置要求；仅换官方 3.0.3，真实 reconfigure 从退出 2 变为 0，生成配置字节一致，codec 仍为 1.5.11。CI 固定 3.0.3 并检查 pip/IDF 约束，移除临时 sitecustomize 探针；保留版本与失败白名单证据。报告 SHA256 `847ff5e6e91b527695765962451b655902b5098f6a87751baf0231bdcdcdb438`。新组合检查、候选与实际 Linux CI 另行绑定新 head；无设备、无 main 合并。

### 2026-10-20 托管 CI 构建容量

37e8ebd远端CM303已通过原Kconfig配置，实际编译被ENOSPC中断，诊断收集同因失败；不是产品编译错误。新增workflow准备步骤仅在GitHub托管Linux容器、真实挂载`/__t`确认后回收无关宿主toolcache子项，保留根与`/opt/esp`产品工具；记录df/du并要求构建路径与临时路径各至少12GiB可用。12GiB是工程余量门槛，不是实测Linux峰值或成功保证。原构建、debug配置和全部校验不变；六种边界模拟及YAML/Bash/Python检查通过，报告SHA256 `fcbbe19b42df1ca419d6ccaa857c77b7e13f075d5c5aebfba9e98fb7d3d6e919`。实际回收与完整Linux构建仍待新head CI，设备及强制远端保护仍未完成。

### 2026-10-21 CI 容量实测校准

ac0fe34远端实际回收成功（缓存5.2GiB→4KiB，workspace空闲9114028KiB=8.69GiB；临时路径df-h同为8.7GiB），仅被12GiB工程预检拒绝。按本地实测5.47GiB完整足迹及新增远端数据，把预检两处12校准为8GiB，保留所有清理guard、产品配置、构建和校验；8GiB边界上下/实测值等九shell场景通过。报告SHA256 `f7d481c59dc42235e6cedbe649ef9abc17956a3e3195bf7c2e7afc0d42026d94`。这是容量同因第二次有新增证据的完整重试；8GiB不是Linux峰值或成功保证，再次容量失败停止下调和盲试，转足容量runner或先测量后另审。Linux全构建和设备条件仍独立待验。
