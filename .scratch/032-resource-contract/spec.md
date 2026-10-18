# 系统内存与存储约束

Sequence: 032

Status: resolved
Blocked by: None.

## Problem Statement

内存与存储约束散在产品 README、构建选项、Owner 补丁与局部测试；增加功能后，即使页面和 Home 正常，其他能力仍可能因内部 RAM、PSRAM 或文件系统空间不足失败。设备检查原来只拒绝 panic／协议错误，普通资源错误可能被健康快照或启动完成标记掩盖。

## Solution

建立跨 System、Shell、App 与 Service 的资源开发契约；保留真实 Owner 的分配与容量准入。共用普通路径资源错误判定，接入 USB 客户端、boot probe 和离线日志检查；缺少数值测量时明确保持资源预算未验证。

## User Stories

1. 开发者新增 App、资源、线程或缓存时，能找到资源归属、现有预算入口与复验要求。
2. 设备有内存／存储错误时，本次检查不会因页面正常或后续启动标记而报告通过。

## Implementation Decisions

- 内部 RAM／DMA、PSRAM、Flash 分区与 LittleFS／NVS 分别记录；free、largest block、峰值和保留空间不混作一个总剩余数。
- 长期契约写入 docs/development，架构只记录 Owner 不变量，历史事实归 records。
- 复用现有测试客户端与 boot probe，不增加资源管理器，不修改 managed_components。
- 日志分类只识别已知资源失败，不凭没有错误日志声明数值预算通过；提前容量拒绝继续属于正确准入行为。

## Testing Decisions

- 先在真实 DeviceTestRunner 的请求／快照路径重现资源错误仍 PASS，再验证修复和失败清理。
- 实际 boot monitor 回归要求此前错误不能被后续启动标记覆盖；离线 CLI 覆盖错误、缺标记、干净日志与不泄露日志正文。
- 用已保存的真实失败启动日志回放；运行完整 host checks 与 Markdown 检查。

## Out of Scope

分区迁移，以及宣称当前整机全部场景的安全余量阈值。后者必须在明确镜像与设备条件下完成；当前新增 02 仅修复已证实的启动 RAM 缺口并复验受影响路径。

## Tickets

1. [统一资源契约与错误验收门槛](issues/01-contract-and-resource-errors.md)
2. [修复 Wi-Fi 启动内部 RAM 缺口](issues/02-wifi-startup-memory.md)

## Further Notes

[资源契约](../../docs/development/resource-budget-contract.md)；[历史故障与验证结果](records/2026-10-17-resource-contract.md)。

## 首轮契约完成记录

统一资源契约与已知错误门槛完成，真实 DeviceTestRunner 红灯／绿灯、boot monitor 回归、真实失败日志回放、完整 host checks 与 Markdown 均通过。整机数值余量与当前内存不足修复不在本票验收范围内，不因工具通过而声明设备资源健康。

## 新增执行范围

用户引用 Wi-Fi 排查会话并要求本会话顺手修复。02 与 031 三张表盘共用一个隔离固件候选，完成启动、扫描、时钟和显示切换复验；不重复刷写旧候选。

## Resolution

资源契约与 Wi-Fi 启动 RAM 缺口修复完成。最终候选 `c98a86687` 的三轮完整启动/热点扫描、表盘与静默 App 回归、数值采样及所有保留失败见 [修复与验收记录](records/2026-10-17-wifi-startup-memory.md)。只证明受测范围；未测的整机安全余量、物理/声音路径，以及新发现的 ES8311 I²C 异常保持明确限制，不扩大完成范围。
