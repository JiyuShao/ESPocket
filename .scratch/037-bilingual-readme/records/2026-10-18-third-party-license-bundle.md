# 第三方许可证收录记录 — 2026-10-18

所属 [04 — 收录第三方许可证与版权声明](../issues/04-third-party-license-bundle.md)。用户要求补齐已有许可证的材料。

## 范围与来源

- [许可证指南](../../../LICENSES/README.md)说明主要使用条件；[完整索引](../../../LICENSES/INDEX.md)链接每份文件；[清单](../../../LICENSES/manifest.json)记录来源、版本、字节数、SHA-256 与依赖输入哈希。
- 以本地已物化的 52 个 managed components、ESP-IDF v6.0.1、已有适配与参考代码、Hello app 的 npm 锁文件为来源。npm 锁定 77 条包记录，其中 62 条在当前主机安装，15 条平台可选包未安装；未将后者假称为已收录原始文件。
- 收录文件名可识别的 LICENSE、LICENCE、COPYING、NOTICE、COPYRIGHT、OFL 等文件，并补充 FreeType BDF/PCF README、zlib/HarfBuzz/hash 模块声明，以及 Nofrendo、QuickJS port 和 FreeType 的源码头。保留原始字节；上游 Markdown、reStructuredText 原文分别使用 `.md.txt`、`.rst.txt` 后缀，避免作为本仓库编写的文档参与结构检查。
- 补充标准 BSL-1.0、GNU Library GPL v2、CC BY 4.0 原文；发布方 URL 与下载哈希保存在 [sources.json](../../../LICENSES/standard/sources.json)。Apache-2.0 标准文本复制自锁定 Brookesia 组件附带原文。
- 9 个已安装的 Brookesia npm 工具只声明 Apache-2.0，未附 LICENSE；另一个平台二进制工具只声明 MIT。清单保留包声明及可用作者／仓库元数据，不虚构缺失的版权行，也不拿仓库最新版许可冒充锁定包的随附文本。

## 许可边界

1. Montserrat、思源黑体、Font Awesome 字体的版权及 OFL 原文已保留；ESPocket CJK 的子集命名、来源与原有 OFL 不变。Font Awesome 的 SVG/JS 图标与其他代码分别适用 CC BY 4.0 与 MIT，不能统一视作 LVGL MIT。
2. ESP-SR 的实际文本是限定 Espressif 产品使用的 ESPRESSIF MIT License，不能简写为无限制标准 MIT。
3. FreeType 明确选择 FTL；补充版本对应的 1996–2026 版权致谢以及嵌入模块自己的声明，同时保留上游双许可选择说明及 GPLv2 文本。
4. Brookesia NES 的 wrapper 是 Apache-2.0。Nofrendo 的 `license.nofrendo.txt` 只有作者致谢；源码头指定 Library GPL v2，而 `src/nofrendo/COPYING` 实际为 GPL v2。两者均收录，并保留官方 Library GPL v2 原文；本次不裁定冲突适用结果，也不认定二进制分发义务已履行。
5. 宝可梦、Chronos 表盘和外部 AI Chatbot／Calculator 应用包的授权不因本次收录而成立。表盘内嵌字体也未被 LVGL 字体许可覆盖。现有素材不删除、不重新授权；详细来源继续由[第三方说明](../../../THIRD_PARTY_NOTICES.md)持有。
6. LVGL 随附的 XML 规范许可允许 LVGL firmware 使用，但对公开编辑器、转换器、生成器等工具另有限制。原文与编辑器许可指引一并收录，不将其误套为 LVGL 库的 MIT，也不据此断言项目使用了这些可选内容。

## 检查

- 共收录 **230 份许可／声明文件、1,503,030 字节**；文档与清单计入后 `LICENSES/` 共 234 个文件。
- `python3 scripts/licenses/collect.py --check` 通过，校验全部副本的字节数、SHA-256 与三个依赖输入文件的哈希。
- 本地文件副本逐字节与原始来源比较，源码头声明与原文件前缀比较，通过。官方标准原文使用保存的发布方 URL 与下载哈希校验。
- 每个已物化 managed component 均有收录文本。清单无重复目标，目录没有清单之外的遗留副本；所有收录文件均未被 Git 忽略。为保留上游 `lib/` 路径下的声明，根 `.gitignore` 增加仅针对 `LICENSES/` 的例外。
- 相同输入再次生成，`manifest.json` 与 `INDEX.md` 哈希完全一致。
- `python3 scripts/docs/check.py --markdown` 通过，检查 503 个 Markdown 文件。
- 本次路径的 `git diff --check` 通过。全仓检查另报告其他会话正在修改的 `firmware/sdkconfig.defaults:111` 末尾新增空行；本轮未改动该文件，也未为消除空白问题改写上游许可原文。

此次只修改文档、许可副本与维护工具；未构建、刷机或连接设备。此检查不是全量源码版权审计、二进制 SBOM 或再发行合规结论，锁文件或源码更新后仍需审查新的许可与声明。
