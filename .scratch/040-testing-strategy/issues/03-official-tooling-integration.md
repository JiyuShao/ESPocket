# 03 — 官方 C++ 与真机工具接入

**Status:** needs-triage
**Blocked by:** [02 统一 profile 与报告编排](02-test-orchestrator.md)

## Scope

按官方工具分工接入 Unity/CMake、pytest 和 pytest-embedded。保留 ESPocket 的业务断言、Test Adapter、snapshot 和证据分类；QEMU 只作为可选 smoke。

## Acceptance Criteria

- [ ] 组件 C++ 测试有明确的 Unity/CMake 目标或记录不适用原因。
- [ ] 跨 Owner 流程由 pytest 编排，业务断言仍使用 ESPocket 术语。
- [ ] pytest-embedded 能管理指定板卡的烧录、复位、串口、日志和 cleanup。
- [ ] 现有 USB Test Adapter 被封装为 fixture，命令和能力协商不被重写成猜测。
- [ ] QEMU smoke 的报告明确不包含显示、触摸、音频、I²C 或帧率证据。

## Resolution

尚未实施。

### 2026-11-02 用户暂缓决定

用户明确暂缓该测试平台范围。移出当前派工，未来重新启用时再做 triage。
