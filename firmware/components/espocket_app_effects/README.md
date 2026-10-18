# App 短音效适配

泡泡纸与打砖块共用 `espocket::ShortEffect`，由调用方提供唯一音源名称。适配仅负责 1–130 ms 方波 PCM 经既有 Audio Service 播放，不提供 App 生命周期、玩法或音频仲裁状态机。

方波音色改编自锁定 [The-Badge 来源](../../native_apps/badge/README.md)，保留其 [MIT 授权](../../native_apps/badge/upstream/LICENSE)。

沿用 AudioDecoder Source/RequestOutput/OpenStream，只有真实 Audio Owner 原子确认空闲时才选择来源。静音、占用和服务错误均跳过；一次最多一段音效，16 kHz stereo、12 KiB 队列、零入队等待，不改变系统音量。`poll()` 异步检查借用缓冲释放及尾部时间，`close()` 在暂停/停止时释放 stream、output、source 和 binding。

两种适配在读取静音前均持有自己的 `AudioPlayback` binding，按真实 Service 生命周期启动已注册但停止的控制服务，加载系统静音与音量；不能依赖 Settings 或其他 App 仍在运行。binding 保持到本次音效清理，失败、静音或未知状态也立即释放；先释放自己的解码流，再释放控制服务，不常驻额外服务。

PCM 与独立完成时间由 release callback 保留，回调不访问 App 或适配对象；旧完成回调不能关闭后续音效。调用方在自己的 App Owner 上串行调用，提供唯一名称，不建立额外线程。Host 测试执行生产适配方法，覆盖忙/静音、部分失败清理、缓冲寿命、尾部计时、迟到回调和不同调用方音源身份；实际声音仍需真机验证。

Circular Shell 的精灵叫声使用 `espocket::PcmEffect`，直接借用固件生命周期内不可变的 signed 16 bit、16 kHz mono PCM；最多 96,000 bytes／三秒，一次只播一条。流队列准入上限取本条音频的实际字节数，不预分配整段 PCM RAM 副本；Audio Owner 的既有 feeder 声道转换适配设备输出。它复用相同的 Audio Owner 原子空闲准入和系统静音／音量；静音事实未知、服务不可用、忙或分配失败均保留无声视觉反馈。`poll()` 在借用释放及播放时长之后留 100ms 尾部，缺少完成通知时在本条时长加一秒后清理，最长约四秒；`close()` 只关闭自己的 source，不停止其他 Owner。Shell 离开、选择器和息屏负责及时调用清理，callback 仅持有独立原子完成时间。
