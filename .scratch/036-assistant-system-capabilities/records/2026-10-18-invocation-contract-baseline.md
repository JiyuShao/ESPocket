# 功能基线确认与调用契约核查

日期：2026-10-18。用户回复“可以，功能是这样，那契约要怎么搞，打算怎么设计”，确认整体功能基线并要求进一步设计契约。01 设计访谈完成，02 持有本轮契约提案；未实施 firmware。

## 现有真实基础

- [semantic_contract.hpp](../../../firmware/components/espocket_semantics/include/espocket/semantic_contract.hpp) 已有 Owner/Caller、Registration、Access、Permission、风险、取消边界、五类结果和 LifetimeScope；009/01 已完成，不能重建另一套 registry 或把已有接口说成不存在。
- [brightness.hpp](../../../firmware/components/espocket_semantics/include/espocket/brightness.hpp) 是 Owner-local 类型化 read/set Adapter；[实现](../../../firmware/components/espocket_semantics/src/brightness.cpp) 以 mutex 串行化本 Adapter 的 invalidation 和调用，提交前检查权限/取消，提交后回读。不缓存权威亮度。
- [system_display.cpp](../../../firmware/components/espocket_system/src/system_display.cpp) 装配真实 selected Display 公共 Service 调用，当前只准入内部 Shell caller，Assistant 尚未放行。
- [现有测试](../../../firmware/components/espocket_semantics/test/test_brightness.cpp) 和 [README](../../../firmware/components/espocket_semantics/README.md) 允许 requested 80、observed 79 仍成功，表示 Owner 归一后的实际观察；不能静默改成精确目标完成或伪造因果事件。
- Shell GUI callback 采集 intent，IO 在已有 tick 执行，PWR 先处理；Dialog 按钮也在离开 GUI 锁后完成 Core 请求。新能力继承该线程约束。

## 必补的契约缺口

| 缺口 | 提案 |
|---|---|
| Access 不包含 percent 等具体参数 | 由 Owner 校验并形成类型化参数和影响事实，再供 System 产品判断 |
| Caller 是可公开构造值，不能证明外部身份 | 可信接入路径建立 InvocationContext；工具 JSON 只接受业务参数 |
| 无完整确认绑定 | 关联请求、规范化参数、目标/Owner 代次、影响前提、策略与期限；Core 保持 Dialog 所有权 |
| 两次 bool 检查不足以完成确认和撤销竞态 | Owner 提交序列中处理最后准入、确认消费、取消/撤销和提交；不把 weak handle 或产品线程预检查当原子提交 |
| 同步亮度结果不覆盖导航等异步完成 | 将进度与最终五类结果分开，分别声明保存、生效、到达与提交证据 |
| 当前 Changed 仅为 Action 内观察 | 真订阅在 Owner seam 单独设计，交付再次准入，生命周期撤销清理迟到事件 |

## 提案交付边界

[系统能力调用契约](../../../docs/development/ai-capability-contract.md) 保持 Owner 内强类型、Provider seam 做 JSON 映射；亮度先验证参数化准入，第二个真实能力选音量再提炼共同结构。prepare/evaluate/commit 是行为阶段，不强制每个调用方实现通用事务协议。

契约文档是目标设计提案，不自动升级现有 C++ ABI、Provider 协议或已接受 ADR。实际接口扩展与回归由原 009/03–05、08 持有，009/01–02 的完成证据继续有效。具体风险阈值、时限和资源预算仍按已确认功能基线列为实施前置。


## 验证与交付结果

只读一致性复核未发现与既有 ADR、Brightness 归一语义或 Owner 所有权的实质冲突。已更新 development 索引、架构引用和 009/04、05、08 的提案依赖，不重写已完成 009/01–02。

本轮执行 `python3 scripts/docs/check.py --markdown`。本范围未报错，全仓结果当次被并行任务 `.scratch/034-radial-launcher/issues/02-monochrome-system-ui.md` 的三项格式问题阻塞：标题未含 ticket Sequence，Status 和 blocking edge 未使用要求的加粗字段格式。保留该任务文件，未修正其内容或声称全仓通过。范围空白检查通过；未构建、刷机或测试设备。
