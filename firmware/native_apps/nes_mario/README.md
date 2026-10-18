# 超级马里奥 Native App

这个 App 接入 ESP-Brookesia 的 NES 模拟服务，读取设备上的合法 ROM：

`/littlefs/roms/super_mario_bros.nes`

项目不包含游戏 ROM。当前圆屏设备只有单点触摸，因此使用 QMI8658 的屏幕右方向加速度控制左右移动；上半屏点击或按住映射 A（跳跃），下半屏按住映射 B（加速）。从下半屏向上滑到上半屏会保留 B 并触发 A，用于跑动跳跃。倾斜采用回差，减少轻微晃动造成的左右抖动。PWR 仍由系统处理为 Home，顶部下拉仍保留给 Quick Settings。

没有 ROM 时 App 正常打开说明页，不启动 NES、IMU 或输入 timer；添加文件后重新打开。模拟器只在运行游戏期间持有 NES Service binding，退出时先暂停、保存，再释放服务；加载／启动失败也清理。暂停和恢复会向模拟器清空真实按键，防止持续移动。Display 路由切换绑定源注册 ID，退出不覆盖较新的显示 Owner。两次 IMU 采样之间复用仍新鲜的方向，超过采样会话有效期后才使用触摸回退。

NES 使用 256×224 原生像素，居中于 348×304 的安全区域；适配 466×466 圆屏，比放大版小一圈，减少约 46% 像素及每帧传输。底部中央 `START / PAUSE` 区域（x=155–311、y=390–442）映射 Start，可进入游戏、暂停和再次开始；不会同时发送 A/B。取消 ROM 尚未接受输入时的启动即按 Start；退出时由 App 保存状态并释放 NES 显示源。设备是单点触摸，所以组合输入采用“下压 B 后上滑到 A 区”的单指手势完成。

LittleFS 读取和写入都会关闭 Flash cache，不能在 Core 的 PSRAM 回调栈上直接执行。App 的文件检查、NES 加载和存档保存在临时 12 KiB 内部栈上执行并等待结束；返回前回收线程与栈，正常逐帧运行不持有这部分内部 RAM。线程配置或分配失败会返回错误，不回退到不安全的调用栈。

产品构建将 CPU interpreter 及其高频内存访问函数放入 IRAM，NES 的两个 8 KiB worker 栈保留在 PSRAM，避免挤占音频与显示 DMA 内存。NES worker priority=7；低于后台服务的优先级实测会明显拖慢模拟，不能仅按显示优先的推断调整。严重帧超时只钳制期限到当前时刻，不额外空等一个完整帧周期。性能日志分别记录模拟帧、producer 绘制和 Panel 完成；功能可启动不等于达到可玩速度。验收与失败候选见 [028/12](../../../.scratch/028-badge-native-app-migration/issues/12-super-mario-nes.md)。

产品 NES 直接生成 16 kHz mono PCM，与实际 Audio Owner 的 16 kHz I²S 播放／录音时钟匹配；不改变共享音频硬件配置。此前 22.05 kHz 需要在 Audio feeder 中实时转换为 16 kHz，设备回溯在该转换任务中触发 Idle 看门狗，队列持续积压。此产品配置的收益与稳定性须绑定实际候选验收。
