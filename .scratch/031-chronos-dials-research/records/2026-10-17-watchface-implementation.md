# Watch Face 转换与选择器实施

日期：2026-10-17。本文区分生产代码、host 证明、隔离构建与实际资源/设备验收；不把自有测试 pattern 当作 Chronos 表盘交付。

## 输入边界

本机只找到先前调研的 `fbiego/esp32-lvgl-watchface` checkout 和示例文件，未找到 TIGER、Space、A Clean Outline 的授权 `.bin`。固定源码 commit 为 `7ba3a93b1d2882c4e990927f13c8b0a2bdafbf61`，`bin2lvgl.kt` SHA-256 为 `c8e53cf21b28bb47bcf1ff48483b15d2a8a58d731888cbd785bf195d6324fe5d`。原始源码及 MIT 许可保留在工具目录，未导入上游示例美术资源。

当前输入 manifest 中 TIGER/Space 缺授权依据与 SHA，A Clean Outline 还缺确切来源和尺寸。转换报告逐项失败，生产 catalog 为零项。这表示输入缺失，不是三张表盘格式不兼容。未执行 Chronos 授权绕过或凭据提取。

用户要求自行下载后，再次访问 TIGER 官方分享页，HTTP 200；TIGER 与 Space 的官方 `api/dials/download?md5=…` 均返回 HTTP 403、`{"message":"No authorization key"}`。核对 Chronos 公开目录、Nver 作者目录、360/412 方形筛选目录，以及作者的 `esp32-lvgl-watchface`、`esp32-watchfaces` 和 README 推荐的 `watch-face-wearfit` 公开仓库树；未找到能够确认是目标三张表盘的公开原始文件。412 方形目录当时仅有一项 `qwrt`。这些检索不证明所有来源都不存在，只说明本轮未取得可验证输入；公开预览图不能替代包含组件和字形的 `.bin`。A Clean Outline 的确切分享页仍未确认。

## 实现范围

- 主机 adapter 对计数、记录、像素、调色板/直接 RGB565 引用、几何、帧数、语言分组和展开预算进行有界检查；已知可选指标移除，未知/点击/动画/模拟指针明确拒绝整张。
- 使用确定性缩放和固定预览数据；每层圆形裁剪，黑色透明策略显式化。输出采用真实 LVGL 9 `RGB565A8` 的 little-endian 颜色平面和独立 A8 平面；不采用上游 LVGL 8 的交换配置。
- 首次生成只有待审查预览；输入 manifest 必须记录预览 SHA，之后才进入 catalog。CMake 验证输入 manifest 摘要、逐 artifact 摘要、成功序号及已接受预览，防止旧资源混入。
- CircularShell 使用既有 GUI 注册图片和创建/销毁动态视图，只实例化当前表盘；更新由原有 Owner tick 以秒为粒度执行，前台 App、Quick Settings 或熄屏时不做表盘 GUI 更新。
- 每层记录最后成功提交的帧与可见性，秒级刷新不重复提交静态图层和未变化数字；提交失败保留重试。Shell 提示使用既有主题 token，空提示隐藏，导入图案保留自己的配色。
- SNTP/Device 继续持有真实状态；未同步时间、未知电量隐藏动态层，不显示伪造数值。选择只保存稳定 ID，通过 Storage worker 提交，不直接访问 NVS。
- 长按 600 ms，移动越过 10 px 取消；左右 Release 切换并保存，保存失败保留旧项。点击与 PWR 确认退出；PWR 清除待处理手势。顶部 Quick Settings 继续优先，选择状态可随其关闭恢复。打开 App 或离开 Watch Face 结束选择模式。
- System 只增加向 Shell 询问 PWR 是否确认选择的调用；上游 Core、Runtime 安装链和 App 接口没有修改。无可用资源时显示 Watch Face 诊断页，PWR 保持息屏/唤醒。

## 验证与候选

