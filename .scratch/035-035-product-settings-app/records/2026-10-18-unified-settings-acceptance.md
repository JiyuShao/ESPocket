# 2026-10-18 — 产品 Settings 统一候选与静音设备验收

## 范围与来源

用户授权本会话在「评估系统设置功能」完成后接管统一构建、烧录与测试；该会话已完成源码交付，但未完成完整固件或设备验收。工作由 [02](../issues/02-unified-build-device-acceptance.md) 持有，不提交代码。

以此前已验收普通镜像 `80bafd5cd` 的冻结源码为基线，合入产品 Settings、System bridge 和可配置息屏消费者，保留五项表盘与四行 Launcher，不合入并行环形 Launcher。原始日志、脚本、备份、帧和报告在本地 `build/product-settings-device-20261018/`；候选输入、补丁、配置和构建产物另存隔离目录。

## 构建前发现与修复

- 首次 staging 检测到 Board Manager 生成文件仍引用原冻结目录，拒绝构建。保留失败后，将生成路径改到新冻结目录，再重新 stage。
- 完整构建发现产品组件改名后生成 `ESPOCKET_SETTINGS_VER_*`，源码仍引用 `BROOKESIA_APP_SETTINGS_VER_*`。仅修正产品 Settings 的版本宏引用，重新冻结与 stage；保留失败源码、输入清单和日志。复用同路径编译缓存不改变新 stage 的输入校验。
- CMake 实际选中隔离目录的 `espocket_settings`，未选中 registry Settings。

## 设备备份与资源迁移

旧 App 完整读回 14,496,304 bytes，SHA-256 为 `885b0a05b6af9cbe32f1fdd2fc0843b7b56e8a1a6282d6fe1231cf29df468f97`，与旧候选一致。首次连续大块读取遇到串口流中断，后改为 512 KiB 分块读取成功；备份后 reset helper 的不支持参数报错不影响已完成的整包哈希验证，原失败日志保留。

LittleFS 从 `0xe60000` 完整读回 `0x11a0000` bytes，SHA-256 为 `a418985f7732d452ef1b0a149466f314862b75f136bbe5b612d5559901265e73`。

产品 Settings 通过 Native App 的相对资源目录读取 `/apps/brookesia.general.settings/res/`，仅刷 App 不会安装新界面。因此从真实备份派生迁移镜像，仅改变 11 个 Settings 资源文件。218 个其余文件（包括私人内容及其他 App）逐文件字节数和 SHA-256 不变，重新挂载后全量 inventory 一致。迁移镜像 SHA-256 为 `28affc024c31296b3e1a6dacc748b65b7288f55328752ca5b3c55a97643319b4`，剩余空间 13,373,440 bytes；不修改动态安装凭据。

## 验收边界

保持静音，不执行聊天、扬声器播放或实际 HID 主机输入。恢复出厂只验确认与取消，不清除真实凭据／配对；Developer mode 关闭会切断 USB 测试准入，不在这轮自动测试中执行。合成触摸和合成 PWR 不代表物理触摸、GPIO、倾斜角度、主观 FPS 或面板配色已验。多 BLE 主机互操作、物理充放电变化、回音与打断仍单列待验。

## 完整构建

产品版镜像 `16d123259`，App 14,538,128 bytes，SHA-256 为 `d9af422cae079bb16599b43c8d7389d380ed48bf11268609ebe6f54d971827da`；App 分区 `0xe00000`，剩余 141,936 bytes。相比旧镜像增加 41,824 bytes，容量门槛通过，但后续新增功能仍需检查这项实际余量。

输入指纹为 `b26295214a16abdd2f16f63b3c17bcb5013a3d3b083e89c734a9b945c1646413`。冻结源码位于 `/private/tmp/espocket-product-settings-source-v2-20261018`；完整候选及 manifest 位于 `/private/tmp/espocket-product-settings-build-v2-20261018/candidate/`。构建前后配置、锁文件、源文件和补丁清单校验通过。候选 manifest 保留构建时的 `deployed: false`，部署结果由独立 flash／设备验收记录承载；新构建的空白 LittleFS 不用于设备迁移。

