# 2026-11-03 — SOURCE17a RSS 失败与容量后继

Product594的正式SOURCE `check-17a5641a6f544dd8a985473fc3b94ea9` 已失败，不再是健康在途。源码仍为59446a20269517da5c6304cc1a6fb9906b8e5371／tree360c3c50ca80edc60e0badad3fb62e79e0a7434e，未接受、未集成或进入PR12。

## 原始结果

session49920工具原始2、backend原始1；五命令依次0／0／-15／未运行／未运行。SDK prepare通过，literal Product为2项／0skip／480.249s通过；完整scripts/check.py在Host内部Product装配阶段被真实RSS保护终止，不能把此前内部控制通过当完整Host通过。已完成前缀543发现／542执行／1既有System skip；额外backend与diff未执行。

峰值843360KiB（823.594MiB）超过本次786432KiB（768MiB）上限，磁盘约5.754GB未超8GiB。峰值12行包含clang cc1为419712KiB、Host unittest为260752KiB；collector wrapper／scanner／tracker／ps合计109040KiB。该峰只有一个编译前端，Product对应CMake／Ninja真实带-j1；更早image-cache-owner样本确有最多5个前端，不能声称全套全程串行。成功literal阶段峰约686MiB，不能据其单独内存估计完整套件总驻留。

backend仍failed／cleanup_unknown=true，原SIGKILL／SIGTERM EPERM与PGID54603保持。只能证明backend46037向该组发信号被拒，无法补造具体被拒成员或sandbox根因。观察器自身closed、cleanup_unknown=false；7979次RSS ps全raw0／wait，1231 scanner全wait及reader joined（1230为0、1为-15），tracker46041 raw0／wait。新异步采样已实际经过旧0.5秒失败点，不能把这次真实容量失败改说成采样抖动。

## 父收件与资源闭包

冻结报告`/private/tmp/espocket-product-594-formal-source-async-rss-wrapper-20261103/report.json` SHA256 `e869405be12e29df9327bcf6a3f8316e44d9cf50a7af80481d842204ea50c0b1`；原135引用索引SHA256 `7e56fe31529f71f092989a4fd616525424fa4a11877c2df581340c78cc9adbd9`。独立补充终态分析SHA256 `56a62d66e86546d66b6dbca96fa8b52362e1ba954e915a53b2cea5f461737a23`，补充索引SHA256 `7f6366b69771e0af6ebc8d5507c08d4159191646842fceb18ea1d874fda01cd6`；未覆盖原报告或原始字节。

父重核149份引用、15067个PID／start身份、109组superset和三份clean594源码。真实native turn01a19e81 completed／idle，fresh ps原始0且无匹配活体／组成员后，仅沿finish-operation释放operation281f资源；不将旧失败或UNKNOWN改通过。父证明`/private/tmp/espocket-source17a-parent-verified-20261103.json`。

## 新固定资源输入，尚未启动

在原全局4096MiB／10240MiB、CPU3／workers3内，拟为新SOURCE分配1536MiB RSS／8192MiB disk。与设备256MiB预约合计1792MiB／8448MiB；即使额外按独立诊断512MiB／1024MiB作最坏分析，也仅2304／4096MiB、9472／10240MiB。本次consumer严格要求准入时仅设备operation活动，作者和review预约须先合法释放，不放宽active-op逻辑。宿主实际可用33169256448bytes，memory_pressure只读raw0显示16GiB物理、45%free；不能把项目预算当OS隔离或固件RAM验收。

author operation497bac与独立review operation4f909已沿原后端预留。新配置目录`/private/tmp/espocket-594-source-rss1536-config-20261103`；新OUTPUT拟为`/private/tmp/espocket-product-594-formal-source-rss1536-wrapper-20261103`，TMP拟为`/private/tmp/e594r5-1103`，两者尚未创建或执行。新ENV只改变TMPDIR／TMP／TEMP，SHA256 `a0219ca51b15f0f2be1223b554173ddc7aa147edaba2cb53fea7413275bd56a5`。

