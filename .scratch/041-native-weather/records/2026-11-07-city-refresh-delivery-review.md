# 城市／刷新固定交付与暂停搜索复验

041/04 固定交付 `delivery-3bcd03ffbeae4432a232e727f8e2f58a`，commit `e6688a26d73de92d88057df44f91eb639117875f`、tree `6db53bb2bc1f1568c7209a3242d55ceff05df555`，baseline ead388c7。16个Weather范围文件，不含launcher及全局图标。作者原合同无-v精确命令8tests／0skip／exit0、diff检查和真实Core公头编译通过；原-v日志及测试fixture初次失败保留。元数据 `/private/tmp/espocket-weather-city-refresh-evidence-20261107/owner-metadata.json` SHA256 `84e4360fa435d6359c39f56dcfc29e2343d26f9fe178f33336d51d04724c017e`。父核对clean与实际OS子进程关闭后登记、释放原开发领取。

不同作者 `claim-55cdcd1dd35548d586de1755a6f035b7` 独立复验固定e6688，原两命令exit0、8tests及真实两主题GUI parser／Core公头编译通过；锁定依赖和原0.2.0源包重哈希一致。但实际App／Worker复现P2：搜索开始后pause取消请求并置searching=false，resume保留picker与「正在搜索…」却不再请求；50次timer后仍search_calls=1。四次复现一致，不接受该源码。

报告 `/private/tmp/espocket-weather-city-independent-evidence-1107/review.md` SHA256 `fe87ca4b0b2cb5ae9cdd8dbefbbc8e89832e82d33eff8b4869b7867d601cb49f`，manifest SHA256 `598e52bcf08964cca1f8feaab2f53138255df129722fe97fd91cb05fea540c11`。独立probe源码 SHA256 `33714dc8a53c563b6f5dbf80650895b2d6f0b7f4fa5a0dcddc89fc00f7c66dce`。Standards无发现，Spec有上述P2；父补充fresh OS关闭核对后以failed释放复验领取，保留失败。

后继 `claim-ed224c5a72bd4308b2f4460f8f672edb` 已准入并原生绑定，唯一修改范围weather_app.cpp与既有test_city_refresh.cpp：暂停取消后显示诚实终态、原搜索动作可重试，不再在无活跃请求时持续显示搜索中。修复作者不得自审，需另一原生作者再联合复验完整源码。旧StoreKV迁移仍归07，不新增原包不存在的manual刷新；图标及全局测试不改。04源码接受后05／06依赖继承实际已验源码，不等待设备／性能／039整票。

独立0f原完整gate／normal production线不包含本次未接受Weather源码，继续并行；不能将0f旧检查升级成本提交通过。组合图标后的历史launcher_asset哈希断言另列集成核对，未算作城市当前失败。完整组合检查、production／manifest、网络真机和物理体验仍待后继。

## 暂停搜索修复后完整源码接受

新源码 `05de07ca2e60e91ee4e9c3d8d118f236f8ff8481`，交付 `delivery-49e7d6ee26634b0b8e6201a6f3fe6135`。修复仅weather_app.cpp和test_city_refresh.cpp，暂停正在进行的搜索时显示诚实取消／重试提示；真实回归覆盖恢复不隐式重启、旧搜索／键盘结果隔离、原动作再次搜索成功、完成态不变及选城持久化。新增回归在旧源码真实失败，修复后通过，红历史保留。

第三作者既非原e6688作者也非05de修复作者，联合复验完整ead→05de／16文件，Standards／Spec均PASS，原精确8tests／0skip、真实Core公头编译及5项业务负控通过。报告 `/private/tmp/espocket-weather-city-fixed-independent-evidence-1107/review.md` SHA256 `b3418e2f425805c042b62b7d3c907145b88e0a1ab982e4b8fb912d4fe834cafa`，manifest SHA256 `d4dea23ef841a5016a730e34cdaf96f1c8f4cc5aa33332678b92bcc54c6576d0`。

父另执行正式新快照 `check-4f476bbcbe864e6abf3a55ef412a050b`，两条原命令exit0、cleanup_unknown=false，接受回执 `review-0536d0f8a132432c9ec75e95fd237b67`。新05de取代旧未接受e6688源码；旧FAIL不改为PASS。04原票全部checkbox不据此整体勾选，05可以继承该实际源码继续，组合／production／manifest／设备条件仍分层待验。
