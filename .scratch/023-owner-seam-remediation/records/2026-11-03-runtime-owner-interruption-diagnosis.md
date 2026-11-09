# 2026-11-03 — Runtime Owner 阻塞诊断

本记录是023/04已授权内部Owner诊断，不是产品修复或真机性能验收。固定输入为2f0baf8c8d944ece399a42415b895a7bbf50fd1c／tree4f7bc869f6d79961b5b69de07081057c8825a27b。已批准的Chat异步服务获取不重开讨论，也不自动授权任意Runtime执行契约变化。

## 实际反馈与因果对照

已运行命令：`python3 -B /private/tmp/espocket-02304-remaining-owner-diagnosis-20261103/run_guarded.py run 400 lifecycle`。真实Core／Runtime／QuickJS在受控慢JS中，事件发布至Host Home回调401.133ms，原始退出1。原字段recognized_to_home_ms的终点只是Host替身回调，不能解释为实际Watch Face到达或GPIO识别。

父向用户展示四个排序假设后，执行者才做单变量时刻、阶段和线程矩阵。on_start为0ms三次1.54683／1.54304／1.55412ms，均raw0；400ms三次401.067／400.728／401.317ms，均raw1；同一慢代码移到入口eval，三次401.223／401.846／401.133ms，均raw1。JS与生产poll线程相同；慢场景事件发布至消费400.714–401.832ms，消费至Host Home回调0.0115–0.020375ms。该受控场景支持同步JS阶段占住App Owner、推迟PWR消费；不支持停止回滚、独立排队或不变GUI为主要原因。不外推为当前出厂App已存在相同延迟。

## 输入、资源和收件

复用旧a5e1138已完成的8u7ikv7t静态库；9个生产组件逐文件与固定2f0原始加patch输入一致，198个生产TU／992诊断依赖均有来源。最初kg3输入缺失的实际失败保留，没有使用该库。只执行2次小TU编译、2次链接和10次运行；14命令全部wait。实际采样峰455920KiB、目录约72.7MB，512MiB／1024MiB保护无触发；100ms采样不排除样本间瞬时峰。

报告`/private/tmp/espocket-02304-remaining-owner-diagnosis-20261103/report.json` SHA256 `357059dba6ec99dc7535efa2793e9643f50d009157a9da9bdc7efe8b1cac70be`；artifact-index SHA256 `003d39b30170a87192e0b063dd87a7d514b24be479c8d979d6183a4ffc5df6f6`。父重新核验1373份引用和605份artifact、固定clean源码、真实native turn01a19e94 completed／idle及fresh OS无诊断进程后，沿既有finish-operation释放operation9dcc。父证明`/private/tmp/espocket-02304-diag-parent-verified-20261103.json`；首次ps被sandbox拒绝、受支持只读核验raw0均保留。

## 具体后继与边界

QuickJS已有JS_SetInterruptHandler，但当前RuntimeJS未注册，JS_Eval／JS_Call同步执行。仅发现可用函数不能决定产品执行时限、取消、失败回滚、旧实例隔离或native hostcall行为。整段Runtime移到worker还会改变线程与Owner生命周期，不直接采用。

旧诊断目录冻结，新operation-b9de513e0fa04b0b9ddd123dc54394c1在原总预算内继续tmp-only可行性诊断：新目录`/private/tmp/espocket-02304-interrupt-feasibility-20261103`，CPU1／512MiB／1024MiB；核对中断、异常与生命周期真实语义，必要时只编译小型临时夹具，形成具体政策及风险供决定。未改产品或公开契约、未启动新SOURCE、未触设备／云CI／PR。该预约是正式SOURCE17a的独立外部操作，不属于其子进程。

慢Native、实际Circular Shell／GUI顶部下拉尚未执行正确完整seam；实际GPIO识别、Watch Face呈现、每场景三次250ms、失败及竞争与物理条件全部保持未验。诊断和临时可行性结果均不能勾选这些验收。
