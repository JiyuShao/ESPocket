# 2026-10-17 — 表盘精简与反馈 UI 修正

## 范围与版本边界

对应 [10](../issues/10-watchface-refinement.md)。本轮移除 Space，保留稳定 ID 顺序 `tiger`、`blue_arctic`、`a_clean_outline`、`batslap`；输入原始文件不改写，Space 的仓库副本与生成资源删除。用户 Downloads 原件未改动。无有效旧 ID 时回退首项，不覆盖旧 NVS 值。

本轮继续遵守新增适配“不需要编译，到时候会找你要产物”的范围，只做源码、资源、主机检查和预览。设备仍是此前三张候选 `c98a86687`，包含 Space；本记录不代表设备已换成四张。新候选、分区余量、实际触摸、面板配色及动画流畅度由 [04](../issues/04-watchface-acceptance.md) 后续验收。

## 逐张对照

| 表盘 | 修改 | 保留 |
|---|---|---|
| TIGER | 从背景去掉无数据来源的心率、卡路里与步数图标，月日及分隔符移至居中行 | 虎头/装饰字、时间、星期、日期、电量 |
| Blue Arctic | 移除背景中的定位图钉；继续省略原纯白占位层及天气等未接入组件 | 原时间排版、日期、星期、电量及电池 |
| A Clean Outline | 双行时间等比缩小并居中；日期与星期从右边缘移至底部安全区 | 原轮廓字形和真实时间/日期 |
| BatSlap | 将原背景切为漫画和两个对话框，分别等比重排；原珊瑚底色延展为圆形底层 | 原漫画、两个气泡文字与标点、真实时间/日期/星期；不使用网上参考图替换 |

所有编辑写入输入清单的 `component_edits` 与 `canvas_rgb565`，带理由、源/目标边界与 RGB565 检查；不存在按表盘 ID 分支的 C++ 布局。新增像素继续受单张 2 MiB、总展开 6 MiB、编码存储 1.5 MiB 门槛约束。资源报告：总展开 5,030,211 bytes，编码存储 1,364,105 bytes，464 个唯一图像（含全屏和小尺寸实时字形）；展开总量不等于运行时同时占用。

## 更新失败复现与修正

用户看到 “Watch face update failed”。现有 Shell 在挂载或恢复时逐图层调用有序 `SetViewSrc`。维护补丁 018 将该 FIFO 限制为 8 项；GUI 忙时多层快照正常背压会被 Shell 当作失败，并将技术错误文字放在表盘上。

先在生产 `poll_watch_face()` 的外部 GUI 边界注入相同的 8 项满队列条件，以 17 个真实更新层最小复现：`python3 -m unittest discover -s firmware/components/shell_circular/test -p test_watch_face.py` 旧实现断言失败，确实生成了用户描述的更新失败文字。原始失败保留于本地 `/private/tmp/watchface-popup-repro-red.log`。排名第一的队列背压假设得到复现；图源解析失败、销毁/更新竞争未作为此次已证实根因。真实 Core 队列行为另由 `test_image_source_backpressure.py` 对维护补丁后的生产方法验证。

修正将图源、显隐与淡入透明度作为同一批 binding snapshot 提交，复用现有 GUI 合并机制，不扩大 FIFO、不修改上游 Core。提交接受后才推进帧缓存；提交失败记录具体错误，保留原缓存并在一秒后重试。等待时间同步采用非模态状态提示，短暂保存失败提示三秒后消退。异步接受不等于绘制成功，实际 GUI Owner 仍负责资源错误日志；host 通过不能证明真机像素已通过。

## 原生绘制核对与选择策略

直接对索引图应用 LVGL zoom 的尝试没有保留：锁定版 LVGL、RAM_LOAD=0、RGB565 8 行 partial buffer 的真实 host 渲染，16×16 红/绿测试图正常绘制 256 像素；zoom=128 后为 0 像素（全空白）。以构建期生成的 8×8 图形按原尺寸绘制，则准确得到 64 像素、上半 `f800`、下半 `07e0`，圆外测试点保持黑色。原生测试产物保留在本地 `/private/tmp/espocket-watchface-lvgl-render/`，失败与成功日志分别为 `/private/tmp/watchface-lvgl-render-probe.log`、`/private/tmp/watchface-lvgl-render-baked.log`。

因此最终不使用连续运行时图片缩放，改为构建时烘焙两个尺寸、切入缩小布局后短暂淡入。两个尺寸的预览摘要分别审查；平面底色使用原生圆形背景，Blue Arctic 已清除图钉后的纯黑底不用整幅空位图。全屏和选择态像素共同通过原有 Flash 与展开预算，不新增运行时整帧缓存。

