# 构建期 Watch Face 转换

`convert.py` 从已获授权的本地 `.bin` 生成 Circular Shell 资源，不联网，不操作设备，不接入 Runtime 安装。当前输入 ID 为 `tiger`、`blue_arctic`、`a_clean_outline`、`batslap`，顺序来自输入清单；失败项不占成功序号。

## 来源与适配

二进制布局依据 MIT 许可的 [fbiego/esp32-lvgl-watchface](https://github.com/fbiego/esp32-lvgl-watchface/tree/7ba3a93b1d2882c4e990927f13c8b0a2bdafbf61)。固定原始 `bin2lvgl.kt` 和许可保存在 `upstream/`；转换前核对其 SHA-256。Python adapter 取代其无边界读取、随机预览和 LVGL 8 代码生成，不执行原始 JAR。MIT 许可不代表已经取得各表盘图片、字体或 `.bin` 的使用授权。

支持方形 360/412 输入；240×240 仅用于解析基准，不能进入产品 catalog。BatSlap 的 240×280 实际画布仅在输入显式指定 `layout: "circle-fit"` 时接纳，默认以整张画布的对角线适配圆的直径；当前 BatSlap 再通过显式组件编辑将漫画和两个对话框等比重排到圆内，所有文字处于安全区。其他矩形继续拒绝。保留数字时间、日期、电量、图片和纯色层，明确删除已知运动、健康、睡眠、连接和天气组件。已知 `0xfb` 点击热区明确删除，不提供原手表快捷入口。多语言仅支持连续且组元数据一致的星期组；不同语言允许使用自己的位置与字形尺寸。输入必须显式指定从零开始的 `weekday_variant`；所有候选字形均检查资源边界。未知类型、动画、模拟指针、其他多语言分组、不支持的帧组和越界资源使该张失败。实际输入与预览未通过前，不能声称它们兼容。

坐标和位图帧按统一比例缩放到 466；默认 `circle-crop` 适配方形全画布，可显式指定 `canvas_inset`（整数 0..64px）保留边缘安全区。相邻边界采用同一舍入规则，像素采用确定性的最近邻采样，再逐层圆形裁剪。每层裁去所有帧共同透明的外边框并修正坐标，合成像素保持不变。来源中的数字字体也是位图，放大不能生成原生 466 字形细节。前景黑色是否透明必须在输入中显式选择 `black-key` 或 `opaque`，首个背景层保留黑色。已知可选元数据在图像解码前剔除，不读取其无效图像指针；双零尺寸的静态占位图忽略，单边为零仍失败。非必要静态图层可在经 SHA-256 绑定的输入中用 `omit_static_components` 明确列出记录序号与理由，不能借此删除背景、动态数据或未知类型；被排除的静态图仍先做完整边界检查。预览使用固定时间 `2026-10-17 10:08:36`、电量 85%，不依赖构建时钟。

输出优先使用 LVGL 9 原生 `I1/I2/I4/I8` 调色板布局（BGRA palette + 行内高位优先的索引），只在比原始像素更小时采用。可见 RGB565 颜色与 alpha 无损保留，完全透明像素统一 RGB=0；超过 256 色时回退 `RGB565A8`（little-endian RGB565 平面，随后 A8 平面）。相同尺寸和像素布局共享同一静态 descriptor；资源 ID 仍独立。使用已有 LVGL 行解码，不新增 decoder 或整帧解码缓存，不沿用 LVGL 8 的 `LV_COLOR_16_SWAP`。显示总线的交换继续由既有 Display Owner 管理。输入最多 384 KiB、64 个组件；单层展开最多 2 MiB，每张内唯一位图展开最多 2 MiB，各张唯一展开之和最多 6 MiB，catalog 无损编码去重后存储最多 1.5 MiB。展开量不是设备同时分配量，最终仍须独立检查实际 App 分区和运行时余量。

组件修改统一放在输入清单的 `component_edits`，按原始记录序号声明并说明 `reason`：静态 `fills` 使用组件本地源像素矩形和 RGB565 填色；`position` 是透明边框裁减后的目标画布坐标，`scale` 保持等比；静态 `regions` 从源图裁出多个片段，以目标位置与宽度等比重排。动态图层不能填色或切片；未知操作、无理由、越界、非有限缩放和不存在的组件均拒绝。被修改的源资源仍先通过完整解析与边界检查，原始 `.bin` 不改写。可用 `canvas_rgb565` 声明由原生圆角背景绘制的圆形底色；与底色完全一致的整幅静态背景省去位图，仍先检查源资源。全屏和约 67% 的选择态位图一起计入原有预算。所有编辑进入输入/转换摘要与 PNG 审查门槛，不按表盘 ID 硬编码布局。

## 导入步骤

1. 在 [输入清单](../../../firmware/components/shell_circular/resources/watchfaces/inputs.json) 填入本地文件路径、真实来源、授权依据、尺寸、SHA-256 和前景透明策略。相对路径基于清单目录；未授权的文件不提交到仓库。
2. 生成到一个不存在的新目录：

   ```bash
   python3 scripts/firmware/watchfaces/convert.py \
     --manifest firmware/components/shell_circular/resources/watchfaces/inputs.json \
     --output /tmp/espocket-watchfaces-review
   ```

3. 检查各张 466×466 PNG 的圆内位置、数字顺序、色彩、黑色、透明边缘和清晰度。同时审查全屏与 `_selector.png` 小尺寸视图，通过后把产物 manifest 中该张的 `preview_sha256` 与 `selector_preview_sha256` 写回输入清单。未审查的资源只输出预览，状态为 `needs_review`，不进入固件。
4. 再生成到另一新目录。核对 `manifest.json` 中的成功项、失败原因、连续成功序号和预算，将该目录完整替换 `firmware/components/shell_circular/src/generated/`，避免遗留旧资源。空 catalog 也必须生成，不能复用上次成功结果。
5. 运行 `python3 scripts/check.py`。准备交付固件时再执行完整隔离构建和 [031 验收](../../../.scratch/031-chronos-dials-research/issues/04-watchface-acceptance.md)；仅适配资源不表示已构建或通过设备检查。CMake 检查输入清单摘要、逐资源摘要及已接受预览；资源或输入变化后必须重新生成。

输出包含 `watch_face_catalog.cpp`、像素 `.inc`、PNG 与 manifest，复用公共 [C++ descriptor](../../../firmware/components/shell_circular/include/espocket/watch_face.hpp)，不为每张表盘生成私有控制器。只有选择中的动态视图实例被创建；GUI 创建/销毁由 Shell 的既有 AppContext 管理。

## Shell 行为

长按 600 ms 进入，离开 10 px 容差取消；左右 Release 切换后立即通过 Storage worker 提交 `espocket/watch_face`。保存失败保持旧选择并显示错误。点击或 PWR 确认退出，下次 PWR 息屏；普通 Edge Back 和纵向导航在选择模式中不生效，顶部边缘 Quick Settings 继续有效。重启恢复稳定 ID，失效 ID 回退首项，不覆盖原存储值。

动态层只在 Watch Face 亮屏可见时每秒更新，图源与显隐作为同一批 binding snapshot 提交，不占用有序 SetViewSrc FIFO；仅提交接受后推进缓存，失败在一秒后重试并记录原始错误。选择态使用构建期烘焙的 312px 圆形布局，继续以同一字段映射显示实时数据；现有 Shell Owner tick 提供 200ms 淡入，确认后恢复全屏，不把离线示例时间当成运行时快照。锁定版 LVGL 在 RAM_LOAD=0 时的索引图直接缩放会空白，因此两个尺寸均按原尺寸绘制，不运行图片缩放、不启用整帧解码/截图缓存，无每张表盘专属 timer。未知电量或未同步时间隐藏对应动态层，不伪造数据。全部失败时 Watch Face 显示诊断页，选择器关闭，PWR 继续息屏/唤醒。

Exposure Decision：此次只提供 Shell 触控与 PWR 行为；不新增 Assistant 的表盘 Context、Action 或原始 GUI 操作入口。

Host 验证边界见 [测试 fixture](../../../firmware/components/shell_circular/test/support/watchface/README.md)。
