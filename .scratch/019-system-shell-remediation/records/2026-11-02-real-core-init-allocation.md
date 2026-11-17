# 真实 Core 初始化分配与存活 Owner 清理

固定提交 `516a9f5859e5cca194ddfe136e6e37d588bb0cd1`，基线 `3c26a0a4035ac3d8c06dbb5c1fc77854202f7a7b`，四份测试文件，未改产品 API／源码、现有测试或设备。原票见 [019/01](../issues/01-close-initialization-cleanup-gaps.md)。本次只证明 GUI 获得后的 RuntimeFunctionBridge nested allocation，八处分配中其余七处、callback／GUI 竞争及物理资源条件未覆盖。

作者 `/private/tmp/espocket-real-core-allocation-final-20261102/report.json` SHA-256 `7e4a3039587c4043e862c00c9b4de19aec6a694bc24c91c38b8d4e700458ad1d`，metadata SHA-256 `27ebc03dfe36c0f3186a57ddc49f2638873bf3fd29fbb7417ab00d9789046759`。真实完整 Core System::init／Impl／FunctionGuard／Scheduler／GUI Runtime／Runtime／QuickJS／crypto 与原锁定 Device 0.8.2 四 TU 编译；HostStorage POSIX 及 shipped MockBackend 是明确外界边界，无 HAL／polling 或硬件验收主张。allocator 栈同时识别实际 RuntimeFunctionBridge control-block 和 System::init，不使用猜测 ordinal 或 constructor throw。

最终正控和 bad_alloc 均 raw0。正控 product init/deinit 各一次；失败控制在同一 System/Impl 仍存活、尚无显式 deinit 或 Owner 析构时断言所有 Core 字段清空、GUI backend 在真实 worker／guard 内销毁一次、Scheduler weak expiry、product hooks 0。其后的幂等 deinit 不等于同对象 retry。原缺 Device 依赖和早期 fixture 失败均保留；没有把环境前置失败称为产品红灯。

父逐 hash 核验 24,567 native 产物、声明检查日志、四文件 diff／固定 clean HEAD，先登记 `delivery-0f7e9f8ca437425a91629dcbbc73cefb`，再实际核验 native completed／idle 和获准 ps raw0 无后代后释放作者。第一次父 ps 被 sandbox 拒绝时没有执行 release，原错误保留。

独立 reviewer 的新归档报告 `/private/tmp/espocket-516a-independent-review-20261102/review.json` SHA-256 `0d37ac2fe1dade88fa3313dce3272e71fecf6cf7d2550b5160d1e6cba5aec7c9`，Standards／Spec 均无 actionable finding。SDK prepare raw0，定向 1 test／182.716s／0skip，configure／完整 build／positive／bad_alloc 均 raw0；202 个 TU 保持 O0 和 assertions，95 项输入／源码／日志／binary 校验通过。binary SHA-256 `8f701e15134ba82b0f7ffbe4d2d1b4f6c4bc0aa7f4b2dc17407578510e814114`。父核验报告和保留引用、native completed／idle 及实际 ps 无后代后正常释放 reviewer。

正式源快照 `check-0177919d812d465cb7edd9acdffe30d3`、operation `operation-7e25af5480b848bbb4411a3c9babe438`、原 session 71461 在途；命令包含准备、声明的定向测试、完整 scripts/check.py 和 diff，尚未报告最终退出码。该源通过后的接受、唯一串行集成、当前组合自身检查和适用 PR 交付仍是后继。cloud_ci=user_disabled、ci_passed=false；完整构建、设备／物理与原票整体完成均不由此推断。


## 516a 正式源检查收取与恢复接续（23:29 UTC）

恢复沿用 codex-01a153ef／generation 2、既有 Store 与原生 worker。原 session71461 已实际完成 raw0；固定516a的 check-0177919d812d465cb7edd9acdffe30d3 为passed、cleanup_unknown=false，四条命令全部0。immutable record SHA-256 `52fe063f0a435c8a1fec9751a19a106efefc3beab1ea19695c854f3057946be4`；定向1项179.287s／0skip，完整Host288项829.604s／2既有skip，完整log SHA-256 `f2266b8b180f4d320114a7ac859f7989a978f883ef05027d5e35b3dae051dc23`，所有声明日志hash逐一核验。复核独立报告0d37ac及其原保留输入核验，已由既有 integration accept 接受delivery0f7e。独立Reviewer自己的归档执行与父正式runner分别归因，不表示其余七处分配或真实callback竞争通过。

