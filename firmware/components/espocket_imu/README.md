# 板级 IMU

Native App 通过 `Source` 或 `SamplingSession` 消费加速度和角速度，开发契约见 [设备输入 API](../../../docs/development/device-input-api.md)。

当前 Waveshare ESP32-S3 Touch AMOLED 1.75C 使用 Board Manager 的共享 I²C，总线名称和传感器地址属于板适配。锁定 `waveshare/qmi8658` 2.0.0，Git commit、原文件摘要和 Apache-2.0 来源见 [来源锁](../../native_apps/badge/upstream.lock.json)，原许可保留在 [upstream/license.txt](upstream/license.txt)。本组件只编译锁定驱动的实际函数，不调用其未实现的单位专用声明。

`qmi8658_bounded.c` 在唯一编译单元内把厂商驱动的一秒 I²C 事务等待适配为 20 ms，原始驱动字节不改动。采样为 125 Hz，加速度量程 4 g、陀螺仪量程 512 dps；未使用陀螺仪的消费者不会开启该通道。读取按调用发生，没有遗留采样线程或回调。`SamplingSession` 在单次读取错误后清除可用状态并保留使用权，连续一秒没有有效进展才重建，避免短暂失败反复触发初始化；每笔事务上限保持 20 ms。错误解除时保留实际资源引用供重试，不能虚报断电已确认。

Host 测试编译相同适配和驱动，以寄存器级传输替身覆盖单位、共享使用权、旧样本、部分失败与清理；真实板地址、读数、轴向、噪声和耗电仍需设备验收。
