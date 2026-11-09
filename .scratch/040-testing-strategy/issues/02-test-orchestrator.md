# 02 — 统一 profile 与报告编排

**Status:** needs-triage
**Blocked by:** [01 发布测试策略与需求矩阵](01-testing-strategy-and-matrix.md)

## Scope

增加显式 `host`、`build`、`device`、`release` profile 的编排入口，复用现有入口，不隐式连接设备、刷写、清除 NVS 或把不同证据层混成一个 PASS。

## Acceptance Criteria

- [ ] Host profile 在无设备环境运行静态、组件、Host 链路和协议模拟。
- [ ] Build profile 绑定锁定依赖、完整候选构建和 artifact manifest。
- [ ] Device profile 要求显式 device ID、端口、镜像 identity、profile 和数据条件。
- [ ] Release profile 汇总六层结果、人工待办和未运行项，不能降级证据限制。
- [ ] 失败 attempt 不被覆盖，报告 schema 可被 CI 和本地复用。

## Resolution

尚未实施。

### 2026-11-02 用户暂缓决定

用户明确暂缓该测试平台范围。移出当前派工，未来重新启用时再做 triage。
