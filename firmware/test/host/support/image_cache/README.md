# Image cache Owner host fixtures

`test_image_cache_owner.py` 在隔离目录准备真实 LVGL、GUI ImageDecodePolicy 和 ESP decoder，单次 CMake 构建这些用例。除观察解压次数及 allocator fail-once 外，不改写被测 cache、decoder 或 Policy 方法。

- `draw.c` 使用产品 Tiger 资源、466 × 466 RGB565 和 8 行显示缓冲，要求第一帧仅一次整图解压、下一帧复用，并与未压缩索引图逐像素比较。
- `lifetime.c` 检查两个打开者各自的行缓冲、source drop、全量 drop、禁用缓存、参数不兼容、变换完整 ARGB、缓存不足回退与普通 BIN 缓存。
- `oom.c` 在真实 `lv_malloc`／`lv_malloc_zeroed` 路径逐次拒绝一次分配，覆盖 decoder、draw buffer、cache entry、RB/LRU node、命中恢复和行缓冲；失败后重试并检查 map 释放。
- `binding.c` 验证 compact 预算只适用于真实 partial BIN decoder，不能套给同样 header 的第三方 decoder。
- `png_lifetime.c` 执行准备后的生产 `decoder_open` 与 `decoder_close`，PNG codec 边界返回确定的 RGB565 buffer；它验证缓存所有权，不验证 PNG 编解码。真实 PNG 方法的像素／alpha／失败回归由 `test_png_opaque_decode.py` 持有。全量真实 libpng 的额外本地结果见本轮问题记录。

显示 flush、CLIB heap 和不支持的非 PNG codec 是 host 边界。保留实际 draw-buffer 分配入口；不把故障注入器放入产品补丁。ASan／UBSan 检查有效生命周期，不能认证真机 PSRAM capability、压力峰值、DMA 或声学效果。`owner.cpp` 只将真实 C++ Policy 接口暴露给 C fixtures。
