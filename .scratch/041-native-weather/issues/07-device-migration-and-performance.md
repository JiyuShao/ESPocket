# 07 — 设备迁移与性能验收

**What to build:** 在固定完整候选上验证 Native Weather 的用户数据迁移、联网、主题与实体交互，并与原 Weather 同机对照性能。

**Blocked by:** [04：城市选择与刷新闭环](04-city-and-refresh.md)、[05：紧凑小时预报](05-hourly-forecast.md)、[06：天气详情与 Launcher 式翻页](06-weather-details-and-paging.md)、[08：Calculator 图标](08-calculator-launcher-icon.md)、[09：Weather 图标](09-weather-launcher-icon.md)

**Status:** ready-for-agent

- [ ] 绑定全部源交付、资源身份与当前组合，完整统一检查、隔离 production 构建及独立审查通过；旧单票通过不替代当前组合通过。
- [ ] 由受派 Device Operator 按统一预约入口核对设备、当前固件与实际安装状态，完成备份及可回退方案，保留城市／设置及其他 App 用户数据。
- [ ] 验证原城市操作与设置迁移、真实联网刷新、首页小时预报和详情内容、两主题、Home／Back、息屏恢复及重复打开；实际失败分别记录。
- [ ] 实体触摸验证左右翻屏、边界停留、拖动不误点与系统顶部手势，单独确认面板观感；Host、合成输入或截图不代替物理通过。
- [ ] 同机、同操作与可比网络条件记录原包及 Native 的首次打开、重复打开、翻屏、刷新响应与内存；性能窗口不截图，限制、回归和改善准确报告，不将历史旧镜像数值当作本次对照。
- [ ] 截图证据与性能窗口分开；保留候选、输入、测量方法和不可变失败记录。设备缺席或原包对照不可用时，明确未验项，不伪称完成。
- [ ] 不自动卸载旧包、删除用户数据或重写远程 Catalog；新 App 和迁移验证成功后才提出旧入口收敛方案。

- [ ] 按用户图标补充要求，实际确认 Calculator／Native Weather 在 Launcher 的统一风格图标、两主题、边缘及启动；天气内容页原图标保持。

2026-11-07 用户性能后置决定：本票先执行与固定完整候选对应的数据迁移、联网、状态恢复、主题和实体交互的基本正确性；同机性能比较与帧率／响应测量集中收尾。原性能验收项保留，未勾选，不作为04／05／06／09代码开发前置；备份／读回／回退和单串口门槛不变。

2026-11-07 用户取消039后，本票不等待协作机制演练／验收关闭；仅保留实际业务所需的当前候选、单串口、设备健康、可信备份／独立读回／回退和基本功能正确性条件。性能优化与测量后置，原未通过项不改判。


### 2026-11-08 — 最小独立真机调度包

调度包 `041-weather-basic` 已生成，状态 `BLOCKED_NOT_DISPATCHED`，票据验收仍待；没有打开串口或设备实际运行。固定复用候选 `67f972264007710a0c16e6404738e8410a16027f`，manifest SHA `3019ccd94a9ed3516e74e747a4604c44b7ecd5152d3dc6a88f03c4caaf69b461`；仅覆盖该候选的明确切片，不冒充当前完整组合。

共同设备阻塞为 `DEVICE-COMMON-ADMISSION-20261108`：同一 gen12 recovery / UNKNOWN 预约保留，candidate_verified、physical_verified、preflight、restore 未成立；可信当前备份、独立读回、可用回退仍缺。Owner 为 Orchestrator／受派唯一 Device Operator；恢复条件是同一 operation 完成未知占用与健康／当前镜像核对、可信备份／回退及精确候选绑定预检，再串行派发。不等待无关文档、其他票或后置性能；不新预约、不重复构建、不绕过备份。

任务包的设备身份、实际被动枚举端口 `/dev/cu.usbmodem2101`（不是占用清理证明）、步骤、范围、owner、停止及恢复条件见本机执行账本 `.agent-runtime/supervision/device-slice-schedule-20261108.json`；逐候选完整 SHA／目录／flash_files／实存校验见 `/private/tmp/espocket-built-candidate-admission-audit-20261108/report.json`。状态分别记录为票据待验收、包已生成、设备未运行。


### 2026-11-08 — 调度草案 revision 3 与独立审查发现

`041-weather-basic` 仅为 `DRAFT_BLOCKED_NOT_DISPATCHED`：Independent67 completeWeather basiccorrectness/migration; no requirement to wait currentSettings/doc/performance。本包除共同设备条件外，明确缺少 Candidate-bound managed runner argv/hash and bounded timeout/resourcebudget not fixed or independently reviewed；Fresh output/cleanup/restore runner and exact rollback inputs not fixed；Physicaltouch actions and exact authorized network/testdata instructions not fixed with runner; frozenWeather profile discovered。Owner为Orchestrator收敛本包输入、受派唯一DeviceOperator执行；本包输入固定并独立审查、共同设备条件成立且最新设备停止范围明确解除后才可派发。

上一版“已生成任务包”仅表示草案文件存在，不表示受管执行合同完整。runner argv／SHA／超时仍未固定者保持null与local blocker；冻结profile的实存hash已核对，CLI/support发现不等于对应专用case存在。019普通smoke不冒称reliability fixture，Water internal不冒称面板FPS／页面帧间隔；精确lease字符串identity与被动USB整数观察分开。最新授权保持offline-only／设备停止；没有查询、备份、刷写、新预约或重复构建。原revision1/2及审查失败保留。完整九包、owner、步骤、输出／恢复计划、各缺项和恢复条件见 `.agent-runtime/supervision/device-slice-schedule-20261108.json`；无关文档、其他票及后置性能不得成为独立基本正确性包的前置。