## 首次设备启动失败及资源修复

镜像 `16d123259` 与资源 R1 写入并校验成功，但真实启动在安装 Settings 时失败：`developer.json` 对 `switch_row` 使用了不存在的 `title`／`subtitle` override 路径。系统没有报告 started；首次 boot 报告为 FAIL，Wi-Fi 已连接、RX buffer 为 10，不把这一结果记成成功启动。

在既有生产 GUI parser host harness 中增加完整产品 Settings document 解析测试。修复前单独运行，42.292 秒复现同一条 `Template override target not found: title`。将资源路径修正为 `text/title`／`text/subtitle`。这项修改只涉及外部 JSON，不改变 App 二进制；R1 构建 manifest 保持不可变，独立资源 R2 清单记录最终资源输入、逐文件哈希及与原冻结包的唯一差异。

R2 从原设备备份生成，仍保留全部 218 个其余文件，迁移镜像 SHA-256 为 `4ab119d5f43b65e12660d6d5819deab5db9883568e0d828bab0e910f975c08aa`。最终部署身份必须同时引用 App manifest 与 R2 资源清单，不能仅凭 ELF identity 代表外部资源版本。

## R2 启动与实际页面发现

R2 启动通过：Wi-Fi 已连接并取得 IP，RX buffer 10；started 时 internal free 18,663、largest 8,192 bytes，PSRAM free 5,106,012 bytes。启动时仍出现此前记录的早期触摸读取错误，不据此宣称物理触摸问题已解决；started 窗口通过不等于完整资源预算认证。

Settings Root、Sound、Display、More、Power 的真实 Owner 导航通过；Sound 实际帧显示 Mute 开启。校准期间尝试将息屏设为 300 秒，但后续日志确认写入失败；该操作只移动了滑块，不能算设置或持久化通过，设备原值仍为 30 秒。

Power 实际帧暴露新只读字段沿用 `setting_row` 的问题：固定值列和导航箭头挤压长充电状态、充电器参数，文字重叠；More 新条目还含未连接 Owner 的固定 `Off`／`Pairing` 展示。R3 新增只读信息行和简单导航行，值独占整行并允许换行，移除假状态及只读箭头；圆屏页头和正文通过资源常量留出边界，原可见 Back 移入圆形安全区域，代码及导航 Owner 不变。

R3 整套资源再次通过生产 parser；资源指纹 `7353cbc019a07233e132e563fb8e6d7f93f0d3f77973b516f90b9be1e08a0a85`，LittleFS 镜像 SHA-256 `8e73e9774c3325665686854e7681cd291e76fa87287cd5354f0c7867ffe17288`，剩余 13,340,672 bytes。编译组件非 package 文件与原构建逐字节一致；其余 218 个文件仍保持原备份清单。


## 持久化与 BLE 预检阻塞

实际滑块操作暴露 `ESP_ERR_NVS_KEY_TOO_LONG`：原 namespace `espocket.product` 为 16 字节，原 timeout key 为 22 字节，均超出 NVS 15 字节上限。Storage KVSet 不自动散列名字。System 启动读取及写入统一使用私有常量 `espocket.prod`、`screen_timeout`、`device_name`，并对实际 SDK 限制做静态断言。生产读写／启动片段 host 回归先复现失败，再验证归一化、重启恢复及失败写入不改变实时状态。Settings 显示实际 timeout 值，保存失败恢复 Owner 值；旧无效名字没有可迁移成功记录。

About／More 预检通过，进入 BLE 页则立即触发控制器 `Malloc failed` 和看门狗 panic；该轮整体 FAIL，随后硬件 reset 恢复到 Home。原始失败保存在 `settings-more-preflight/`，不能因恢复启动成功而覆盖。NimBLE host 已使用外部 PSRAM；控制器分配要求 `INTERNAL | DMA`，仍受内部 RAM 限制。SDK Wi-Fi Kconfig 明确热点函数放入 IRAM 会占用共享内存；v4 候选关闭两项 Wi-Fi IRAM 代码优化，保持 Wi-Fi RX／TX、BLE activity 数量、连接数和任务栈预算不变。预期释放内部 RAM，代价可能为 Wi-Fi 吞吐下降；须复验 BLE 与真实联网，静音测试不能认证语音吞吐。