## 选择与通用反馈

选择器沿用 600ms 长按、移动取消、Release 切换、立即持久化与点击/PWR 确认。进入时为 312px（约 67%）圆形预览，确认时恢复全屏；名称和操作说明作为页面内容，不再借用深色矩形提示框。选中布局与字形在构建期等比缩小，200ms 淡入使用既有 50ms Shell Owner tick，无每张表盘专属 timer。全屏/选择态均使用实际同步时间与电量，不显示固定示例时钟。

系统状态提示与 Loading 统一放到顶部中央安全区；通用确认弹窗居中，使用同一主题表面、边界、24px 圆角与间距家族。确认按钮最小 48px，危险操作仍用危险色。表盘选择文字使用专门的主题颜色，保证黑色图面上的浅/深主题可读性。新规范见[通用提示与弹窗](../../../docs/design/product/10-system-feedback.md)，不改变请求身份、Quick Settings、PWR、息屏和优先级语义。

本地 `build/watchface-refinement-20261017/preview.html` 与 `comparison.png` 提供离线布局对照。HTML 为源码布局演示，非设备截图；原始产物不作为 records 文件提交。

## 验证

转换专项 13 项与 Shell 生命周期 1 项通过；真实 GUI parser 4 项、真实 Core FIFO 1 项通过。原生 LVGL 的原尺寸/直接缩放/预缩小绘制已按上文核对。

首轮全仓 firmware 检查通过，但 Markdown 门槛未过：本轮新产品文档缺必需章节，以及并行宠物产品页含指向 Effort 的跨层链接。已补齐章节，素材事实的链接保留在 Effort 中；产品页移除错位链接而保留角色清单。该轮失败日志保留于 `/private/tmp/watchface-refinement-all-checks.log`。最终 `python3 scripts/check.py` 复验退出码为 0，Markdown 427 个文件、Shell 28 项和其余组件检查全部通过；跨模块 200 项通过、2 项按既定环境条件跳过（207.333 秒）。日志保留于本地 `/private/tmp/watchface-native-all-checks.log`。资源验证器与 `git diff --check` 通过。没有执行 ESP-IDF 完整构建或设备操作。

## 当前资源身份

- 输入清单 SHA-256：`1f4a7875a4f4905bc95dcd25dd8768be8907dcac669477fba14f1b660d518255`。
- 转换器 SHA-256：`3a26b1aa9d1f7c7a69ee315cc260e618d39addb9fca89113af1544bc87a30154`。
- 生成 manifest SHA-256：`aaf02b1d1888f775d964ae7b5b775158406055b7a039d13bf76fc0943ff8d146`。
- 全屏和选择态的逐张 PNG 摘要见输入清单，所有 `.inc`、PNG、catalog 的摘要由生成 manifest 固定；完整 firmware identity 尚未生成。

## UI 二次调整：底部 Loading 与轻量弹窗

用户否定首版视觉，并确认 Loading 放底部更合适。本节取代上文首版的顶部 Loading、描边与 24px 面板参数；此前记录保留为历史。

Loading 改为底部中央无描边小胶囊，20px 转圈、18px 文字，按屏高留出约 10% 边缘距离；继续不拦截触摸。状态提示保留顶部，但缩至 264×44px、16px 字号，去掉描边。确认面板为 308px 宽、32px 圆角、24px 留白，主文 20px、补充说明 18px 弱化颜色、按钮高 48px。普通按钮依据公开 role 最多突出一个主要操作：优先 Accept/Yes，回退首个 Action；其余为低强调表面，Destructive 保留危险色。Question/Information 不再以 ASCII 前缀装饰主文，Warning/Critical 仍保留警示标记。

产品规范与同一路径的交互预览同步更新。Chrome 浅/深主题截图已核对，底部 Loading、正文及按钮均在圆屏内；本地原始视觉证据为 `build/watchface-refinement-20261017/feedback-qa.png`。这仍为源码布局预览，不能代表 LVGL 面板像素或帧率。二次调整后的 `python3 scripts/check.py` 退出码为 0：Shell 28 项、其余组件及跨模块 200 项通过（跨模块 2 项按既定环境条件跳过，206.205 秒）；Markdown 429 个文件通过。日志为本地 `/private/tmp/watchface-feedback-v2-all-checks.log`。预览脚本语法与 `git diff --check` 通过。没有完整固件构建或部署。
