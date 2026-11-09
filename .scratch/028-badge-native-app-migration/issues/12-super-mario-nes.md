# 12 — Super Mario NES Native App

**What to build:** 将合法的《超级马里奥》NES ROM 接入 ESP32-S3 Touch AMOLED 1.75C 的 Native App，并针对 466×466 圆屏与单点触摸提供可玩的输入映射。

**Blocked by:** [09 真机玩法与无线验收](09-device-acceptance.md)。离线实现可继续检查，最终玩法与输入结论需要真实设备。

**Status:** wontfix

## Acceptance

- [x] App 注册到 System、Launcher、CMake 与 Native resource staging。
- [x] 读取 `/littlefs/roms/super_mario_bros.nes`，退出时保存到同目录的 `.save` 文件；仓库不包含 ROM。
- [x] NES 视频使用圆屏安全区域，QMI8658 屏幕右方向倾斜控制左右；上半屏为 A（跳跃），下半屏为 B（加速），IMU 不可用时边缘触摸提供移动回退。
- [x] 复用 Core 的 pause/resume、PWR/Home、Quick Settings 与 activity 语义，不接管系统导航。
- [x] Mario 输入 host 回归通过；Mario 目标在产品 System Core API 适配后单独编译通过。
- [x] 实际 ROM 加载、NES 绘制无错误，三次合成输入的启动／Quick Settings 暂停恢复／Home，以及 Water／Calculator 代表性回归通过。
- [ ] 游戏流畅度、实际像素与圆形裁切、物理倾斜方向／触摸手感、完整玩法和存档重载仍需验收；各候选速度与资源结果见颜色与速度修复记录，未达到可玩验收门槛。

## Input design

NES 原生画面保持在圆屏中心，控制不叠加在画面上。倾斜提供连续左右移动，触摸承担两个高频动作：上半屏按住 A 用于跳跃，下半屏按住 B 用于加速。由于 CST9217 是单点输入，新增下半屏到上半屏的滑动状态：B 区起手后滑入 A 区时同时保留 B 并触发 A，从而完成跑动跳跃；直接从 A 区起手仍只触发普通跳跃。倾斜左右采用进入/退出回差，避免临界值附近抖动。

## Comments

2026-10-18：[实现与离线验证记录](../records/2026-10-18-super-mario-nes.md)已记录源码入口、目标编译、host 回归和未验证的真机条件。

2026-10-18 统一接管：用户授权合入当前固件并要求查找在线 ROM。以已部署 `77f910e7c` 为基线，保留黑白 Launcher、最新图标与精灵录音；补齐 NES Service binding、暂停清键、失败清理、按注册 ID 保护显示恢复及缺少 ROM 的说明页。本仓库和当前设备备份未发现马里奥 ROM，游戏内容与生命周期集成分别验收；结果由[统一接管记录](../records/2026-10-18-mario-unified-integration.md)持有。

2026-10-18 后续：已从公开项目取得固定摘要的 ROM 并安装到设备，未纳入版本化源码。真机先暴露文件 IO 外部栈断言，再暴露 PSRAM 显示 DMA 下溢，分别增加 App 私有内部栈 helper 和真实 Panel HAL 补丁；完整 host 检查和隔离构建通过。DMA 修复镜像已烧录，但两次复位均被触摸 I²C 初始化超时阻断，待用户真正断电后继续同一套设备测试并恢复原静音设置；不将 ROM 已加载等同于游戏显示和玩法通过。

2026-10-18 断电后续：设备已恢复并捕获完整表盘，原游戏自动回归通过；游戏退出后的自动重启约 26 秒完成，Wi-Fi 和系统导航可用，原静音 Off 已恢复。帧率仍低，触摸间歇性启动故障、物理输入和完整玩法不关闭，精确证据见[统一接管记录](../records/2026-10-18-mario-unified-integration.md)。

2026-10-18 用户反馈 Mario 卡顿、偏色：真实转换函数的 host probe 已复现 NES 忽略 Display `Swap16` 字节顺序契约；性能复核确认 1.840 倍像素缩放与每帧 152 次小块 DMA 提交。颜色修复及转换／实际传输耗时的分段优化继续待做，不能把此前传输无错误的功能 PASS 当作画质或性能通过，详见同一记录的原因核查。


2026-10-18 继续修复：真实 Output 字节序、8 KiB DMA 条带批量与底部 Start／暂停输入已实现并构建；候选身份、原始反馈和后续真机结果统一记在[颜色与速度修复记录](../records/2026-10-18-mario-color-and-speed.md)。

### 2026-11-02 用户完成决定

用户确认 Badge 原生应用迁移已完成，后续不再继续；既有实现、构建和设备限制证据保留。 未完成验收不再执行；原历史证据保留，不能据此反推新的测试通过。


2026-11-04：按用户后续明确设备问题指令 `team-user-bugs-and-monitoring-20261104-01` 限定诊断Mario Loading／动画反馈；不重开已终止的完整Badge迁移范围。当前设备dfe600f18的gen5受管诊断真实触发SvcNES0相关IDLE1 watchdog，首张游戏截图未完整，Loading／动画未验；已停止后续诊断并保留原始失败及recovery预约。恢复读回又发现Pet字段差异，正在离线分类，未放宽比较器或释放。见[当日执行记录](../../039-parallel-delivery/records/2026-11-04-orchestrator-cycle.md#cycle3-真实设备失败与保留恢复占用)。后继是明确watchdog反馈与当前源码／镜像对应、限定修复和独立复验；旧完成决定及物理未验历史不回填。