BLE／Power 增加前台每秒从真实 Owner 刷新：离开页面、暂停或停止时撤销计时器，旧 ID 回调无效，恢复时立即刷新并重新订阅计时。实际生产方法的 host harness 覆盖暂停／恢复、离页、迟到回调、重复清理及计时器启动失败。R4 资源另修复长页头换行和已删除 More 占位字段的 i18n 更新目标。


## v4 完整候选与离线检查

完整构建产出 `2fe55f031`，App 14,539,840 bytes，分区剩余 140,224 bytes；SHA-256 `00addc7192a9ae27c7f1767d872b4a378dcba32c82fa1d97c702de2e552fbd3a`，输入指纹 `be1a6eb8509daf8c7cabbac9c8aa71a4182ef27f3c42178c8910bc9a99fde02f`。来源 `/private/tmp/espocket-product-settings-source-v4-20261018`，候选 `/private/tmp/espocket-product-settings-build-v4-20261018/candidate/`；实际选中产品 Settings，未选中 registry Settings，保留四行 Launcher。ELF 对比 `.iram0.text` 从 136,955 降至 118,883 bytes，释放 18,072 bytes，`.dram0.data` 增加 32 bytes；这不是动态内存余量认证。

首次链接和一项 LVGL 临时源码复制因本机磁盘写满失败，原日志保留。仅清理已中止 v3 的可重建 build，以及已逐字节核对 App／ELF 归档的旧 feedback v4 build；源码、输入、候选、日志及 map 保留。同一 v4 不可变输入重新链接通过。`scripts/check.py` 共 22 组、344 tests、3 skips；唯一错误为上述 ENOSPC，清理后原 LVGL 测试独立重跑通过（10.316 秒），其余检查均通过。Markdown 与 diff whitespace 检查通过；最终记录编辑后仍需再跑文档检查。

R4 资源现在与完整候选一致，从原设备备份派生 LittleFS SHA-256 `8605b60e76762f7f64bb97e0d81e9af994e92d8b37d6eb0b27aa867f735ffbe2`，剩余 13,348,864 bytes；其余 218 文件仍保持摘要一致。烧录及设备验收结果另记，不将候选生成等同于已验收。


## v4 烧录与触摸启动阻塞

App 与 R4 资源写入并校验通过，部署指纹 `4fbc95576bb24fed0e9e283257c5efe5d90d6fb3af43f2170c5ec1ec736d2dbe`。两次独立硬件 reset 均在 `lcd_touch` I2C probe timeout 处失败，未出现 started，故不是合格交付；BLE 修复尚未得到设备验证。原始证据 `boot-v4/`、`boot-v4-retry/`。

Board Manager 0.5.15 先 probe，之后 chip factory 才复位触摸；未就绪的控制器无法通过 probe，也就到不了复位。生产 C 初始化器 harness 从未就绪状态复现同一路径，未修改源码的原始版本与只有 I2S patch 的版本均失败。新增第二个 Board Manager patch，在 probe 前按配置的 reset pin 和有效电平执行复位；没有配置 reset pin 则保留探测流程。10 ms 复位、50 ms 释放等待与锁定 CST9217 驱动已有时序一致；chip factory 仍负责完整芯片初始化。任一步失败归还 bus ref、IO／driver handle 与本次配置的 GPIO。测试覆盖高／低有效复位和配置、复位、探测、factory 失败，原始失败与 patched 成功分别保存。真实设备是否由这一顺序问题导致，仍须新候选验证。

v5 保留 v4 冻结来源和全部配置／资源，只叠加上述 patch 与生产回归，不扩大 Settings 功能。为避免磁盘再次耗尽，仅清理无活动进程的旧失败 feedback v2／v3 build 缓存，顶层 ELF／bin／map／JSON 等存在的结果先归档；源码、输入与失败日志保留。


