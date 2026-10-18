# 01 — 统一资源契约与错误验收门槛

**What to build:** 固定内存与存储的跨模块预算职责和复验要求，并阻止已知资源错误被健康快照或启动标记掩盖。

**Blocked by:** None.

**Status:** resolved

## Acceptance

- [x] 契约区分内部 RAM／DMA、PSRAM、Flash 分区、LittleFS 与 NVS，包含 Owner、现有预算入口、变更和证据要求。
- [x] 真实 DeviceTestRunner 请求／快照路径先复现资源失败仍 PASS；修复后失败且保留日志和 release 清理。
- [x] boot probe、USB 客户端和离线 CLI 共用错误分类；缺启动标记与真实失败不算通过。
- [x] 提前容量拒绝、普通遥测和协议正文不误判为资源分配失败；报告不回显凭据。
- [x] 保存的真实启动日志回放为 FAIL，即使同一日志后来包含 ESPocket started。
- [x] 完整统一检查与 Markdown 通过。

## Comments

本票不修改固件分配和设备数据。错误分类器只处理已捕获窗口的已知错误；不能替代数值余量、DMA capability、完整启动采样或整机真机验收。

## Resolution

契约、共用错误分类、三个检查入口及回归完成。完整统一检查通过，末组 199 tests、2 skipped；[历史证据与验证](../records/2026-10-17-resource-contract.md)保留数值预算和设备故障尚未验证的边界。