已增加编译实际 Shell/选择状态/手势模块的 host 场景，以及使用真实 LVGL 9 头编译生成像素资源的转换测试。覆盖截断/越界、未知类型、可选层移除、圆形 alpha、黑色策略、RGB565 字节序、预览门槛、失败跳过、确定性成功顺序、保存失败、重启/失效 ID 恢复、长按移动取消、PWR 优先、创建/替换失败和实例清理。

最终 `python3 scripts/check.py` 退出 0，所有 component/App host checks 通过；其中 Shell 为 19 项，System 为 20 项，最后一组跨模块检查为 191 项、跳过 2 项。最初全仓检查发现新增页面绕过主题 token，修正后主题专项 8 项与最终全仓检查均通过。`python3 scripts/docs/check.py --markdown` 检查 404 份 Markdown 通过，`git diff --check` 通过。原始日志保存在本机 `/private/tmp/watchface-all-checks-v2.log`。

最终隔离构建已通过，工作目录为 `/private/tmp/espocket-watchface-v2-20261017`。先前 `espocket-watchface-final-20261017` 的成功构建早于主题/刷新修正，已由 v2 取代。准备命令为 `python3 scripts/firmware/build_patched_firmware.py --workspace /private/tmp/espocket-watchface-v2-20261017 --sdkconfig /private/tmp/espocket-imu-horizontal-final-20261017/firmware/sdkconfig --patch-set production --prepare-only`；随后使用既有 production 配置校验、`idf.py reconfigure` 和 `ninja -j4` 编译，构建前后核对 registry lock、输入快照与 selected components。构建脚本和日志保存在 `build/watchface-v2-20261017/`。

- 最终 candidate 同时保存在隔离目录的 `candidate/` 和工作区 `build/watchface-v2-20261017/candidate/`，116 个 artifact 的大小与 SHA-256 均复核通过。转换器源码和 MIT 许可另保存在相邻 `conversion-tool/`，未更改已封存的 candidate manifest。
- 输入 fingerprint：`ebbe1e7cd9360921cc6ff82dd1c510ac386028594b817d41ea1b1a2d2dff480b`。
- ELF identity：`7e91d69a9`；App 为 12,741,840 bytes，SHA-256 为 `5a85e63bd78da31929af1e7e1601cb69306592330fb30029cb58175214984434`。
- App 分区为 `0xe00000`，镜像大小 `0xc26cd0`，剩余 `0x1d9330`（1,938,224 bytes，约 13%）。转换器的 3 MiB catalog 限额只是解析/展开上限，不能代替此分区预算；加入真实资源后必须重新完整构建，必要时缩小已接纳资源总量。
- IDF size 报告：DIRAM 静态使用 246,057 / 341,760 bytes，链接未分配 95,703 bytes；专用 IRAM 使用 16,384 / 16,384 bytes；External RAM 静态 `.bss` 为 14,448 bytes。这些是链接布局，不代表设备启动后的可用 heap 或绘制峰值。报告保存在相邻 `size.json`。
- 核对当前 checkout 的 275 个生产文件与隔离输入：应用既有构建脚本对生成板级代码的音频/SPI 配置及绝对路径变换后，无内容差异。上游组件只在隔离目录应用现有补丁；本次没有修改 upstream Core。

当前候选 catalog 为空，不能作为三张实际表盘已完成的交付，也不据此刷写设备。设备维持之前 `5b8076f76` 的固件与数据，本次未打开串口、未执行音频或设备验收。

## 未验证项

- 三张实际授权输入的组件布局、数字位序、字体缩放质量、黑色透明策略和 466×466 预览。
- 真实资源加入后的 App 分区、RAM、绘制成本和显示色彩。
- 真机长按、左右切换、点击/PWR 确认、重启恢复、Quick Settings 叠层和错误页 PWR 息屏/唤醒。
- 单张缺失/格式不支持时的最终首波名单。
