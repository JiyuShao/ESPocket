# 固定环形 Launcher 离线交接

## 用户决定与范围

用户选择交互预览中的原固定环形菜单，保留中央点击切换分组；2026-10-18 明确要求实现但不做真机验证。后续四款外观探索未作为实现依据。

本次不访问串口、不烧录、不更新设备文件系统，不提交或 push 工作区。当前 checkout 原有多项并行改动；此记录只归属 Launcher 工作，不将其他领域改动算作本次实现。

## 已实现行为

- 466px 圆屏有六个固定环形槽位，108×96dp 点击区域；中央 126×126dp 按钮显示 Apps、当前组号与 Switch group。固定 Native、Runtime、Settings、Store 占前四项，动态 App 从剩余槽位顺序填入；末组空槽不重排。
- 点中央循环切组；左滑下一组、右滑上一组，首末边界停留。内容区任意组下拉返回 Watch Face，顶部边缘下拉仍优先打开 Quick Settings。重新进入 Launcher 从首组开始。
- 手势只在 Release 提交，超过 10px 的点击取消沿用统一 pointer filter。固定入口在非首组不能被旧 queued action 启动；动态入口仍校验当前组、view generation 和真实 Core 可启动状态。
- 切组复用已创建视图，仅更新前后两组的可见性与中央计数，最多 18 个 binding 更新，不扫描全部 App。无新 timer、线程、图片缓存、整帧缓冲或持续动画；按下仅使用控件局部状态反馈。
- 动态图标沿用 GUI preload/release，缺图时显示内置列表符号；名称使用固定宽高标签，不运行滚动字幕。reconciliation 失败保留旧 view；卸载、替换和 stop 的清理规则保留。

## 代码入口

| 范围 | 入口 |
|---|---|
| 环形布局与模板 | [gui.json](../../../firmware/components/shell_circular/resources/gui.json) |
| 六项分组与槽位 | [launcher_pages.hpp](../../../firmware/components/shell_circular/include/espocket/launcher_pages.hpp) |
| 投影、可见性批量更新与动态启动 | [shell_launcher.cpp](../../../firmware/components/shell_circular/src/shell_launcher.cpp) |
| 中央按钮 action 与固定入口 gate | [circular_shell.cpp](../../../firmware/components/shell_circular/src/circular_shell.cpp)、[shell_internal.hpp](../../../firmware/components/shell_circular/src/shell_internal.hpp) |
| 手势与返回提示 | [shell_gesture.cpp](../../../firmware/components/shell_circular/src/shell_gesture.cpp)、[shell_gesture.hpp](../../../firmware/components/shell_circular/include/espocket/shell_gesture.hpp)、[shell_overlay.cpp](../../../firmware/components/shell_circular/src/shell_overlay.cpp) |
| 产品明暗主题 | [dark_theme.json](../../../firmware/components/espocket_system/resources/dark_theme.json)、[light_theme.json](../../../firmware/components/espocket_system/resources/light_theme.json) |
| 后续设备测试坐标 | [circular-466.json](../../../firmware/test/device/profiles/circular-466.json)；新坐标已注明没有真机校准 |
| 隔离构建依赖与输入冻结 | [build_patched_firmware.py](../../../scripts/firmware/build_patched_firmware.py)、[stage 回归](../../../firmware/test/host/test_patched_firmware_stage.py) |

## 验证

Launcher reconciliation、action gate、圆屏触摸区域和 shared gesture host 回归通过。布局测试从真实 C++ 槽位常量读取位置，核对 JSON 固定入口、七个触摸区域互斥及圆屏边界。额外覆盖启动订阅新增 action 后的失败清理与实际内置字体字形。

Shell suite 共 32 项通过；构建 stage suite 共 31 项通过。`git diff --check` 对本次涉及的源码、资源和文档路径通过。

另对 `circular_shell.cpp`、`shell_launcher.cpp`、`shell_gesture.cpp`、`shell_overlay.cpp` 使用 ESP-IDF 6.0.1 的 Xtensa ESP32-S3 GCC 15.2.0 单独编译，四个 translation unit 全部通过。编译参数取自旧候选的 `compile_commands.json`，工程路径重定向至本次冻结副本，输出写入 `/private/tmp/espocket-radial-compile-units/`；结果及完整 argv 位于该目录 `results.json`，入口脚本为 `/private/tmp/espocket-radial-compile-units.py`。这是源码编译证据，不是链接成功或 Build Candidate 的证据。

