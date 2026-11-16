# 2026-11-04 原 Weather 包恢复与功能映射

本次只读访问锁定 App Store 组件 Kconfig 明确配置的官方服务，不访问设备、不改远端 Catalog。索引 `https://brookesia-app-store.espressif.com/api/v1/index.json` 返回 Weather0.2.0；版本元数据来自 `https://brookesia-app-store.espressif.com/api/v1/apps/brookesia.general.weather/versions/0.2.0/metadata.json`，下载来自同目录 `download`。HTTP均200。

下载266439字节，SHA256 `b72b997ece7f18f138860b9b9cdf6b5a64240c8d242491937fe28b6c2b27f4db`，与2026-10-06历史固定摘要精确一致。ZIP CRC通过，38成员、未压缩901882字节，逐项拒绝绝对／上级路径与symlink后仅解包到新临时目录。原包 `/private/tmp/espocket-weather-original-source-20261104/weather-0.2.0.bpk`；成员清单 `unpacked-manifest.json` SHA256 `967e205872d6378401cfcddb6f1b0f8b7b273970d9cec6df1f6e0d3b27fd65b2`。元数据原文件 SHA256 `0a511ce4ccbdf4d67143301587d12a6e3315583561d4f4b7c1530c6179279e35`；下载回执 `package-receipt.json` SHA256 `b4b345c6c34334e1d4e4cdf7354bb898608ec3b9cfea6dfefbda347107cabbbd`。这些恢复来源替代“旧临时文件不存在”作为下一步源码输入，旧观察不改写。

| 原包已核实能力 | 固定源码证据与迁移归属 |
|---|---|
| 默认城市上海 | `app/weather/lifecycle.js:48` 的 currentCityId；model的上海坐标31.2304／121.4737。03必须修复新源码硬编码北京；不能由“首个favorite是北京”推导默认北京。 |
| 收藏与城市搜索 | model默认收藏北京／上海／深圳，最多6收藏、最多5搜索结果；Geocoding按CN过滤，支持选择／取消／删除与键盘搜索。04保持实际已有能力，不把它当新功能或删除它。 |
| 城市持久状态 | `state_v1`，version1、currentCityId、favoriteCityIds、customCities，经Storage名称规范化／KVGet／KVSet；无效状态回默认。04／07需要核对旧namespace与数据迁移，不自动改写设备。 |
| 刷新与缓存 | UI刷新5分钟、网络过期15分钟；snapshots为本进程内存对象，尚无持久天气快照写入；收藏预热串行请求、同城市请求去重。原包没有看到手动刷新action，不凭界面建议补造。04迁移当前语义。 |
| 实时数据 | Open-Meteo当前温湿／体感／风／天气代码／气压／能见度，小时温度／降水概率／天气代码，daily最高最低／日出日落／UV等。AQI与PM2.5走单独air-quality endpoint。05／06保持已存在字段与缺失状态。 |
| 小时与逐日 | 24小时请求，模型有紧凑时段选择与7天可见逐日结果；实际布局决定按已确认圆屏设计执行，不能把daily能力静默删除。05／06核对完整映射。 |
| 内容图标 | index包含有色icon_clear／partly_cloudy／overcast／rain／thunder／snow等PNG及hero BIN；WMO映射在model.weatherVisual。按用户决定复用内容图标，背景与持续太阳动画不带入新设计；Launcher图标另按已批准重绘。 |
| 生命周期与错误 | sessionId／requestStillValid控制迟到结果，取消pending HTTP、停止timer／订阅；失败更新unavailable，AQI失败有独立fallback。保留语义并以Native共同生命周期落实。 |

包 manifest只有package／runtime／Storage和Http services，未列源码仓库或许可证；38成员没有LICENSE／copyright说明。锁定 App Store 上游 commit e9f22576bb4d19ca190a8105134010d514574a6b 的完整tree已只读取得，3589条且truncated=false，没有Weather来源路径。该仓库根许可不能在没有来源映射时自动授予包内图片。来源与字节现已确定，许可归属仍须明确保留未核实；用户要求复用原图标的授权继续有效，不补造许可文本。

本次原包核对是实际离线前置进展，不等于Native实现、production、设备迁移或物理通过。原包体积与联网历史也不代表新版本性能验收。
