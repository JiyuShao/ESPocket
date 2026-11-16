# Assistant 静音验收中的图像缓存与 GUI 阻塞

日期：2026-10-19。执行与设备门槛由 [009/09](../issues/09-connect-accepted-system-capabilities.md)持有；预算事实源为[资源契约](../../../docs/development/resource-budget-contract.md)与 [Firmware README](../../../firmware/README.md#runtime-绘制诊断与解码缓存)。

## 设备失败证据

`build/assistant-mario-unified-v51-on-20261020/all-apps-55b54ddd-5527-4cf0-b004-c21cf3f0f5f4/serial.log` 保留本轮原始日志。报告窗口 UTC 为 `2026-10-18T19:42:36Z` 至 `2026-10-18T19:43:53Z`；目录名不是日期证据。

设备在 94,123 ms 选择 Tiger，94,722 ms 的 step 23 完成；随后 Card 确认呈现于 96,485 ms，98,307／100,143 ms 记录输入 timeout，103,997 ms 才完成 Card Owner。晚到成功不覆盖超时失败。之后 `set_display_on` 的 GUI 锁等待 1,590,338 微秒、实际持锁 117 微秒，`message_dialog_acceptance_target` 等待 1,767,963 微秒、持锁 128 微秒。输入 worker 单一 Owner 交接修复后仍复现，因此 GUI 等待与输入 race 分开处理。

脚本保持 FAIL 并被动 drain；fixture 明确终态未观察到，不并发写入 Home／设置。安静窗口不打开 Chat，不启动录音；观察到的 10 次 PA 状态均为 off。本记录不把 PA 日志当作声学或 capture 硬件证明。

## 归因与实现

真实锁定 LVGL、产品 Tiger 资源和 8 行 RGB565 display 的 host 回放显示，每个 stripe 都重新解压完整 218,180-byte palette/index map：一帧 59 次，约 12.9 MB 解压工作。原 ImageDecodePolicy 按完整 ARGB 估算超过 512 KiB 而设置 no-cache，且 partial BIN 本身在入 cache 前返回；仅增大 cache 配置不能修复两条路径。

候选在同一 LVGL LRU 保存 compact map，以真实 data size 计费；缓存 entry 只保存参数／header 值和通用恢复回调，不保存已关闭的 descriptor 或 decoder 私有状态。每次打开重建行状态，并一直持有 entry 引用到 close。`require_full`、`use_indexed`、premultiply、stride/flush 参数不兼容时退休旧 entry；旧打开者继续有效。预算估算仅允许实际 BIN decoder 且关闭 RAM_LOAD 的 partial 路径，其他 decoder／完整变换保持完整估算。

另一个独立的上游生命周期缺陷由普通 PNG／full BIN 复现：立即 resize 对全部 pinned entry 无限重试；原 drop-all 又会销毁仍被引用的节点。候选将 drop-all 与 source drop 的退休语义统一，并让 cache 禁用后 close 仍归还引用。无需新增缓存 Owner、扩大 8 行内部显示缓冲或改输入 deadline。

## Host 证据与边界

`python3 -m unittest discover -s firmware/test/host -p 'test_image_cache_owner.py'` 执行真实 LVGL／GUI Policy；同一 CMake 编译使用 ASan／UBSan，覆盖 59 stripes 的首帧一次解压、下一帧零次、与 raw 索引图 RGB565 逐像素一致、双 descriptor 独立行状态、drop／resize 期间 pin、最后 close 释放、参数切换、完整 ARGB、缓存不足回退以及逐次 malloc 故障后恢复。独立 policy 测试同时覆盖 RAM_LOAD=0/1 与第三方 decoder 预算。

PNG 生命周期用生产 `decoder_open`／`decoder_close`，codec 边界返回确定的 RGB565 buffer；它不认证 PNG 编解码。生产 PNG 像素方法仍由既有 `test_png_opaque_decode.py` 验证。额外本地隔离测试使用真实 libpng、实际 patched PNG decode helper 与相同生产 open/close，resize 0／128 KiB、双引用、drop-all、no-cache 和 OOM 恢复均通过；原始对照在 resize 0 超过 3 秒，修复后完成。该额外结果保存在本地 `build/assistant-compact-cache-probe-20261020/`，不是新增 CI 系统依赖。

隔离 host Release 观察到整帧约 20 ms 降为首帧约 1.1 ms／热帧约 0.6 ms；这是 host CPU 比较，不是设备 FPS 或 Panel 时间。显示 flush、CLIB heap 和 codec 边界不能证明 PSRAM capability、峰值、DMA 或连续设备性能通过。

## 后续门槛

v52-On 必须按同一静音用例进行真实 A/B，核对原锁等待／输入超时、Owner 最终结果与 App 路径；失败保留。有限 fixture trace 仅供这一比较，最终普通候选移除临时 trace 并关闭验收 fixture。资源预算、云端 MCP、语音与声学效果继续按各自 ticket 验收，不能由此次 host 结果提前关闭。
