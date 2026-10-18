# 追加 Watch Face 适配与 BatSlap 原图

日期：2026-10-17。用户追加 A Clean Outline、BatSlap、Blue Arctic，并明确不需要本次编译；随后要求查找 BatSlap 更完整的网上图片。此记录不代表完整固件或设备验收。

## 输入

用户 Downloads 中的原文件未修改；新增两个工作副本保存于 Shell 的 `resources/watchfaces/source/`。

| ID | 输入 bytes | SHA-256 | 实际画布与星期 |
| --- | ---: | --- | --- |
| a_clean_outline | 376678 | `3cd3c3967d0fa46a2d322e9d3296dd42d7e18634831f149b735bdc0c46acc428` | 360×360，选原始第 1 组俄文 |
| batslap | 96362 | `590f796a2356703eea808d131f03eb0e4fedb101f80b355f0fc80209ada5704c` | 240×280，选原始第 1 组英文 |
| blue_arctic | 304270 | `0e5e4178380bd34457983940cba091e5cf64272db15563d3d3321eacd0e46513` | 与首批原文件完全一致，复用既有项 |

输入来源由用户文件及各自内容 MD5 对应的 Chronos 分享页关联；MD5 只用于页面关联，输入完整性仍使用 SHA-256。BatSlap 的 [Chronos 页面](https://chronos.ke/dials?share=0c5731999ed4308c631b42f951b7d3d7) 显示作者 PoiSn、HW22、240×240；实际背景资源为 240×280，页面内嵌预览为 240×283。适配使用实际像素与记录边界，不将目录尺寸当作二进制保证。

## 转换规则

- 两个输入各有 11 条记录，无动画、点击或模拟指针。星期多语言记录的坐标和字形尺寸不同；共享组的类型、flags、auxiliary、language 必须一致，每个备选仍单独检查画布和 payload 边界。
- BatSlap 显式指定 `circle-fit`：以画布对角线缩放到 466px 圆的直径，居中保留整张矩形，不拉伸，不从原始漫画进一步裁剪。其他未声明布局的矩形继续拒绝；240×240 方形仍只作解析基准。
- A Clean Outline 使用明确的 5px 画布内缩，避免右侧日期落在圆外；动态字形、日期和俄文星期沿用原始图案。
- 每层只裁掉所有帧共同透明的外边框，修改同层坐标保持合成像素；重复位图的展开预算按每张内的唯一像素和尺寸统计，单层与每张唯一展开仍分别不超过 2 MiB，总展开不超过 6 MiB，无损编码后的全 catalog 仍限制 1.5 MiB。此预算是转换侧界限，不是设备 RAM 测量。
- 旧三张预览摘要必须保持不变；新增预览审查后才回写 SHA-256 并进入选择器。输入顺序为 TIGER → Space → Blue Arctic → A Clean Outline → BatSlap。

## BatSlap 完整原图参考

找到 [Imgflip 完整模板页面](https://imgflip.com/memetemplate/Batman-Slapping-Robin)，其公开图像为 [400×387 JPG](https://i.imgflip.com/9ehk.jpg)。比用户 `.bin` 中 240×280 的纵向漫画裁剪保留更多双侧人物与对话框；方向、配色和空白对话框与原表盘不同，并非原表盘的高清原稿。

下载工作副本为 [batslap-full.jpg](../../../firmware/components/shell_circular/resources/watchfaces/references/batslap-full.jpg)。它只作为用户要求的完整构图参考，不注册为额外表盘，也不把网上模板的空白对话框当作原 `.bin` 的动态时间布局；当前 BatSlap 仍保留原漫画表盘的 “WHAT TIME IS IT?!” 与真实时间/日期图层。

参考图 SHA-256 为 `54ed8ce2950f5f3e7fb8f8dca320396fa4fd3caa82eba05ea840f55ba65cc1a8`，来源页面声明尺寸与实际 JPG 均为 400×387；未找到可以核实是原 BatSlap 风格的更高清完整稿，不把此模板称作原作者高清资源。

## 结果与未验证项

五张均已通过转换预览门槛，成功序号连续为 0..4。唯一位图展开之和为 5,044,740 bytes，无损编码去重后为 1,564,453 bytes（320 张唯一图像），低于原有 1,572,864 bytes 存储上限，距此转换侧上限剩余 8,411 bytes；比原三张 catalog 增加 369,871 bytes。此余量不代表完整固件 App 分区剩余量。旧三张 PNG 摘要不变，透明留白裁减与资源共享没有改变已有合成像素。

| 新增预览 | SHA-256 |
| --- | --- |
| A Clean Outline | `2555b0bd673a9726f6ec1790ff1413069a650301214872ffe8a23dfadc5e0839` |
| BatSlap | `5586caaca2768ce1844961a77b956163674a1762e35858513b07361e0951e435` |

转换专项 10 项通过，新增覆盖独立语言布局、矩形显式准入与完整角点、透明边框裁减的逐帧合成一致性和重复位图预算。`python3 scripts/check.py` 退出 0，全部 host checks 通过；其中跨模块组为 200 项、跳过 2 项。生成资源 verifier（包含 adapter 摘要）通过；`python3 scripts/docs/check.py --markdown` 与 `git diff --check` 通过。原始主机检查日志保存在本机 `/private/tmp/espocket-watchface-additions-all-checks.log`。

本次不运行 ESP-IDF 构建、不生成新的固件候选、不打开串口或刷机；完整构建、真实 App 分区、启动余量与五张表盘的设备显示/交互继续由 [04](../issues/04-watchface-acceptance.md) 持有。