原模块硬编码768且无构造参数，因此新候选明确仅改RSS_LIMIT_KIB和对应错误文案两个literal至1536，不使用隐藏运行期setter。旧eeee模块和原84项测试保持冻结；新测试副本只适配相应配置期望，保留84方法及全部断言／负控，再作作者与独立84项复验和AST差异审查。新的模块／consumer hash、manifest及父单次准入尚待，不把配置准备记为新SOURCE或通过。

原五命令SHA256 `2082f81392f4faf17760e308908b13956ee00502ac5f6d633acfbafb57cef308`、SDK／编译器／-j1／7200s、观察错误／清理／freshness条件和全部产品断言不变。后继仍为新完整SOURCE、接受、唯一串行、最终组合自身检查、新production／manifest及实际PR。PR12的2f0交付保持原身份；收费CI继续user_disabled／ci_passed=false，设备missing决定、物理、019/02依赖和原票验收不提升为通过。

## 修订复验与实际新 SOURCE

配置首试84／0skip出现4项helper路径错误，原失败输入c2e4保持；作者曾短暂改写6个固定文件，现已按写前备份逐字恢复，不能称这些原路径全程未变。原／暂改／恢复SHA和备份证据在mutation-window-restoration-proof.json，SHA256 `e83e55858b3f41c9f092f47c527b9aa0f708a06f8623aea0a811b9b720d35133`。新revision02仅在适配测试增加正确helper绝对路径及原helper字节，不改控制流或断言。

最终目录`/private/tmp/espocket-594-source-rss1536-config-20261103/revision02`：manifest SHA256 `32ed79257dcc9c29e9c9daf528bf3066e4f54c1c699cfa627b76ba2a8ff264eb`，observer `2a70fcdd5c327861f80d52a1530efcd700f3b46b3bce205b296d4a3b738f23cb`，consumer `fe88d2390b507f636529bab81c9eb334006738a5ce8faedae64b0d2ca1686565`。作者显式84项／0skip／11.460s／raw0；独立重新17文件hash、AST2／9常量、84方法／274断言，再实际84／0skip／11.567s／raw0及前后rehash，Standards／Spec均无finding。独立首试因sandbox ps拒绝无有效测试结论，失败保留；受支持环境重试不追认首试。

父作者131引用／88PID-start／4组、review91引用／145已知helper PID和两真实native completed／idle／fresh OS核验后，合法释放两个配置operation。父review校验器首试误把可选bytes当必填而raw1，修正解析后逐hash通过，证据字节未改。父证明`/private/tmp/espocket-rss1536-author-parent-verified-20261103.json`和`/private/tmp/espocket-rss1536-review-parent-verified-20261103.json`；独立报告SHA256 `672eb93ece444fc16d9000de5b80f0dc90b18fa201a0c2672f31333c63a8382e`。

准入时实际仅设备operation活动。新单次admission `/private/tmp/espocket-product-594-rss1536-admission-20261103.json` SHA256 `16d223cf8c925f383a1b9ff40b5c606d2141d7d3c74ca610074b4966fb0e5751` 已由原native01a19931消费：SOURCE `check-b04dd7f718174e9398c2232634dc82c9`，operation-efe27ffbbfa0474cb6f7a8e994db6401，session2346，backendPID94708／start Tue Nov3 08:13:22 2026。新OUTPUT／TMP由这一次创建，禁止复用重跑；SDK准备已完成，literal Product在途，尚未通过或接受。

SOURCE启动后再预约独立023/04 Native／GUI正确seam诊断operation4bf2，CPU1／768MiB／1024MiB；实际合计2560／4096MiB、9472／10240MiB及CPU3／workers3。它是外部独立操作，不属于SOURCE子进程；不得由SOURCE收其wait或释放。Runtime共享D政策待用户决定和设备唯一缺失observer例外等待只限制各自范围，其他离线前沿继续。
