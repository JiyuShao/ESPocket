# 2026-11-03 — 已批准的 Weather 纵向拆票

## 授权与范围

用户调用 to-tickets，审阅五张纵向小票及依赖后回复“同意”。本记录发布已批准拆分，不改变已确认的 Weather 产品设计或原有父票；Spec 仅维护票索引。旧 01／02 是尚未领取的粗粒度草案；只读账本核对未发现 041 的 claim 或交付。按不可复用编号规则保留旧编号，新票从 03 顺延；旧票标记 wontfix，含义仅为由新票取代，不表示用户取消 Weather 或验收已通过。

## 新票与依赖

- [03: 原生天气首页跑通](../issues/03-native-weather-home.md)：从 Launcher 打开 Native Weather，实际联网显示当前城市、原天气图标、大温度、最高／最低和湿度，并能在系统明暗主题下正常 Home、重开。
- [04: 城市选择与刷新闭环](../issues/04-city-and-refresh.md)：点击首页城市名称使用原有城市操作，选择后更新并保存城市；迁移原有刷新与缓存行为，网络失败后仍可继续使用页面。
- [05: 紧凑小时预报](../issues/05-hourly-forecast.md)：首页底部显示参考图式的紧凑小时预报，包含原天气图标、温度和降水概率，随天气数据更新。
- [06: 天气详情与 Launcher 式翻页](../issues/06-weather-details-and-paging.md)：将原 Weather 其他天气信息组织为详情分屏，通过 Launcher 式左右滑动、松手提交浏览；拖动不会误点，系统导航仍可使用。
- [07: 设备迁移与性能验收](../issues/07-device-migration-and-performance.md)：在固定完整候选上验证 Native Weather 的用户数据迁移、联网、主题与实体交互，并与原 Weather 同机对照性能。

03 无阻塞，可立即领取；04、05、06 分别只依赖 03，互不增加功能依赖。共享文件或资源冲突由唯一 Orchestrator 调度串行集成，不伪装为产品阻塞。07 依赖 04、05、06，借此传递依赖 03。各实现票均包含可运行行为、验证与固定交付。

本地校验要求 Spec 索引链接所有 tickets，因此仅追加 03–07 链接，Spec 需求、设计、状态及既有内容不变；旧票也链接本替代记录。本记录只说明拆分和授权，执行／完成状态仍以各张原票及实际账本为准。旧持久指令保留历史；下列新编号仅替代其票集合，不能按旧粗票再次派工。若旧指令已被收件，协调者核对替代关系后从新票领取，保留收件历史。

## 持久执行指令

```agent-control
{"schema_version":1,"id":"native-weather-20261103-02","action":"execute","host_id":"local","target_thread_id":"01a153ef-5bce-7053-bb82-44315bc10c87","authorization":"用户审阅 to-tickets 的五张纵向票与依赖后回复“同意”。保留原 Weather 产品决定，以 041/03–07 接续并替代未领取的粗票 041/01–02；不重复按旧票派工。03 可立即开始，04/05/06 各依赖03，07依赖04/05/06。原生命周期、资源来源、数据保护和物理验收边界保持。","tickets":[".scratch/041-native-weather/issues/03-native-weather-home.md",".scratch/041-native-weather/issues/04-city-and-refresh.md",".scratch/041-native-weather/issues/05-hourly-forecast.md",".scratch/041-native-weather/issues/06-weather-details-and-paging.md",".scratch/041-native-weather/issues/07-device-migration-and-performance.md"]}
```
