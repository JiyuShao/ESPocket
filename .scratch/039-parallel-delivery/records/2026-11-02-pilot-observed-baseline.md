# 统一验收试运行：本日观察基线

从既有Store只读提取2026-11-02 UTC内005/10、019/01、023/04和039/05的正式source check，逐项核验immutable record SHA。观察窗口内11次检查，10passed、1failed；完整JSON `/private/tmp/espocket-pilot-evidence-baseline-20261102/report.json` SHA256 `7bd273c1e6b3eacd36616c356b1ab34ffa01bd977356feffe78247c244ed0f16`。没有修改账本或构造新演练。

仅找到check148365与check4df8的1秒跨票command window重叠，原记录未提供两者不同原生worker的足够身份凭据。因此不以此勾选两项真实开发／检查并行验收，不把命令窗口当CPU利用率或净开发时间，也不宣称相对串行的提速。失败次数只是返工线索，不能直接折算人员投入。

后继：映射已有真实worker／check生命周期、实际预算满等待与接管证据；完整组合、全新production及设备／物理／最终合法释放分别完成后再收敛原票。[039/05](../issues/05-unified-acceptance-pilot.md)验收保持开放，不中断健康检查或设备历史以制造演练。


## 原生回合窗口补证

后续扩大到既有实际开发回合，核对023/04目标编译修复与019/01真实启动诊断的独立领取、任务包、固定交付和completed原生快照。两者分别为thread01a198bd与01a19b1d，独立worktree／不重叠scope；原生窗口为07:10:01–07:27:02 UTC与07:16:04–07:46:36 UTC，交集07:16:04–07:27:02，共658秒。每个回合均有对应worktree内真实completed／exit0命令；两claim均delivered合法释放，固定09daa与978f交付链保持。

报告 `/private/tmp/espocket-pilot-native-overlap-20261102/report.json` SHA256 `bfd6150f42867389fe2ddb486f5af0935f2d53fb55cc7e49ec3da9c7721eea86`，六份原始引用各保留hash。此证据补足前述有限正式check窗口缺少的不同原生身份，只证明真实执行回合并行；窗口含等待，不能换算CPU利用率、同时编辑时间或净提速。不为演练中断健康检查，不追认全部范围变更／预算接管／吞吐及设备条件；原039/05整体仍开放。