独立 GPIO2 脉冲诊断没有让 v4 后续 CPU reset 的启动成功，故不能作为真实硬件原因的正向证明；只证明 ROM GPIO 输出寄存器完成设值，未验证管脚波形。首次诊断在末尾使用错误的 esptool reset 参数报错，脉冲步骤已执行；后续 reset 与启动另存独立失败日志，错误脚本已修正。v5 的复位发生在正常固件 probe 之前，并保持 GPIO 配置；其真机结果决定是否解决当前启动阻塞。


## 最终输入 v6 与 BLE 恢复回归

额外的生产 bridge 回调测试复现：`ble_disconnect` 暂停共享 BLE Owner，随后 `ble_pair`／`ble_select_peer` 仅调用幂等 start，不能解除暂停。System bridge 在这两项明确用户操作中，发现 Owner 为 paused 时先 resume，失败不继续配对或改变选择。原真实回调测试先在 Pair 断言失败，修复后通过；同一测试覆盖 Select 及恢复失败保持原选择。

v5 已完整构建，通过输入指纹 `b97d5caac4ac9e37e2299242240d4cfc6f571a874d5e3458d499b4ed475ec6f9`，未烧录。该工作区的源码、不可变输入与候选整体归档到 `/private/tmp/espocket-product-settings-build-v5-completed-20261018`，原 map 同步保存；编译缓存另行移出。v6 来源 `/private/tmp/espocket-product-settings-source-v6-20261018`，在原 workspace 路径重新 stage 一代全新的输入，再移回缓存，依赖检查重新编译；没有修改或重封旧候选的输入。新候选路径仍为 `/private/tmp/espocket-product-settings-build-v5-20261018/candidate/`，以 manifest 指纹和冻结来源区分代次。

首次 v6 stage 又因磁盘空间失败，未产生完成输入或候选；失败报告保留后移除不完整副本，并核对 v4 App／ELF 归档，再清理其可重建 build。重试 stage 及输入复核成功，末尾自用报告脚本误读 `inputs/input-snapshot.json` 报错，修正为根目录的真实 snapshot 后重新核验并记录成功；这项报告错误没有修改已冻结输入。


## v6 构建、烧录与当前硬件阻塞

最终候选 `3742a22f9`，App 14,540,464 bytes，分区剩余 139,600 bytes，SHA-256 `2a579f717daf1313b0d5a8a406f94232d07c69758dd37fdfd6d9f5a7d28dba65`，输入指纹 `4d92aaec82e3680dc6dae4b06bfec3c4ed29ea477e29a10c177a6b0fe4344361`。完整 build、配置／lock／patch／不可变输入校验通过；R4 资源与 v6 编译组件的 package 全量摘要相同。仅 App 写入并校验通过，保留之前已校验的 R4 文件系统。部署指纹 `69b79279f666302bc5cd5fec9b753f16ddf837acefdf0b60e3542244c3e4cb90`。

全量主机检查为 22 组、347 tests、3 skips。执行初期导航组在磁盘满窗口产生 ENOSPC；空间恢复后整组 6 tests 独立重跑通过，其余组全部通过。`host-v6-final.log` 与 `host-v6-navigation-retry.log` 共同保留判定，不将原失败覆盖为一次无错误的完整运行。

v6 真实启动仍在 touch probe 失败，未出现 started；初始化顺序 patch 因而不能宣称解决当前设备故障。新增板级诊断按 SDK 寄存器核对 GPIO2 复位及 I2C GPIO14／15，开漏输出、输入与 pull-up 后采样：GPIO2 能从低变高，SDA、SCL 始终低。执行标准最多 9 个恢复时钟及 STOP 后，二者仍低；该脚本运行完成的 PASS 只表示诊断执行成功，不表示总线恢复成功。诊断不写 Flash／NVS，复位和后续启动分别留日志。

已请求用户进行唯一必要的物理操作：拔 USB、长按 PWR 完全关机、等待 10 秒后开机并接回 USB。收到完成回复前，统一设备验收暂停。当前尚未验证 v6 的 BLE 初始化、timeout 持久化、Settings 重启、新页面及既有 App／Watch Face 回归；不能借旧 `80bafd5cd` 或 `16d123259` 的结果关闭本票。
