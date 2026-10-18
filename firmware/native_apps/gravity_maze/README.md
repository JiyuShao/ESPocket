# 重力迷宫

重力迷宫复刻 Badge 原作的圆形滚珠玩法：滚珠受倾斜加速度推动，撞击内圈反弹，进入洞后生成下一个洞。板级适配通过共享 I²C 接入锁定版 QMI8658 驱动。传感器未就绪或失败时显示“倾斜不可用 · 触摸控制”，触摸是明确的降级输入，不会伪造 IMU 样本。

`espocket_imu::Source` 是 App 消费的最小能力边界。它规定加速度单位为 mg、陀螺仪单位为 dps、时间戳为微秒，样本带有 generation 和有效性。板级 Owner 负责总线、驱动和采样资源；App 不初始化 I2C 或读取 raw driver data。暂停和停止会释放采样使用权，读失败会回退到触摸并限频重试；过期、重复、倒退与无效样本不会进入玩法。

板级屏幕投影由 `espocket_imu` 提供，App 以首个有效样本建立本次参考方向，参考差值仍为 mg，不把加速度当作角度。触摸降级按屏幕 x/y 同向控制。物理采用 5 ms 固定步、最多 100 ms 追赶；暂停清除余数与触摸状态。GUI 只更新像素位置或文本发生变化的对象。

Host tests cover elapsed-time slicing, bounded catch-up, rim reflection, hole scoring, held touch, cancellation, and pause/release gating. They cannot establish real axis direction, drift, sensor presence, or frame rate; those remain in the device acceptance ticket.
