# 02 — 修复 Wi-Fi 启动内部 RAM 缺口

**What to build:** 修复真实旧固件内部 RAM 不足导致 Wi-Fi 10 个 RX buffer 仅分配到 8 个的问题，同时验证表盘等既有路径。

**Blocked by:** [01 资源契约与错误门槛](01-contract-and-resource-errors.md) 已完成；设备已连接。

**Status:** resolved

- [x] 对照旧镜像 `5b8076f76` 的真实启动日志，确认资源错误不能被后续启动成功覆盖。
- [x] 调整真实 Display Owner 装配：双缓冲每块低于 16 KiB，释放内部 RAM；保留 Wi-Fi RX/TX 与现有线程栈预算。
- [x] 启动记录 internal／internal DMA／PSRAM 的 free、minimum（适用池）与 largest；各 capability 的池可能重叠，不求和。
- [x] 运行生产源码 host 回归、完整隔离构建并记录静态资源与分区余量。
- [x] 仅刷 App，保留 NVS／LittleFS，保持静音；启动全窗口无资源失败，10 个 RX 缓冲完整初始化。
- [x] 在同一镜像完成至少三轮启动与 Wi-Fi 列表扫描；记录连接／校时结果和未验证事实。
- [x] 复验 Watch Face 切换、Quick Settings、Native／Runtime 页面与自绘 App；记录内存证据和输入限制。

## 当前结果

原始日志与错误分类依据见 [首轮记录](../records/2026-10-17-resource-contract.md)。16 KiB 单块 DisplaySource 预算回归在原 24 行实现上失败，改为 16 行后通过；466px RGB565 下两块共节省 14,912 bytes。完整固件与真机结果待补，不将理论节省视为最终安全余量。

首轮合并候选已初始化全部 10 个 RX 缓冲，但 Shell 表盘引用错误使启动失败；该失败与数值采样见 [修复记录](../records/2026-10-17-wifi-startup-memory.md)，最终验收不能复用这次失败。

## Resolution

2026-10-17：候选 `c98a86687` 完整构建、统一检查、仅 App 刷写和 hash/identity 验证通过。三轮从复位开始的日志均 RX=10、取得 IP、无已知资源失败；后续热点扫描分别 14/11/9。三张表盘与重启恢复、三轮 Native/Runtime 和 Water 自绘/Quick Settings/Home 回归通过。详见 [修复记录](../records/2026-10-17-wifi-startup-memory.md)。不曾播放音频；Sound 因 ES8311 I²C 错误禁用，未证明 Mute ON。该独立发现、物理触摸/声音与整机所有场景的数值安全余量不随本票关闭。
