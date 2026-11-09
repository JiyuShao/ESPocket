# 04 — Product Candidate 与 Test Image

**Status:** needs-triage
**Blocked by:** [01 发布测试策略与需求矩阵](01-testing-strategy-and-matrix.md)

## Scope

定义两类固件的输入、配置、manifest、构建目录和报告边界。Test Image 可打开诊断、故障注入和 sanitizer；Product Candidate 必须用真实产品配置独立验收。

## Acceptance Criteria

- [ ] 两类镜像有不可混淆的 identity、manifest 和 artifact 命名。
- [ ] Test Image 的额外能力和差异写入 manifest，不能被报告标成发布证据。
- [ ] Product Candidate 使用全新构建目录、真实资源和锁定补丁输入。
- [ ] 设备报告严格匹配期望镜像 identity 和分区/数据条件。
- [ ] 故障注入测试不能改变 Product Candidate 的物理性能和声学结论。

## Resolution

尚未实施。

### 2026-11-02 用户暂缓决定

用户明确暂缓该测试平台范围。移出当前派工，未来重新启用时再做 triage。
