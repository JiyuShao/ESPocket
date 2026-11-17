# Runtime 启动总时限方案：已批准

后续状态：用户已答复“同意，按方案实现并验证回收”，决定 `accept-runtime-startup-shared-deadline-20261103-01` 持续有效，见[启动政策用户决定](2026-11-03-startup-policy-user-decisions.md)。下文“未批准”“若批准”“等待决定”描述首次提案时点；当前应继续实现与验证，不重复取得同一批准。目标设备阈值与原验收门槛继续保留。

建议为Runtime App的JS启动执行设唯一总时限。超过时限则本次启动失败，提示启动超时，不自动重试；撤销旧Running Instance提交资格，沿原Core／真实Owner清理。当前仅是可审阅方案，未批准、未实施产品变更；Chat异步服务获取的原批准保持。

## 具体行为

在初始GUI准备之后、第一次RuntimeStart／入口执行之前建立本次启动唯一绝对截止时刻D。入口脚本、on_start、嵌套调用、Promise处理和本次失败的JS收尾共用D，不在每个调用或on_stop处重新计时。提前失败可在剩余D内尽力运行JS收尾；D耗尽后，每个JS入口前都拒绝继续执行用户脚本。用可信C++原因状态识别超时，不以脚本可以伪造的错误文本作依据。

这意味着合法但耗时较长的同步脚本也可能启动失败；JS finally或on_stop可能被截断／跳过。系统必须独立验证服务引用、异步结果、旧实例、GUI和其他Owner的回收；无法核实的外部副作用保持UNKNOWN，不能把超时当成功清理。实现范围首先限定Runtime启动和该次失败回滚；不从本决定扩展为任意线程迁移或新输入取消API。

私有backend政策可保留原Runtime公开方法签名，但可观察生命周期行为仍发生变化。拟覆盖现行Runtime启动路径；产品阈值须结合目标设备测量确定，100／200ms只是已执行Host实验参数。原PWR识别至Watch Face到达250ms、各场景三次、顶部下拉和物理门槛不改变。JS时限不能约束同步native调用、GUI或C++／provider收尾，也不保证这些工作在D内结束。

## 已有证据

在真实Core／Runtime／QuickJS临时夹具中，纯JS可被100／200ms中断，无限循环和吞异常循环仍会终止；无handler的400ms及无限脚本保留真实红灯。中断无法被JS捕获且会跳过尚未执行的finally；已进入finally的无限体也可中断。Core记录／GUI／token清理及新实例重开通过，但未覆盖任意Service副作用。

200ms启动与200ms收尾分别重新计时，实测完整终态414.403ms，尽管Host Home回调201.696ms已到达。这是采用共享D的理由。临时原型本身仍按阶段重新计时以展示风险，不能称共享D已经实现。400ms同步native调用在100ms handler下仍约422.997ms，必须另按真实Owner治理。

现有PWR接口会消费事件，没有可直接供Runtime使用的安全只读pending契约；手势也没有现成的生命周期桥。因此推荐先实施总时限，不让中断handler消费输入或调用GUI／Service／JS，不在handler内加Owner锁。若以后另加输入驱动取消，须独立设计。

报告`/private/tmp/espocket-02304-interrupt-feasibility-20261103/report.json` SHA256 `f18161b59f0e6f0f8b20e0a98953ae7b18d73c99341aeccd49846d491f636524`；政策JSON SHA256 `a0cce767901016ab080ed70520bd379d1967f52c0a22fddcf6a5a9101d08e893`。29受管命令全部wait：27raw0、无handler400ms的raw1及无限JS watchdog child-9／CLI137保留。父重新核验1387引用／89artifact、native completed／idle、fresh OS无残留与固定clean2f0后，合法释放operationb9de。父证明`/private/tmp/espocket-02304-interrupt-parent-verified-20261103.json`。这些是Host可行性，不能冒充物理到达。

## 实现与替代

若批准，先在相同完整Core／Runtime入口建立共享D红绿回归，再实现锁定RuntimeJS维护补丁、可信超时原因、入口前检查及生命周期绑定；独立审查必须核对真实Service副作用和清理／UNKNOWN、旧实例、超时竞争与快速脚本。正式源full、串行集成、当前组合自身检查、新production、设备／物理和PR交付全部保留。

备选为继续保留当前同步执行，或给JS收尾独立预算C；后者需接受B＋C及其他工作叠加，不能承诺原250ms完成。完整Runtime迁移到其他lane属于更大的Owner设计，不直接采用。

## 决定原因

AGENTS.md「主动校验与冲突处理」规定：“可能改变范围、公开契约、数据或安全边界、架构决策或验收条件的变更，在用户决定前不执行依赖该决定的动作”。本方案改变合法慢脚本及JS收尾的可观察行为，按此要求等待用户决定；不是重新请求已批准Chat方案。其他离线检查和PR交付继续。
