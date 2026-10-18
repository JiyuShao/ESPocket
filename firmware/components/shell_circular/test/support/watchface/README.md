# Watch Face host fixture

该 fixture 编译实际 `shell_watch_face.cpp`、`watch_face.cpp`、手势和 Overlay 模块。只替换外部 Storage、GUI 与设备边界，使用两个自有测试 descriptor；它们不冒充 TIGER 或 Blue Arctic 的实际美术资源，也不进入 firmware catalog。

`scenarios.cpp` 验证持久化、恢复、保存失败、替换/创建失败、状态刷新、PWR 确认和清理。二进制转换测试另生成自有像素 pattern，并使用锁定版真实 LVGL 头编译生成代码。host 结果不能替代授权资源预览和设备触摸验收。

另含 17 层慢 GUI 复现、批量失败后的缓存与一秒重试、选择态 200ms 淡入及确认恢复。真实 Core FIFO 的 8 项上限由跨模块 `test_image_source_backpressure.py` 运行维护补丁后的生产方法验证；本 fixture 只在 GUI 边界注入同样的满队列条件。资源绑定语法另由真实产品 parser 检查。