5704 production 已于23:10沿同batch在全新fresh-2启动，原session33386和operation-e197a528df52432dab2edb3966860f09仍健康编译；第二批仅删除有保留原件且逐hash一致的completed-check ignored cache，receipt `/private/tmp/espocket-passed-check-duplicate-cache-cleanup2-receipt-20261102.json`。本次恢复实际被动进程快照 `/private/tmp/espocket-resume-active-processes-20261102.txt` 核对原builder／ninja -j1，未重派或中断。

实际PR10／PR11已通过既有REST入口只读刷新并pr-record，保持open／非draft、head46b／7b6、develop858a；收费CI仍user_disabled／ci_passed=false。5704同PR10后继等待真实production／manifest。为避免改变在途production源目录，516a采用独立5704基线集成worktree，仍复用唯一integration占用与原串行集成Agent；当前未借源通过改报组合通过。设备原UNKNOWN lease、settings_restored=false及最终设置决定保留，没有设备写入或释放。


当前后继d4be扩展为八个实际System::init allocator边界：TaskScheduler、GUI Runtime、RuntimeFunctionBridge、SystemHostBridge、Runtime、SystemService、GuiService、TimerService。表达式中FunctionBridge实际先于HostBridge分配，按精确allocator类型及真实System::init栈判别；不按任意ordinal。normal正控与八个failure分别在独立process执行，同一live Owner在显式deinit/析构前断言已获得资源均回收，前GUI边界与后GUI worker/guard销毁分支分别核验。原516a断言保留并等价扩展，原enum名字歧义的编译失败不属产品red且原attempt保留。

作者SDK prepare原argv实际raw0，12 own组件及69只读使用链接的共享文件inventory前后相同；没有把链接描述为文件系统强制只读。完整报告 `/private/tmp/espocket-core-init-matrix-final-20261102/report.json` SHAa07ede17c4aebe58fa02580187a80c1efdd49e797a69fbc46c04acff55520054，交付delivery-cf07已登记。独立review另建exactd4be源码archive和全81SDK/crypto真实copy，prepare12.192s／定向1test185.914s／0skip，normal+8fault共11native命令全部raw0，202编译命令均O0/g0／无NDEBUG。review `/private/tmp/espocket-d4be-independent-review-20261102/report.json` SHAcd3e16fd9596257bc4b585e7d9f3cb3393b1aee13348a805c992974b12ff1af1，两轴无finding；父57artifact引用核验与native/OS闭包后释放reviewclaim。父新固定source check-f7d1cfead7e04252ae593b45c2d4b38a仍在途；完整统一检查、接受、串行组合及同PR10交付是实际后继。Callback/GUI竞争仍为后续独立scope，未承诺同对象失败后retry或物理验收。


## 八处分配正式源接受与串行集成

固定d4be正式源四命令raw0，check-f7d1cfead7e04252ae593b45c2d4b38a；777发现／774执行／3既有skip，Host suite303／2skip。记录SHA256 `7c3efa259d7e9ace67538c92176fc8a6f6a69664431c8bc1a1ef51f96a1cb53c`，全量log SHA256 `00ddf2c75b39fdf0ecfa3b6a33dff43a226cc74ace8617ebe625e20bc80a68a2`。父核验 `/private/tmp/espocket-d4be-source-parent-verification-20261102.json`，接受回执 `/private/tmp/espocket-d4be-accepted-20261102.json`。

唯一串行集成b645产生56b3d73cb34736ad091b6cf0f0b5075e017d9aab，双亲4cab/d4be、tree2212dcab7cf93601770eab0fdc3f2ba2382c7708、只改两项测试。完整报告 `/private/tmp/espocket-d4be-serial-integration-20261102/report.json` SHA256 `4f91451b9e5e8386579b695df80c66dc301bffd49d7a482e15c277a07256e269`；父复核54项产物、原生idle/completed和实际ps无目标后释放claim-e4a86（release理由的55是笔误，实际逐文件计数54）。自身全新组合检查已在session86786启动，源检查不替代组合检查。PR10当前仍4cab，production精确绑定5704；callback/GUI竞争与设备/物理仍未验。
