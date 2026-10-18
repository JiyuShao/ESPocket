# 04 — 收录第三方许可证与版权声明

Sequence: 04

**Status:** resolved

**Blocked by:** 无

## Scope

按用户“有许可证的都帮我加上”的要求，收录已物化软件依赖、字体、SDK、工具与本地适配的许可证原文及版权声明，补齐双语入口与维护方式。不为权利未确认的素材编造许可，不修改 firmware 或连接设备。

## Acceptance Criteria

- [x] 保存已找到的许可原文与版权声明；清单记录来源、版本、字节数及 SHA-256。
- [x] 覆盖 Montserrat、Source Han Sans SC / ESPocket CJK、Font Awesome 字体及相关条款。
- [x] 记录 ESP-SR 限制、FreeType 的 FTL 选择及 Nofrendo 源码头与 COPYING 不一致。
- [x] 区分已附许可、仅声明许可、未安装平台包与未确认素材授权。
- [x] 双语 README 和第三方说明链接许可证索引及维护入口。
- [x] 副本与原始来源逐字节校验、生成稳定性、Markdown 和本次范围 diff 检查通过；全仓其他修改的空白问题单独记录。

## Resolution

已收录 230 份许可／声明原文，覆盖 52 个已物化 managed components、SDK、本地适配、字体及 npm 开发工具。双语入口、许可边界与可重复收集／校验命令已补齐。副本来源比对、稳定再生成、忽略规则及 Markdown 检查通过；全仓 diff 的其他修改问题与授权未确认材料见[许可证收录记录](../records/2026-10-18-third-party-license-bundle.md)。不改变其他图集补拍票的状态。
