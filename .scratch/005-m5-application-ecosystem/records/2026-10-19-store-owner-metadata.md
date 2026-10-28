# 2026-10-19 — Store 缓存 metadata 阻塞 Owner 的修复证据

本记录由 [005/06 在线 Store 稳定性](../issues/06-adopt-online-store-stability-fix.md)持有。代码、确定性 host 回归、v53-On 完整构建与独立产物 identity 核对已完成；统一检查当前有失败待诊断，尚未烧录或取得本批真机结果。不关闭活动取消、退出时限、offline 或完整 Store 稳定性门槛。

## 设备失败与真实调用链

v52-On `9c0bf8c52` 的 `build/assistant-mario-unified-v52-on-20261020/fresh-boot-games-diagnostic-4a17bf24-9007-4f4d-b671-6b8adbb0c3ae/serial.log` 保留失败：339079 ms 进入 cached index 完成处理后，snapshot request `281087272897235` 在同一段 metadata 加载期间返回 `invalid_state`。metadata 完成日志从 340672 ms 延续到 341201 ms；后续 snapshot 才读到真实 `store.root`。这次失败不作为通过结果。

源码中，System 先处理 App timer，再 drain OwnerSnapshotQueue。Store 的既有 `OwnerCompletion::drain_one()` 在 App Owner 调用 `handle_cached_index_load_result → parse_index_json → apply_cached_metadata → read_text_file → StorageHelper::fs_read_text`，逐项同步读取缓存。System snapshot reader 的既定 2 秒 deadline 可在这段串行执行中耗尽；TestProtocol 将 reader 的 `snapshot_owner_timeout` 映射成 `invalid_state`。不能据此推断 Store 页面不支持快照，也不把失败改报为 Root。

## 实现与身份

修复在真实 Store Owner 内维护为 [008 补丁](../../../firmware/patches/espressif__brookesia_app_store/0.8.2/008-load-index-metadata-off-owner.patch)，由同目录 [manifest](../../../firmware/patches/espressif__brookesia_app_store/0.8.2/manifest.json) 固定完整输入、补丁顺序及输出 hash。锁定 Store 0.8.2，上游 commit `e9f22576bb4d19ca190a8105134010d514574a6b`、registry component hash `ad0bbb0e101e79c88cf1686fe7dc27c3428e8499451ae46b5cac744845eb5036`。008 SHA-256 为 `7a446b866891b6acbc1bf9d160d0a98e33b9fb58c69ce00bdc4867625feed45f`。

仅改变该组件的 6 个源文件：App header、Impl 与字段映射，以及 lifecycle、remote index 和 HTTP 实现。index 解析后沿原 entry 顺序逐项使用既有 Storage async 读取 metadata，同一时刻只提交一个读请求；既有 OwnerCompletion 将结果交回 App Owner。不新增线程、轮询器或 Core 策略，不修改原始 managed components、快照 deadline 或安装／下载业务。

metadata generation 在有效 index 替换或对应模式取消时递增；候选路径及其 cursor 属于当前 entry，成功或耗尽后清空；entry cursor 保持原顺序。callback 同时验证 Running Instance generation、metadata generation、index、package 和 version。CacheOnly 与 RemoteRefresh 的取消分别生效，重复手动刷新不会取消仍在完成的 RemoteRefresh 链。停止时沿用关闭旧 mailbox、失效 Running Instance、取消相关工作的既有顺序，迟到 callback 不得修改重开后的实例。

最后一项 metadata 完成后才统一 `populate_entries`。CacheOnly 随后进行 local scan／network check；RemoteRefresh 随后发布 success 并启动 icon update。optional cache 缺失、非法、读取或提交失败尝试下一个原有候选位置；呈现失败保留 cached index fallback 或 remote error，不发布成功。单次安装使用的同步 `apply_cached_metadata` 和远程 index 缓存写入保持原路径，本补丁不宣称消除全部同步 I/O。

## 可重复 host 结果与边界

维护入口为 [test_store_index_metadata.py](../../../firmware/test/host/test_store_index_metadata.py)，使用真实生产 mailbox、Store entry、index parser、metadata parser、cached completion、取消方法与 System snapshot wait body，链接真实 OwnerSnapshotQueue、TestProtocol、DeveloperMode 和 screenshot 实现。由准确应用完整 manifest 的源码反向移除 008，重建原 001–007 生产基线，避免修改 managed components 或用另一份逻辑替代生产实现。

命令：`python3 firmware/test/host/test_store_index_metadata.py`。本次 2 tests / 8.053 s PASS；独立 reviewer 重跑 2 tests / 7.968 s PASS，并核对 001–007 来源、008 exact replay 和全部输出身份。独立审查原始 artifact 为 `build/assistant-lazy-resource-20261019/store-metadata-independent-review.json`，SHA-256 `373c93e781335c42f455427d5cef6e599a2e7720542cb2494d0565dfa0922e74`。

反馈环先得到真实旧生产代码 RED：9 次同步读、虚拟 Owner callback 2710000 μs、`snapshot_owner_timeout → invalid_state`。相同输入下候选 GREEN：同步读次数为 0，metadata 尚待 async 完成时原 deadline 内 snapshot 成功；最终仅统一呈现一次，再继续后续工作。每次 Storage 读的 300000 μs 是确定性 host 注入值，虚拟 Owner 窗口 10000 μs 也不是设备实测加速值。

ASan／UBSan 覆盖发布顺序、身份／version 错误、非法 JSON、cache read/admission failure、无 cache、空 index、呈现失败、两种模式独立取消、index 替换（含相同 package/version）、callback 已入 mailbox 后取消，以及旧 mailbox 关闭后的停止／重开迟到结果。GUI 与外部 Service 在 host 中属于替换边界；完整 App／Storage／HTTP／GUI 和真实响应耗时仍须设备验证。

## 候选与待验

v53-On 的冻结 source 为 `/private/tmp/espocket-unified-source-v53-on-20261020`，input fingerprint 为 `6989a68d2c4babe27880ae5371921f4ea3e0834da3dd0c9d6181dc479c5f059b`。冻结证据在 `build/assistant-mario-unified-v53-on-20261020/prepare.json` 及 `source-freeze.json`。本记录与 005/06 的本次链接在该冻结之后追加，属于明确的 docs-only 差异，不回写已冻结 source 或生产输入。

v53-On 完整 build 与独立 identity 审查通过：镜像 `5f953cff3`，App 为 14257728 B，分区余量 422336 B，App SHA-256 `71fb8935d16a8ca70cda30861ac7a04a1b2c8af637cfba0865fc7d9d0c401e7f`。独立核对 160 项产物、21 个组件完整 exact patch replay、实际 237 个构建组件与 265 份法律文档；On config 和分区与 v52 相同，136 个生成资源成员完全相同。证据在 `build/assistant-mario-unified-v53-on-20261020/independent-identity-review.json`。这只证明构建输入与产物身份；统一检查有失败待诊断，仍禁止据此放行烧录。

v53-On 设备验收仍待完成。设备应覆盖首次打开 cached Store 期间的真实 Owner snapshot／Home 响应、关闭后重开、停止期间迟到 metadata，以及必要 online Refresh 的真实完成／取消；不得通过等待全部加载后才查询来掩盖原失败窗口。原有 Store 其他未通过验收条件由 005/06 继续持有，不能凭编译通过或本批 host 通过关闭。
