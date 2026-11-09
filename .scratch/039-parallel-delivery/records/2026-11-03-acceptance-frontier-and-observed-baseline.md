# 验收前沿核对与补充观察基线

本轮只读审计将计划中的28项reconcile_acceptance逐一回链原票：039/07为14项、019/01为7项、023/04为6项、039/05为1项。交付次数不能代表验收完成度。原票未选条件、固定commit／integration、支持工具和具体等待分别保存在 `/private/tmp/espocket-source17a-frontier-acceptance-audit-20261103/acceptance-map-28.json`，SHA256 `b505e4c9a871a5702b43b5e751df768a2cbe60033c82784024bfdc32ef0345b6`。

报告JSON SHA256 `5932be6179106d482adcce08c556fecaeb324a9f18e10f171729eb7ab555ee56`；报告Markdown SHA256 `259c01fc4fc5017178308e905af0943de6bccfeea866a2dec3ea0d1839ae7bc2`。父核验30个本地artifact、39项外部引用和17项原不可变SOURCE记录，native turn01a19e87真实completed／idle及新鲜OS无审计进程后，合法释放operation-caa68d6e0d18444b994fb3c2f9ffeb86。父证明和39项外部引用的原字节保全位于 `/private/tmp/espocket-source17a-acceptance-parent-evidence-20261103/`；本次回填会改变原票当前字节，审计时的旧输入仍可独立核验。

## 实际PR交付索引修复

全106项集成核对发现六项中间集成没有直接PR索引，但它们均已是PR12固定2f0头的真实祖先，不欠新的源码发布。父使用新鲜身份和既有control pr-record补齐六项，六次原始退出0；PR12直接关联由4项增至10项，28行当前验收映射均已有直接PR索引。

其中db7a、761c、0af4属于现存范围；另外两项005/10及一项旧039/11只补历史发布关联，不恢复已取消范围或改变验收。原PR12于UTC2026-11-02T23:14:22读回open／非draft／未合并，head2f0baf8c8d944ece399a42415b895a7bbf50fd1c、base develop f39f907bd91e6c2833800386212921b5ce7c4052。身份及六份回执前缀 `/private/tmp/espocket-pr12-publication-index-`。云CI保持user_disabled／ci_passed=false，没有云检查重跑。

## 补充测量窗口

本次补充既有[11月2日观察基线](2026-11-02-pilot-observed-baseline.md)，不覆盖658秒独立原生开发重叠及1193秒SOURCE／production命令重叠的原证据，不宣称新的净加速。

窗口为UTC11月2日00:00:00至23:09:59，即上海时间11月2日08:00至11月3日07:09:59，共23.1663889小时。仅统计四张当前原票在该窗口记录为终态的不可变SOURCE检查：17次attempt、11个不同delivery，9次passed／8次failed，attempt回执率0.7338217次／小时，9条接受review回执。组合检查、临时诊断、被取消范围和仍运行的17a均不在该完成分母内。

失败关联命令elapsed合计13403秒；它包含运行和等待，不等于返工工时。缺少持久queued_at／admitted_at配对、CPU busy、串行对照和人工工时，因此精确容量排队、资源忙时和净加速仍未知。设备预约暴露83399秒不是设备忙时；窗口末PR12开放11613秒也不是用户处理工时。原始行及不可变记录指纹见同审计目录的baseline-check-rows.json和supplementary-baseline.json。

## 剩余验收和实际后继

- 019/01：Product594正式SOURCE17a正在同一session49920执行；literal2项／0skip／480.249s通过，完整统一检查处于Host阶段，整套尚未通过。后继仍为父终态核验、接受、唯一串行、当前组合自身检查、适用新production和PR。真实失败诊断／显式重启及019/02、019/04原依赖继续保留。
- 023/04：已批准的Chat异步准备已经实现并交PR12；Runtime／GUI／任意Native慢启动阶段及实际PWR／顶部下拉250ms不能一概称为设备等待。父已沿ready授权为内部Owner诊断新预留operation-9dccbf862a754e1597495d1034d6bf87，固定2f0只读、小型实际入口诊断，512MiB／1024MiB；不改公开API或重新询问已批准Chat方案。新方案若改变契约仍先按AGENTS取得决定。
- 039/05：scope／budget／takeover表保留raw event指纹。旧seq10只有账本接管声明，原生resume不能冒充范围变更原始消息；预算扩张／拒绝／恢复也不能代替成功扩张准入。第1、3、7项仍只有部分支持，不完整勾选；本基线不等于完整试运行。
- 039/07：固定2f0受审工具提供release-freeze／plan／publish／observe，主目录旧integration入口尚无这些子命令。后继使用固定工具并指向canonical root及同一账本，不把claim release当作产品晋升。当前还没有实际release类对象，原产品物理证据、固定发布与用户merge条件不豁免。

设备原受控释放方案批准有效，唯一旧observer报告缺失的额外例外仍待明确决定；held／command=null／历史UNKNOWN与已验证恢复分别保留。本轮未操作设备，不以目标在场谎报缺席，不提升物理、Cards或250ms验收。