完整 `python3 scripts/check.py` 已运行至结束，日志为 `/private/tmp/espocket-radial-verified-host-checks.log`。除 Settings suite 外其余 suite 均通过，末尾跨模块 host suite 共 203 项、跳过 2 项；原完整命令退出 1。这轮在 Settings suite 出现两项旧资源契约失败；并行迁移更新测试后，单独重跑整个 Settings suite，21 项通过、其中 1 项因 product-owned 组件不再使用 registry override 而跳过，日志为 `/private/tmp/espocket-radial-settings-recheck.log`。不将这次单独复验改写为原完整命令已成功。

收尾 Markdown 检查通过，共 439 个 Markdown 文件；文档与源码相关路径的 `git diff --check` 通过。

## 构建准备中保留的失败

1. 初次运行的 shell 未加载 Homebrew Python，ESP-IDF export 失败；显式准备 PATH 后继续。沙箱内 psutil 的进程读取随后被系统限制，使用已获准的本地隔离构建执行方式继续；未访问设备。
2. `/private/tmp/espocket-radial-launcher-20261018-034-build` 的 configure 发现现有 Companion verifier 需要的 `scripts/firmware/watchfaces/companions.py` 未复制。构建入口已补齐支持输入的真实副本、hash 冻结、变更拒绝及候选归档，31 项 stage host 回归通过。
3. `/private/tmp/espocket-radial-launcher-20261018-034-final` 使用 checkout 中旧的 `firmware/sdkconfig`，其 Display、System HAL 和板级外设支持被关闭，IDF 因缺少 required Kconfig 失败；没有产出成功候选。日志为 `/private/tmp/espocket-radial-final-build.log`。
4. 最终构建改用已归档候选 `c98a86687` 的完整板级配置：`/private/tmp/espocket-watchface-wifi-v2-20261017/candidate/configuration/sdkconfig`。配置复制到全新的隔离目录，不改源 checkout 的 sdkconfig，不继承该旧候选的设备验收结论。

## 完整构建与交接阻碍

板级配置构建目录为 `/private/tmp/espocket-radial-launcher-20261018-034-board`，日志 `/private/tmp/espocket-radial-board-build.log`。configure 失败于 Settings compatibility：当时已复制新的 `firmware/components/espocket_settings`，production 补丁入口仍选择旧的 `espressif__brookesia_app_settings` override，测试观察到两个不同的 Settings 目录。该失败来自共享 checkout 中尚未收敛的 Settings 迁移，没有跳过 gate、恢复旧依赖或修改已冻结输入。

此目录的 input fingerprint 为 `d151140366e0b89ad35231a45aba5aa2ee0ed12092b4b5de7d820f8e09cd164d`，没有 `candidate/manifest.json`，没有成功候选、App 大小或新的镜像 SHA 可交付。上述四个 Xtensa 编译使用该冻结副本的 Launcher 源码与头文件。

交接时，布局、手势、主题与设备 profile 共 11 个关键输入均与该冻结副本字节一致；路径到 SHA-256 的映射在 `/private/tmp/espocket-radial-launcher-source-hashes.json`，其排序紧凑 JSON 的 SHA-256 为 `d6abfda1792e7237c1a3ed915fcbf1624095efb9b944831adbb5fe671dc6b949`。该源文件集合身份不替代完整候选身份；GUI 与主题文件也包含其他会话的既有改动，不能整文件归属本任务。

后续接手者应先等待或完成 Settings 本地组件与 `build_patched_firmware.py` 的 patch-set／registry lock 规则同步，然后使用相同板级配置在**新的隔离目录**重跑 production 构建。保留本次失败目录；通过后记录 candidate manifest、App bytes／SHA 和 input fingerprint，再关闭工作票。按用户要求，后续这张票仍不执行烧录或真机验证。

在上述输入完成同步后，从仓库根目录执行以下离线命令；示例 workspace 必须尚不存在：

```bash
export PATH="/opt/homebrew/bin:/Users/jiyu/.nvm/versions/node/v22.22.2/bin:$PATH"
source /Users/jiyu/.espressif/v6.0.1/esp-idf/export.sh
python3 scripts/firmware/build_patched_firmware.py \
  --workspace /private/tmp/espocket-radial-launcher-20261018-034-integration \
  --sdkconfig /private/tmp/espocket-watchface-wifi-v2-20261017/candidate/configuration/sdkconfig
```

## 资源与证据边界

图标 leases 与隐藏投影对象继续按原已安装集合维护；此次将切组工作限制到前后两组，没有建立独立 cache，也没有把全量 reconciliation 改成第二个安装事实源。新增图标底板与中央控件由 Shell document 拥有，随文档释放。

实际显示 FPS、物理触摸、DMA／内部 RAM／PSRAM 峰值、语音与网络并发余量未测量。圆屏 host 几何与构建结果不替代这些证据。旧设备 profile 中旧列表的校准结果不适用于新布局；更新坐标仅来自资源计算。
