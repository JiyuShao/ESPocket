# 009/03–05 统一 Owner 语义决定

日期：2026-11-10  
授权指令：`tech-lead-20261110-009-unified-owner-semantics-01`

## 已确认规则

- 统一术语为“系统准入”“请求关联”“Invocation”“Owner 执行”。
- `Display Service` 是亮度唯一 Owner；Assistant、Settings、Shell 只是调用方，共用同一 Owner seam。
- System 只负责系统准入和一次性请求关联，不保存亮度状态、不直接写硬件、不建立全局 Invocation Manager。
- 同一资源的读写经过 Owner 执行序列；不同资源可并行。
- 亮度绝对设置允许 pending supersession：未提交的旧 Invocation 被新请求替代，终态 `Cancelled`，reason `superseded_by_newer_invocation`；已提交操作不回滚，保留真实结果。
- 设置必须报告 `requested/effective/observed`；提交后无法读回返回 `Uncertain`，不自动重试。

## 明确排除

本决定不新增 Native/Runtime capability、语音 Provider、设备刷机或远程写入范围，不重做 009/01–02。Settings Native App、Shell 和 Assistant 只能作为同一 Display Service seam 的调用方。

## 03–05 当前准入对账

- 03 依赖 02；当前实现仍是 `double` 输入、单一 observed 结果，且 BOOT source mapping 仍缺产品侧证据。统一 Owner 决定解决了先前“10-18 分工/公开契约待确认”的产品决策缺口，但不自动证明 BOOT 接线或 API 已实现。
- 04 依赖 03；当前票据仍 `needs-triage`，需将 trusted request association、一次性系统准入和调用方边界落到实现契约。
- 05 依赖 04；当前票据仍 `needs-triage`，需补 pending supersession、提交前取消与提交后真实结果/Uncertain 的 Host 验收。
- 03–05 目前没有 ready-for-agent claim；本记录先完成真实契约回填，随后只派发独立 source/Host 实现范围。设备、Provider、Native/Runtime capability 均不进入该派工。

## 剩余不确定项

1. 产品 board component 中 BOOT 的运行时采样与下载模式边界仍需 source evidence；不能用 badge upstream 的 GPIO0 代码代替。
2. Display Service 当前接口如何在不破坏既有 Owner 生命周期的前提下产生 `requested/effective/observed` 三元事实，需要 bounded implementation design。
3. pending supersession 的线性化顺序、旧 Invocation 的取消观察与同资源串行执行，需要在 Host fixture 中固定并独立复验。

这些不确定项是实现任务的验收输入，不是授权新增范围。完成 03 的 source/Host 交付、独立 review、文档检查和 Owner seam 集成证据前，不将票据标记完成或 candidate/device ready。
